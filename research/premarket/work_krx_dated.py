"""Offline KRX 12025 reconciliation. Do not publish CSV files or authentication data."""
import csv
import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from work_krx_snapshot import load_snapshot

MATCH='0863cfbde1bd1cdc452526045f6f177dd52ea15c28490e60bd2125506714ac8f'
DECISION='83c41e83a2bb182bf88135fea6c6b1e6d595e6450dcd03c91f45648a7ca73ecf'
REVIEWED={'20261211':'a7d96d3f12068a3c2a06f4a4ca5d71c7f8439a6c883758d13744414af2471cd1'}
HOME=Path(__file__).parent

def digest(p):
    return sha256(p.read_bytes()).hexdigest()

def checked(path, expected):
    data=path.read_bytes()
    if sha256(data).hexdigest()!=expected:
        raise ValueError('SOURCE_DIGEST '+path.name)
    return json.loads(data)

def panel_dates(panel,pin,day):
    days=sorted(p.stem[-8:] for p in panel.glob('stk_bydd_trd_????????.json'))
    hashes={p.stem:digest(p) for p in panel.glob('*_bydd_trd_????????.json')}
    if len(days)!=60 or days[-1]!=day or sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()!=pin:
        raise ValueError('PANEL')
    return days

def build(panel, history, decision, official, manifest):
    from swing_growth_sector import sector_pulse,sector_peer_diagnostics
    match=checked(HOME/'WORK_KRX_MATCH_20261211.json',MATCH)
    daily=checked(decision,DECISION)
    day=daily['asof']
    pin=daily['source_sha256']
    if manifest!=match['manifest_sha256']:
        raise ValueError('MANIFEST')
    doc=checked(official/'manifest.json',manifest)
    session=doc['session']
    receipt=session['download_receipt_sha256']
    if not (doc['asof']==day==match['export']['day'] and doc['price_set']==pin==match['price_set']
            and digest(official/'session.csv')==session['sha256']==match['price_scope']['source']
            and digest(official/receipt)==receipt):
        raise ValueError('EXPORT_BINDING')
    days=panel_dates(panel,pin,day)
    dates=days[-40:]
    sources={}
    stats={}
    for m,ep in [('KOSPI','stk'),('KOSDAQ','ksq')]:
        raw,groups={},{}
        for d in dates:
            path=history/d/(m+'.csv')
            table=json.loads((panel/(ep+'_bydd_trd_'+d+'.json')).read_bytes())['OutBlock_1']
            by={r['ISU_CD']:r for r in table}
            with path.open(encoding='cp949',newline='') as fp:
                records=list(csv.DictReader(fp))
            if not (len(records)==len(table)==len(by) and {x['종목코드'] for x in records}==by.keys()):
                raise ValueError('MEMBERSHIP '+m+d)
            labels={}
            for x in records:
                c=x['종목코드']
                r=by[c]
                if not (x['업종명'].strip() and x['시장구분']==r['MKT_NM']==m and r['BAS_DD']==d
                        and x['종가']==r['TDD_CLSPRC']):
                    raise ValueError('MARKET_DATE_CLOSE '+m+d+c)
                labels[c]=x['업종명'].strip()
            obs=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()
            if d==day:
                if digest(path)!=match['sector'][m]['sha256']:
                    raise ValueError('SIGNAL_DAY_SECTOR')
                obs=match['sector'][m]['observed']
            sources[m+d]=dict(rows=len(by),sha256=digest(path),observed=obs)
            groups[d]={c:sha256(v.encode()).hexdigest()[:24] for c,v in labels.items()}
            raw[d]={c:(int(v['ACC_TRDVAL']),float(v['FLUC_RT']) if v['FLUC_RT'] not in ('','-') else None)
                    for c,v in by.items()}
        for x in daily['candidate_disposition']:
            c=x['code']
            if c not in labels:continue
            label=groups[day][c]
            if any(groups[d].get(c)!=label for d in dates):continue
            peer={d:{i:v for i,v in raw[d].items() if i!=c} for d in dates}
            roster={d:{i:v for i,v in groups[d].items() if i!=c} for d in dates}
            pulse=sector_pulse(dates,peer,roster)
            if label not in pulse:continue
            diag=sector_peer_diagnostics(dates,raw,groups,pulse,[c])
            stats[c]=dict(market=m,industry=labels[c],name=x['name'],geometry=x['geometry_sha256'],
                peers=sum(v==label for v in groups[day].values())-1,
                peer_only=pulse[label],relative=diag.get(c))
    return dict(asof=day,price_set=pin,dates=dates,screen='12025',sources=sources,rows=stats,
                observed_at=datetime.now(timezone.utc).isoformat(),session_observed=session['observed_at'])

def short(t):
 if isinstance(t,float):return round(t,7)
 if isinstance(t,dict):return {k:short(v) for k,v in t.items()}
 return t

