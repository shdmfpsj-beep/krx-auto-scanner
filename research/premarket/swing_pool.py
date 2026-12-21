"""Apply the existing technical rules to raw pattern matches; fail closed on missing evidence."""
import re
import csv,io,json,zipfile,hashlib,html
from pathlib import Path
from statistics import mean,median
from collections import Counter
from v3_market_scan import scan
from v3_swing import require
from v3_select import proximity

def industry(history,day):
    if not history:return {}
    z=zipfile.ZipFile(io.BytesIO(history))
    out={}
    for m in ('KOSPI','KOSDAQ'):
        for t in csv.DictReader(io.StringIO(z.read(f'sector_history/{day}/{m}.csv').decode('cp949'))):
            code=t['종목코드']
            require(code not in out)
            out[code]=(t['업종명'],int(t['종가'].replace(',','')))
    return out

def peer_windows(z,dates,history,codes):
    """WORK sector_pulse, excluding issuer from both group and market."""
    from collections import defaultdict
    if not history:return {}
    require(len(dates)==40 and dates==sorted(set(dates)))
    hz=zipfile.ZipFile(io.BytesIO(history))
    series=defaultdict(list)
    identities={}
    for day in dates:
        for tag,market in [('stk','KOSPI'),('ksq','KOSDAQ')]:
            raw=json.loads(z.read(f'krx_live_attempt/{tag}_bydd_trd_{day}.json'))['OutBlock_1']
            csvdata=hz.read(f'sector_history/{day}/{market}.csv').decode('cp949')
            roster={r['종목코드']:r for r in csv.DictReader(io.StringIO(csvdata))}
            require(set(roster)=={r['ISU_CD'] for r in raw})
            groups=defaultdict(list)
            totals=Counter()
            values={}
            basket=[]
            for r in raw:
                c=r['ISU_CD']
                industry=roster[c]['업종명']
                require(int(roster[c]['종가'].replace(',',''))==int(r['TDD_CLSPRC']))
                v=int(r['ACC_TRDVAL'])
                totals[industry]+=v
                try:change=float(r['FLUC_RT'].replace(',',''))
                except (ValueError,AttributeError):change=None
                values[c]=(industry,v,change)
                if v>0 and change is not None:
                    groups[industry].append(change)
                    basket.append(change)
            total=sum(totals.values())
            basket.sort()
            for c in codes & values.keys():
                ind,v,ch=values[c]
                if not ind or identities.setdefault(c,(market,ind))!=(market,ind) or ch is None or v<=0:continue
                group=groups[ind].copy()
                group.remove(ch)
                if len(group)<8 or total<=v:continue
                others=basket.copy()
                others.remove(ch)
                amt=totals[ind]-v
                series[c].append((amt/(total-v),median(group)-median(others),sum(x>0 for x in group)/len(group),amt))
    out={}
    for c,a in series.items():
        if len(a)!=40:continue
        def leading(n):
            now,prior=a[-n:],a[-2*n:-n]
            return (sum(x[0] for x in now)>sum(x[0] for x in prior) and sum(x[1] for x in now)>0
                    and sum(x[2] for x in now)/n>=.55 and sum(x[3] for x in now)>sum(x[3] for x in prior))
        out[c]=[leading(n) for n in (5,10,20)]
    return out

