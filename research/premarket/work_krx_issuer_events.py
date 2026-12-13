"""Targeted OpenDART major-event observations. Empty results never grant clearance."""
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
import json,os,re
from work_krx_intake import get

KST=timezone(timedelta(hours=9))
KINDS={'default':'dfOcr','rehabilitation':'ctrcvsBgrq'}

def interpret(raw,corp,start,end):
    data=json.loads(raw)
    if data['status']=='013' and not data.get('list'):return 'NO_ROWS',[]
    if data['status']!='000':return 'QUERY_FAILED',[]
    rows=data['list']
    if not isinstance(rows,list) or not rows:return 'INVALID_RESULT',[]
    ids=[]
    for row in rows:
        n=row['rcept_no']
        if (row['corp_code']!=corp or not re.fullmatch(r'[0-9]{14}',n)
                or not start<=n[:8]<=end or n in ids):return 'SCOPE_CONFLICT',[]
        ids.append(n)
    return 'NOTICE_REVIEW',sorted(ids)

def observe(code,corp,day,folder,key):
    if not re.fullmatch('[0-9A-Z]{6}',code) or not re.fullmatch('[0-9]{8}',corp):
        raise ValueError('IDENTITY')
    start=str(int(day[:4])-1)+'0101'
    folder.mkdir(exist_ok=True,parents=True)
    result={}
    for field,api in KINDS.items():
        endpoint='https://opendart.fss.or.kr/api/'+api+'.json'
        path=folder/(code+'_'+api+'.json')
        q=dict(corp_code=corp,bgn_de=start,end_de=day)
        entry=dict(code=code,url=endpoint,query=q,state='NOT_QUERIED',receipts=[])
        result[field]=entry
        if not key:continue
        try:
            raw=get(endpoint,dict(q,crtfc_key=key))
            if key.encode() in raw:raise ValueError('UNSAFE_BODY')
            status,ids=interpret(raw,corp,start,day)
            entry.update(state=status,receipts=ids,sha256=sha256(raw).hexdigest(),
                         observed=datetime.now(KST).isoformat(),status=json.loads(raw)['status'])
            path.write_bytes(raw)
        except Exception as exc:
            entry.update(state='QUERY_FAILED',error=type(exc).__name__)
        print('ISSUER_OBSERVATION',code,field,entry['state'],entry.get('status','-'),flush=True)
        if entry.get('status') in ('010','011','012','020','800','900') or entry.get('error')=='HTTPError':
            break
    return result

if __name__=='__main__':
    root=Path(__file__).parent
    saved=json.loads((root/'WORK_EVIDENCE_20261211.json').read_bytes())
    out=Path('issuer_checks')
    key=os.environ.get('WORK_STANDARD_DART_KEY')
    if not key or saved['asof']!='20261211':raise ValueError('MISSING_INPUT')
    rows={}
    for r in saved['rows']:
        c=r['code']
        if r['after']!='REVIEW' or r['technical']['approved'] is not False:continue
        result=observe(c,r['findings']['audit']['corp_code'],saved['asof'],out,key)
        rows[c]=result
        (out/'index.json').write_text(json.dumps(dict(asof=saved['asof'],price_set=saved['source_sha256'],
            observations=rows,trade_approved=False),indent=2))
        if any(x.get('status') in ('010','011','012','020','800','900') or x.get('error')=='HTTPError'
               for x in result.values()):break
    if not any(e['state'] in ('NO_ROWS','NOTICE_REVIEW') for r in rows.values() for e in r.values()):
        raise ValueError('NO_USABLE_RESPONSES')