def compact(t):
    for v in t['rows'].values():
        p=v['peer_only']
        v['peer_only']={k:p[k] for k in ('leading','coverage','windows')}
        v['relative']={k:w['issuer_vs_same_industry_mean_daily_pp'] for k,w in v['relative']['windows'].items()}
    return short(t)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    for k in ['panel','history','decision','out']:parser.add_argument(k,type=Path)
    parser.add_argument('--official',nargs=2,required=True)
    a=parser.parse_args()
    value=build(a.panel,a.history,a.decision,Path(a.official[0]),a.official[1])
    a.out.write_text(json.dumps(compact(value),separators=(",",":"),ensure_ascii=False,allow_nan=False)+'\n')

# Reviewed business pairs from KIND 70c3d6f8... (20261213). No name aliases,
# unclassified holding companies, or assumed attribution of segment earnings.
PAIRS={
    '오락·문화':{'창작 및 예술관련 서비스업','영화, 비디오물, 방송프로그램 제작 및 배급업'},
    '운송장비·부품':{'선박 및 보트 건조업','자동차 신품 부품 제조업','자동차용 엔진 및 자동차 제조업'},
    '화학':{'기타 화학제품 제조업','화학섬유 제조업'},
    '음식료·담배':{'기타 식품 제조업','알코올음료 제조업','비알코올음료 및 얼음 제조업'},
    '일반서비스':{'여행사 및 기타 여행보조 서비스업','경비, 경호 및 탐정업','일반 교습 학원'},
    '운송·창고':{'해상 운송업','기타 운송관련 서비스업'},
    '기계·장비':{'일반 목적용 기계 제조업'},
    '전기·전자':{'가정용 기기 제조업','전자부품 제조업','절연선 및 케이블 제조업'},
    '비금속':{'기타 비금속 광물제품 제조업'},'증권':{'금융 지원 서비스업'},
    'IT 서비스':{'기타 정보 서비스업'},'기타금융':{'기타 금융업'},
    '건설':{'토목 건설업'},'금속':{'1차 철강 제조업'}}

def reviewed(day,pin,days,cutoff):
    if day not in REVIEWED:return {},{}
    t=checked(HOME/f'work_krx_dated_{day}.json',REVIEWED[day])
    m=checked(HOME/f'WORK_KRX_MATCH_{day}.json',MATCH)
    if not (m['price_set']==pin==t['price_set'] and day==t['asof']==m['export']['day']
            and len(days)==60 and list(days[-40:])==t['dates']
            and datetime.fromisoformat(t['session_observed'])<=cutoff):
        return {},{}
    # Return only the price evidence. Never inherit issuer or rights clearance.
    price={k:m[k] for k in ('price_scope','session','sources','export','manifest_sha256','price_set')}
    return price,t['rows'] if datetime.fromisoformat(t['observed_at'])<=cutoff else {}

# KRX short name and KIND legal name, explicitly matched in the pinned company list.
ALIASES={'005300':('롯데칠성','롯데칠성음료'),'004100':('태양금속','태양금속공업'),
         '013580':('계룡건설','계룡건설산업'),'005380':('현대차','현대자동차')}

def apply_peer(row,market,records):
    c=row['code']
    g=records.get(c)
    if not g or (market,row['name'],row['geometry_sha256'])!=(g['market'],g['name'],g['geometry']):
        return None
    kind=row['issuer_findings'].get('snapshot',{})
    reason='KIND_MATCH_PENDING'
    alias=ALIASES.get(c)
    alias_ok=bool(alias and alias[0]==row['name'] and market=='KOSPI' and
                  kind.get('signal_day')=='20261211' and kind.get('observed_date')=='20261213'
                  and kind==load_snapshot('20261211')['rows'][c]['kind'])
    if ((kind.get('name_matches') is True or alias_ok) and kind.get('industry') in PAIRS.get(g['industry'],())
            and c not in ('002790','0126Z0') and g['peer_only']['coverage']=='COMPLETE_5_10_20'):
        row.update(sector_relationship='OFFICIAL_BUSINESS_MATCH',sector_reference_only=kind['observed_date']>kind['signal_day'],sector_evidence=g['peer_only']['leading'])
        reason='KIND_LEGAL_NAME_'+alias[1] if alias_ok else 'KIND_BUSINESS_REVIEWED'
    return dict(g,business_basis=reason,coverage=g['peer_only']['coverage'])

def attach_halt(row,day,pin,market,cutoff):
    """An explicit daily N covers only that session, never tomorrow's trading status."""
    if day!='20261211' or pin!=checked(HOME/'WORK_KRX_MATCH_20261211.json',MATCH)['price_set']:return
    events=checked(HOME/'work_krx_halts_20261211.json','b3e6268d0aefa5cd0e58e79f1fd3bbbf0acda5993481e609e4d26d4a83a56035')
    h=events.get(row['code'])
    if not h or datetime.fromisoformat(h['observed'])>cutoff:return
    if (h['day'],h['code'],h['name'],h['market'])!=(day,row['code'],row['name'],market):return
    row['issuer_findings']['halt_signal_day']=h
    if h['halt']=='Y':row['snapshot_conflict']=True