def joins(z,day,dates,snapshot,quarter):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    def doc(k):
        return json.loads(z.read(k)) if k in z.NameToInfo else {}
    geo=doc('entry_geometry_audit.json')
    audit=doc('duplicate_signal_audit.json')
    hist=(snapshot or {}).get('history',{})
    certified=(geo.get('asof')==day and hist.get('verified') is True and hist.get('sessions')==dates[-21:-1]
               and audit.get('sessions')==20 and isinstance(hist.get('blocked'),list)
               and set(audit.get('blocked_codes',[]))==set(hist['blocked']) and 'blocked_codes' in audit
               and snapshot.get('duplicate_scope_verified') is True)
    expiry=None
    end=geo.get('entry_valid_until')
    if end and geo.get('asof')==day:
        t=datetime.fromisoformat(end)
        if t.tzinfo is not None:
            local=t.astimezone(ZoneInfo('Asia/Seoul'))
            if local.strftime('%Y%m%d')>day and local.strftime('%H:%M:%S')=='15:30:00' and (
                    not snapshot or datetime.fromisoformat(snapshot['expiry'])==t):
                expiry=local.isoformat()
    mp=doc('financial_cache/listed_corp_codes.json').get('mapping',{})
    filings={}
    for key in z.namelist():
        if not key.startswith('financial_cache/') or not key.endswith('.json'):continue
        data=doc(key)
        ident=data.get('identity',{})
        if ident.get('endpoint')!='list.json':continue
        corp=ident['params']['corp_code']
        for v in (data.get('payload') or {}).get('list',[]):
            n=v.get('rcept_no','')
            if v.get('corp_code')==corp and re.fullmatch('[0-9]{14}',n) and n[:8]<=day and v.get('rcept_dt')==n[:8]:
                filings[corp]=max(n,filings.get(corp,''))
    def attach(c):
        corp=mp.get(c)
        q=quarter.get(c,{})
        n=q.get('receipt') or ''
        if q.get('corp_code')!=corp or not corp or q.get('status')!='000' or not re.fullmatch('[0-9]{14}',n) or n[:8]>day:n=''
        return dict(corp=corp,receipt=max(n,filings.get(corp,'')),expiry=expiry,
                    duplicate_clear=c not in hist['blocked'] if certified else None)
    return attach

def validate_window(link,r,now):
    from datetime import datetime
    end=link['expiry']
    if not end:return '시장 유효기간 미확인'
    deadlines=[datetime.fromisoformat(end)]
    if r and r.get('entry_valid_until'):
        t=datetime.fromisoformat(r['entry_valid_until'])
        if t.tzinfo is None:return '신호 유효기간 미확인'
        deadlines.append(t)
    if now>=min(deadlines):return '유효기간 만료'
    return None

def reassess(snapshot,c,day,case,close,now,link):
    from datetime import datetime
    r=snapshot['index'].get(c) if snapshot else None
    reasons=[]
    problem=validate_window(link,r,now)
    if problem:reasons.append(problem)
    if link['duplicate_clear'] is not True:reasons.append('중복 이력 미확인' if link['duplicate_clear'] is None else '20거래일 중복')
    if not r:return reasons+['기업 심사 자료 미확인']
    if r['close']!=close or r['asof']!=day or r['signal_date']!=day:reasons.append('신호 일자·종가 불일치')
    if r.get('core_pass') is not True or r.get('core_risk_reasons')!=[]:reasons.append('핵심 증빙 미확인' if r.get('core_risk_reasons') and all(v.endswith('_UNVERIFIED') for v in r['core_risk_reasons']) else '핵심 심사 미통과')
    if r.get('veto_reasons')!=[] or r.get('duplicate_clear_20d') is not True:reasons.append('기존 제외·중복 제한')
    if r.get('legacy_observation_only') is not False:reasons.append('관찰 전용')
    if r.get('bucket') not in ('WATCH','TOP A','TOP B'):reasons.append('제외·재심사 대상')
    if (set(r['technical_reasons'])|set(r['reasons']))-{'NO_CONFIRMED_ENTRY_BAND','BELOW_SHARED_TOP5_CAP'}:reasons.append('미해소 신호 제한')
    if r.get('band') and [*r['band'],r['stop'],r['r1']]!=case[1]:reasons.append('기존 신호와 구간 불일치')
    if not r.get('entry_valid_until') and (r.get('band') or r.get('legacy_observation_only') is not False):
        reasons.append('정식 신호 미발급')
    if not snapshot['active']:reasons.append('시장 검증·유효기간 미충족')
    return reasons

def independent(records):
    require(len(records)==len({x['code'] for x in records}))
    eligible=[x for x in records if not x['why'] and not x['excluded'] and x['state']=='ENTRY_READY'
              and x['total'] is not None and 0<x['stop']<x['low']<=x['close']<=x['high']<x['r1']
              and 20*(x['high']-x['stop'])<=x['high']]
    return sorted(eligible,key=lambda r:(-r['total'],r['code']))[:5]

