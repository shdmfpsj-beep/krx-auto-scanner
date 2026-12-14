"""Convert KIND Excel (CP949 HTML) into restricted, dated observations, never historical prices."""
import json,re
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from functools import lru_cache
from work_krx_snapshot import table, SOURCES, KST

HOME=Path(__file__).parent
PIN='4dd1277e04d1a1c7f915d8f19e4202db14aea8499c1af75687c7b2efadf14d47'

def product_rule(industry,product):
    if industry in ('의약품 제조업','기초 의약물질 제조업'):return 'PHARMA_INDUSTRY'
    if industry!='자연과학 및 공학 연구개발업':return None
    text=re.sub(r'\s+','',product)
    if re.search('바이오마커|바이오의약품|신약개발|항체치료제|세포치료제|유전자치료제',text):
        return 'BIOTECH_PRIMARY_PRODUCT'
    return None

def parse(blob,field,ref):
    if (datetime.fromisoformat(ref['observed_at']).tzinfo is None or ref['rows']<=0 or ref['url']!='https://kind.krx.co.kr/'+SOURCES[field][0] or
        ref['sha256']!=sha256(blob).hexdigest() or ref['markets']!=['KOSPI','KOSDAQ']
        or ref['filter']!=('진행법인' if field=='review' else '전체')
        or ref['date']!=datetime.fromisoformat(ref['observed_at']).astimezone(KST).strftime('%Y%m%d')):
        raise ValueError('KIND_SCOPE')
    data=table(blob,field,ref['rows'])
    if field=='halt' and sorted(int(r[0]['번호']) for r in data.values())!=list(range(1,ref['rows']+1)):
        raise ValueError('KIND_NUMBERING')
    if field in ('review','management'):
        label='사유발생일' if field=='review' else '지정일'
        for group in data.values():
            for r in group:
                d=datetime.strptime(r[label],'%Y-%m-%d').strftime('%Y%m%d')
                if d>ref['date'] or (field=='review' and not ref['start']<=d<=ref['date']):
                    raise ValueError('KIND_DATE')
    return data

def reconcile(folder,refs,universe):
    result={}
    for field,ref in refs.items():
        try:
            if field=='issue':
                # Native KIND range is by listing date, not announcement or ex-date.
                blob=(folder/'issue.xls').read_bytes()
                if (ref['url']!='https://kind.krx.co.kr/'+SOURCES[field][0]
                    or sha256(blob).hexdigest()!=ref['sha256']
                    or datetime.fromisoformat(ref['observed_at']).tzinfo is None):
                    raise ValueError('ISSUE_SOURCE')
                start,end=ref['range']
                for d in (start,end):datetime.strptime(d,'%Y%m%d')
                data=table(blob,field,ref['rows'])
                events={}
                for code in set(data)&set(universe):
                    for item in data[code]:
                        dt=datetime.strptime(item['상장(예정)일'],'%Y-%m-%d').strftime('%Y%m%d')
                        if not start<=dt<=end:raise ValueError('ISSUE_RANGE')
                        events.setdefault(code,[]).append(dict(date=dt,reason=item['발행사유'],
                            quantity=int(item['발행주식수'].replace(',',''))))
                result[field]=dict(ref,events=events)
                continue
            data=parse((folder/(field+'.xls')).read_bytes(),field,ref)
            if field=='companies':
                products={}
                for code,(x,) in data.items():
                    m={'유가':'KOSPI','코스닥':'KOSDAQ'}.get(x['시장구분'])
                    reason=product_rule(x['업종'],x['주요제품'])
                    if m and reason:
                        products[code]=[m,x['회사명'],reason]
                result[field]=dict(ref,products=products)
            else:
                result[field]=dict(ref,distinct=len(data),universe=sorted(universe),
                                   matches=sorted(set(data)&set(universe)))
        except (ValueError,KeyError,OSError,TypeError,AttributeError):
            result[field]={'error':'SOURCE_UNVERIFIED'}
    return result

@lru_cache(maxsize=1)
def load():
    data=(HOME/'work_krx_kind_20261214.json').read_bytes()
    if sha256(data).hexdigest()!=PIN:raise ValueError('KIND_DERIVED_HASH')
    return json.loads(data)

def current(code,expiry,cutoff,records=None):
    out={}
    for field,ref in (load() if records is None else records).items():
        if field in ('companies','issue') or 'error' in ref or code not in ref['universe']:continue
        end=datetime.fromisoformat(expiry)
        if (not datetime.fromisoformat(ref['observed_at'])<=cutoff<end
            or cutoff.astimezone(KST).strftime('%Y%m%d')!=ref['date']
            or end.astimezone(KST).strftime('%Y%m%d')!=ref['date']):continue
        hit=code in ref['matches']
        state=('REVIEW' if hit else 'NOT_LISTED') if field=='review' else ('RISK' if hit else 'CLEAR')
        out[field]=dict(state=state,source=ref['sha256'],observed_at=ref['observed_at'])
    return out