def pool(archive,tech,day,history=None,scored=None,snapshot=None,now=None,quarter=None):
    z=zipfile.ZipFile(archive)
    manifest=json.loads(z.read('krx_source_manifest.json'))
    require(manifest['asof']==day)
    hashes={t['file']:t['sha256'] for t in manifest['files']}
    bars={c:[] for c in tech}
    info={}
    for date in manifest['session_dates']:
        for m in ('stk','ksq'):
            fn=f'{m}_bydd_trd_{date}.json'
            blob=z.read('krx_live_attempt/'+fn)
            require(hashlib.sha256(blob).hexdigest()==hashes[fn])
            for t in json.loads(blob)['OutBlock_1']:
                c=t['ISU_CD']
                if c in bars:
                    info[c]=(t['MKT_NM'],t['ISU_NM'])
                    bars[c].append(tuple(int(t[k]) for k in ('TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL','TDD_HGPRC','TDD_LWPRC')))
    valid={c for c,b in bars.items() if len(b)==60 and min(t[2] for t in b)>0 and all(abs(y[0]/x[0]-1)<=.35 for x,y in zip(b,b[1:]))}
    returns={c:b[-1][0]/b[-21][0]-1 for c,b in bars.items()}
    bench={m:median(returns[c] for c in valid if info[c][0]==m) for m in ('KOSPI','KOSDAQ')}
    data=Path(__file__).with_name('work_krx_kind_20261214.json').read_bytes()
    require(hashlib.sha256(data).hexdigest()=='4dd1277e04d1a1c7f915d8f19e4202db14aea8499c1af75687c7b2efadf14d47')
    products=json.loads(data)['companies']['products']
    sectors=industry(history,day)
    evidence={x['code']:x for x in (scored or {}).get('rows',[])}
    from datetime import datetime,timezone
    now=now or datetime.now(timezone.utc)
    context=None
    if scored:require(scored['asof']==day)
    if snapshot:
        require(snapshot['asof']==day and snapshot['source_sha256']==scored['source_sha256'])
        context=dict(index={x['code']:x for x in snapshot['candidate_disposition']},
                     active=all(snapshot.get(k) is True for k in ('regular_session_certified','duplicate_scope_verified','source_complete','signal_active')) and now<datetime.fromisoformat(snapshot['expiry']))
    attach=joins(z,day,manifest["session_dates"],snapshot,quarter or {})
    matches={c for c,x in tech.items() if x['pullback'] or x['early']}
    windows=peer_windows(z,manifest['session_dates'][-40:],history,matches|set(evidence))
    for c,r in evidence.items():
        if c in windows and r['points']['sector']==0 and r.get('sector_basis')=='DATED_PEER_NOT_LEADING':
            require(not all(windows[c][:2]))
    records=[]
    def f(v):return min(1,max(0,v))
    for c,x in tech.items():
        case=x['pullback'] or x['early']
        if not case:continue
        m,name=info[c]
        b=bars[c]
        last=x['close']
        sector,price=sectors.get(c,('',None))
        require(price in (None,last) and last==b[-1][0])
        value=mean(t[2] for t in b[-20:])
        rv=b[-1][1]/mean(t[1] for t in b[-21:-1])
        rs=returns[c]-bench[m]
        why=[]
        if sector=='제약' or any(k in name for k in ('제약','바이오','파마','약품','신약','생명과학','메디','셀트리온','메드')) or c in ('004720','0126Z0') or products.get(c,[])[:2]==[m,name]:why.append('제약·바이오')
        if c not in valid:why.append('가격 연속성·거래대금')
        if value<1e9:why.append('20일 거래대금 미달')
        if returns[c]>.35 or last/mean(t[0] for t in b[-20:])-1>.08 or rv>4:why.append('과열')
        old=evidence.get(c,{})
        if old.get('bucket')=='EXCLUDED':why.append('기존 제외')
        kind,(lo,hi,stop,r1)=case
        require(0<stop<lo<=hi<r1 and 20*(hi-stop)<=hi)
        atr=mean(max(t[3]-t[4],abs(t[3]-p[0]),abs(t[4]-p[0])) for p,t in zip(b[-15:-1],b[-14:]))
        state=proximity(last,lo,hi,stop,r1,atr)
        if state!='ENTRY_READY':why.append('구간 미충족')
        if not sector:why.append('업종 미확인')
        link=attach(c)
        link['core_missing']=(context or {}).get('index',{}).get(c,{}).get('core_risk_reasons',[])
        why.extend(reassess(context,c,day,case,last,now,link))
        sector_pts=old.get('points',{}).get('sector')
        if c in windows and not all(windows[c][:2]):sector_pts=0
        if sector_pts is None:why.append('동종 비교 요건 미충족' if c not in windows and history else '섹터 점수 미확인')
        activity=(8*f(value/2e9)+7*f((rv-1)/.5))*20/15
        strength=15*f(rs/.1)
        chart=x['score']+{'ENTRY_READY':5,'NEAR_ENTRY':3}.get(state,0)
        rr=10*f((r1-hi)/(2*(hi-stop)))
        parts=[chart,activity,strength,sector_pts,rr]
        total=sum(parts) if None not in parts and c in valid else None
        records.append(dict(evidence=link,code=c,name=name,sector=sector,market=m,kind=kind,close=last,low=lo,high=hi,stop=stop,r1=r1,
            windows=windows.get(c),parts=parts,total=total,why=list(dict.fromkeys(why)),excluded=any(k in why for k in ['제약·바이오','가격 연속성·거래대금','20일 거래대금 미달','과열','기존 제외']),
            value=value,rvol=rv,rs=rs,state=state,bars=b))
    selected=independent(records)
    for r in records:
        r['selected']=r in selected
        r['signal_valid_until']=None
        if r['selected']:
            src=context['index'][r['code']]
            market_end=datetime.fromisoformat(r['evidence']['expiry'])
            issuer_end=datetime.fromisoformat(src.get('entry_valid_until') or r['evidence']['expiry'])
            r['signal_valid_until']=min(market_end,issuer_end).isoformat()
            require(now<datetime.fromisoformat(r['signal_valid_until']))
    stats=dict(matches=len(records),excluded=sum(r['excluded'] for r in records),pharma=sum('제약·바이오' in r['why'] for r in records),
               in_band=sum(not r['excluded'] and r['state']=='ENTRY_READY' for r in records),
               complete=sum(not r['excluded'] and r['total']!=None for r in records),top=len(selected))
    focus=[x['evidence'] for x in records if not x['excluded'] and x['state']=='ENTRY_READY']
    stats.update(duplicate_clear=sum(x['duplicate_clear'] is True for x in focus),corp=sum(bool(x['corp']) for x in focus),receipt=sum(bool(x['receipt']) for x in focus),window=sum(bool(x['expiry']) for x in focus))
    print('Swing pool',stats)
    return records,stats

def render(records,stats,day):
    esc=html.escape
    def fmt(x):return '미확인' if x is None else f'{x:.2f}'
    parts=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SWING | 전 종목 검토</title>
<style>body{margin:auto;max-width:650px;font:16px/1.55 system-ui;color:#15324a;background:#eff3f6;padding:12px;word-break:keep-all}header,article,aside{padding:16px;border-radius:16px;background:white;margin:10px 0}header{background:#102d43;color:white}h1,h2,p{margin:6px 0}h2{font-size:19px}b{color:#086754}small{font-size:14px}select,input{font:inherit;padding:9px;box-sizing:border-box;width:100%;border-radius:9px;border:1px solid #bed2da}nav{position:sticky;top:0;background:#eff3f6;padding:6px 0}svg{width:100%}summary{padding:9px 0}em{font-style:normal;color:#9b461c}section{display:flex;justify-content:space-between;border-top:1px solid #edf1f5;padding:5px}</style>''']
    add=parts.append
    n=stats['matches']-stats['excluded']
    add(f"""<header>ULTIMATE　 /　SWING　{day}<h1>TOP {stats['top']} · 과거 자료</h1>패턴 {len(records)}　제외 {stats['excluded']}　관찰 {n}<br>구간 내 {stats['in_band']}　참고 총점 산출 {stats['complete']}</header>
    <aside>가격은 기준일 종가로 계산한 참고값입니다. 매수 승인 없음. 섹터 증빙 누락 시 총점을 표시하지 않습니다. 구간 상단 기준 손절 거리 5% 이내이며 실제 손실 한도를 보장하지 않습니다.</aside>
    <nav><select id="mode" onchange="filterList()"><option value="watch">제외 후 관찰</option><option value="inside">관찰 · 구간 내</option><option value="complete">관찰 · 참고 총점 있음</option><option value="missing">관찰 · 점수 미완성</option><option value="excluded">제외 사유 확인</option><option value="all">전체</option></select><input id="search" oninput="filterList()" placeholder="이름 · 종목코드 · 업종 검색"><small id="count"></small></nav>""")
    for r in sorted(records,key=lambda r:(not r['selected'],r['excluded'],r['total'] is None,-(r['total'] or 0),r['code'])):
        group='excluded' if r['excluded'] else 'watch '+('inside ' if r['state']=='ENTRY_READY' else '')+('complete' if r['total']!=None else 'missing')
        lo,hi,st,res=r['low'],r['high'],r['stop'],r['r1']
        label='TOP' if r['selected'] else '제외' if r['excluded'] else '구간 내' if r['state']=='ENTRY_READY' else '구간 밖'
        add(f"""<article data-group="{group}"><h2>{esc(r['name'])} · {r['code']} <small>{esc(r['sector'])}</small></h2>
        {r['kind']} · {label} · 종가 {r['close']:,}원<br><b>참고 총점 {fmt(r['total'])}</b><p>참고 구간 {lo:,}~{hi:,}원<br>구조손절 {st:,}원 ({100*(hi-st)/hi:.2f}%) · 저항 {res:,}원</p>
        <em>{esc(' · '.join(r['why']))}</em><details><summary>60거래일 종가 · 거래량과 점수</summary>""")
        b=r['bars']
        mn=min(t[0] for t in b);mx=max(t[0] for t in b);vol=max(t[1] for t in b)
        pts=' '.join(f'{4+5*i},{105-95*(t[0]-mn)/max(1,mx-mn):.1f}' for i,t in enumerate(b))
        vs=''.join(f'M{4+5*i} 150v{-36*t[1]/vol:.1f}' for i,t in enumerate(b))
        add(f'<svg viewBox="0 0 305 154"><polyline points="{pts}" fill="none" stroke="#007566" stroke-width="2"/><path d="{vs}" stroke="#527ba3" stroke-width="3"/></svg>')
        add(f"<small>종가 범위 {mn:,}~{mx:,}원<br>20일 평균 대금 {r['value']/1e8:.1f}억원 · 상대 거래량 {r['rvol']:.2f}배 · 시장 대비 {100*r['rs']:+.2f}%p</small>")
        link=r['evidence']
        status={True:'중복 없음',False:'중복 제한',None:'확인 보류'}[link['duplicate_clear']]
        add(f"<p>법인코드 {esc(link['corp'] or '미연결')} · 20거래일 {status}<br>시장 기준 만료 {esc(link['expiry'] or '미확인')}<br>이 시각은 개별 신호 발급을 뜻하지 않습니다.</p>")
        if r['signal_valid_until']:add('<p>신호 만료 '+esc(r['signal_valid_until'])+'</p>')
        if link['receipt']:add(f"""<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={link['receipt']}">기존 공시 {link['receipt']}</a>""")
        if link['core_missing']:
            names=dict(zip('HALT MANAGEMENT LIQUIDATION DELISTED DELISTING_RISK AUDIT_OPINION GOING_CONCERN CAPITAL_IMPAIRMENT INSOLVENCY RIGHTS'.split(),'거래정지 관리종목 정리매매 상장폐지 상장폐지위험 감사의견 계속기업 자본잠식 지급불능 권리변동'.split()))
            labels=[names.get(k[:-11],k)+' 미확인' if k.endswith('_UNVERIFIED') else k for k in link['core_missing']]
            add('<p>심사 기록 · '+esc(' / '.join(labels))+'</p>')
        if r['windows']:add('<p>업종 주도 5·10·20일　'+' / '.join('충족' if b else '미충족' for b in r['windows'])+'</p>')
        for title,v,w in zip(['차트·접근성','거래량·대금','상대강도','주도 섹터','손익비'],r['parts'],[40,20,15,15,10]):
            add(f'<section>{title}<b>{fmt(v)} / {w}</b></section>')
        add('</details></article>')
    add("""<script>function filterList(){const m=document.querySelector('#mode').value,q=document.querySelector('#search').value.trim().toLowerCase();let n=0;for(const a of document.querySelectorAll('article')){a.hidden=!((m=='all'||a.dataset.group.split(' ').includes(m))&&a.querySelector('h2').textContent.toLowerCase().includes(q));if(!a.hidden)n++}document.querySelector('#count').textContent=n+'종목'}filterList()</script></html>""")
    return ''.join(parts)

if __name__=='__main__':
    import os
    counts,tech=scan('c3.zip')
    _,stats=pool('c3.zip',tech,counts['asof'])
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
        print(f"### 공개 입력 1차 검사 · {counts['asof']}\n\n형태 일치 {stats['matches']} · 기업명·KIND 제약바이오 제외 {stats['pharma']} · 중복 제거한 전체 1차 제외 {stats['excluded']} · 잔여 구간 내 {stats['in_band']}\n\n비공개 업종·기업 심사 전이며 정식 총점 및 TOP은 보류합니다.",file=f)

def daily_inputs(request,idx,history,download,fetch,base_scored,base_snapshot):
    """Only accept artifacts and issuer evidence pinned in the integration request."""
    day=idx['asof']
    require(day==request['asof'] and hashlib.sha256(history).hexdigest()==idx['history'])
    if day=='20261218':
        artifact=17393842468
        digest='c2d6265b408c0416ba09dfba033c39cfa80d8ee2b45f07b1bdcbd5fe74ee58bb'
        snapshot,scored=base_snapshot,base_scored
    else:
        delta=request['deltas'][-1]
        require(day==delta['asof'] and delta['raw_sha256']==idx['price_set'])
        artifact=delta['market_artifact']
        digest=delta['market_sha256']
        scored=snapshot=None
        if delta.get('issuer_snapshot_sha256'):
            blob=download(f'V3_session_classification_{day}.json')
            require(hashlib.sha256(blob).hexdigest()==delta['issuer_snapshot_sha256'])
            snapshot=json.loads(blob)
            require(snapshot['asof']==day and snapshot['source_sha256']==idx['price_set']
                    and snapshot['trade_approved'] is False and snapshot['delivery_authorized'] is False)
            candidates=snapshot['candidate_disposition']
            require(len({r['code'] for r in candidates})==len(candidates))
            scored=dict(asof=day,source_sha256=idx['price_set'],rows=[
                dict(code=r['code'],bucket=r['bucket'],points={'sector':None}) for r in candidates])
    require(type(artifact)==int and artifact>0)
    archive=fetch(artifact)
    require(hashlib.sha256(archive).hexdigest()==digest)
    manifest=json.loads(zipfile.ZipFile(io.BytesIO(archive)).read('krx_source_manifest.json'))
    require(manifest['asof']==day and manifest['session_dates'][-40:]==idx['dates'])
    if day!='20261218':
        require(manifest['session_dates']==delta['session_dates'])
        if digest!=idx['price_set']:
            source=fetch(delta['raw_artifact']) if type(delta['raw_artifact'])==int else b''
            require(hashlib.sha256(source).hexdigest()==idx['price_set'])
            reference=zipfile.ZipFile(io.BytesIO(source))
            actual=zipfile.ZipFile(io.BytesIO(archive))
            for d in manifest['session_dates']:
                for market in ('stk','ksq'):
                    path=f'krx_live_attempt/{market}_bydd_trd_{d}.json'
                    require(reference.read(path)==actual.read(path))
    counts,tech=scan(io.BytesIO(archive))
    quarter={}
    if day>='20261218' and (day=='20261218' or request.get("reuse_quarter_20261218") is True):
        q=fetch(17316735542)
        require(hashlib.sha256(q).hexdigest()=='c33ebe47e22f95c2582dd8f186f3317262bb08ebc4c25de38a318bbaaa7453cc')
        quarter=json.loads(zipfile.ZipFile(io.BytesIO(q)).read('quarter.json'))
    records,stats=pool(io.BytesIO(archive),tech,day,history,scored,snapshot,quarter=quarter)
    require(stats['matches']==counts['raw_patterns'])
    return records,stats