def excluded_product(code,name,day,market,cutoff,source=None):
    ref=source if source is not None else load().get('companies',{})
    found=ref.get('products',{}).get(code)
    if (found and found[:2]==[market,name] and day>='20261211'
        and datetime.fromisoformat(ref['observed_at'])<=cutoff):
        return dict(rule=found[2],sha256=ref['sha256'],observed_at=ref['observed_at'])

def listing_window(row,expiry,cutoff,records,first,day):
    """Only flag observable events. Non-membership never certifies price continuity."""
    f=row['issuer_findings']
    end=datetime.fromisoformat(expiry).astimezone(KST).strftime('%Y%m%d')
    ref=(records or {}).get('issue',{})
    events=list(f.get('snapshot',{}).get('share_events',[]))
    if 'events' in ref and datetime.fromisoformat(ref['observed_at'])<=cutoff:
        f['listing_source']={k:ref[k] for k in ('sha256','observed_at','range')}
        events+=ref['events'].get(row['code'],[])
    affected=sorted({(e['date'],e['reason'],e['quantity']) for e in events if first<=e['date']<=end})
    if affected:
        f['listing_window']=[dict(date=d,reason=r,quantity=n,window='HISTORY' if d<=day else 'ENTRY')
                             for d,r,n in affected]

def link(row,expiry,cutoff,records=None,*,first=None,day=None):
    if first and day:listing_window(row,expiry,cutoff,records,first,day)
    items=current(row['code'],expiry,cutoff,records)
    if records and 'companies' in records:
        row['kind_company_source']=records['companies']
    row['issuer_findings']['current_kind']=items
    for field,v in items.items():
        if field=='review':
            if v['state']=='REVIEW':row['issuer_findings']['pending_delisting_review']=True
            continue
        prior=row['batch_findings'].get(field,{})
        if prior.get('state')=='RISK':continue
        if prior.get('state')=='REVIEW' and v['state']=='CLEAR':continue
        row['batch_findings'][field]=v

def from_official(folder,codes,day,pin):
    """For fresh inputs use the same hash-reviewed manifest as the price adapter."""
    if not folder:return None
    doc=json.loads((folder/'manifest.json').read_bytes())
    if doc.get('asof')!=day or doc.get('price_set')!=pin:raise ValueError('KIND_PRICE_SCOPE')
    refs=doc.get('kind',{})
    if not isinstance(refs,dict) or not refs:return None
    return {**load(),**reconcile(folder,{k:v for k,v in refs.items() if k in ('management','halt','review','companies','issue')},codes)}

def bridge(folder,index,code,corp,day,pin,cutoff,delta):
    from work_krx_snapshot import dart_rows
    from datetime import timedelta
    observations=dart_rows(folder,index,code,corp,day,pin,cutoff)
    through=datetime.strptime(day,'%Y%m%d')+timedelta(days=1)
    b=delta.get('B',{})
    result=dict(early=observations,start=str(int(day[:4])-1)+'0101',end=day,
                additional=b,scope='UNVERIFIED',active_status='UNKNOWN')
    if any(o.get('state')=='NOTICE_REVIEW' for o in observations.values()):
        result['scope']='NOTICE_REVIEW'
    elif (all(observations.get(k,{}).get('state')=='NO_ROWS' for k in ('default','rehabilitation'))
          and b.get('start')==through.strftime('%Y%m%d') and b.get('status')=='NO_ROWS'
          and datetime.fromisoformat(b['observed'])<=cutoff):
        result.update(scope='NO_RETURNED_REPORTS',observed_through=b['observed'])
    return result

def resistance(quality,r1,r2,upper):
    """Reuse the fixed plan's computed headroom. No score or bucket change."""
    pct=quality.get('upper_band_to_nearest_resistance_pct')
    if not upper or pct is None:return {}
    levels=sorted((price,label) for label,price in [('R1',r1),('R2',r2),
        ('주봉',quality.get('nearer_weekly_resistance'))] if price and price>upper)
    if not levels or abs(100*(levels[0][0]-upper)/upper-pct)>.001:return {}
    return dict(nearest=levels[0][0],basis=levels[0][1],upside_pct=pct,
                before_target={str(n):[[k,p] for p,k in levels if 100*p<(100+n)*upper] for n in (10,20)})
