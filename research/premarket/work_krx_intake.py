"""Read-only, bounded public data intake. No market clearance from an empty response."""
from pathlib import Path
import os,json,hashlib,urllib.request,urllib.parse
from datetime import datetime, timezone, timedelta
KST=timezone(timedelta(hours=9))

def get(url,params,post=False):
    args=urllib.parse.urlencode(params)
    req=urllib.request.Request(url if post else url+'?'+args,data=args.encode() if post else None)
    with urllib.request.urlopen(req,timeout=18) as resp:
        if urllib.parse.urlparse(resp.url).hostname!=urllib.parse.urlparse(url).hostname:
            raise ValueError('HOST')
        raw=resp.read(8000000)
    return raw

def collect(root,day,targets,market=False,types=("A","B","I"),periodic=None,entry_day=None):
    root.mkdir(parents=True,exist_ok=True)
    key=os.environ.get('WORK_STANDARD_DART_KEY','')
    end=datetime.now(KST).strftime('%Y%m%d')
    index={}
    def take(k,url,params,post=False):
        entry=dict(url=url,query=params)
        try:
            actual=dict(params,crtfc_key=key) if url=='https://opendart.fss.or.kr/api/list.json' else params
            raw=get(url,actual,post)
            if key and key.encode() in raw:raise ValueError('INVALID_RESPONSE')
            data=json.loads(raw)
            entry.update(sha256=hashlib.sha256(raw).hexdigest(),observed=datetime.now(KST).isoformat())
            if url=='https://opendart.fss.or.kr/api/list.json':
                entry['status']=str(data.get('status','INVALID'))
                rows=data.get('list',[])
            else:
                rows=data.get('OutBlock_1') or data.get('output') or []
                entry['status']='DATA' if rows else 'EMPTY_OR_UNSUPPORTED'
            if isinstance(rows,list) and rows:
                entry['rows']=len(rows)
                (root/(k+'.json')).write_bytes(raw)
        except Exception as error:
            entry['status']=type(error).__name__+str(getattr(error,'code',''))
        print('INTAKE',k,entry['status'],entry.get('rows',0),flush=True)
        index[k]=entry
        (root/'index.json').write_text(json.dumps(dict(day=day,entries=index),indent=2))
        return entry
    if key:
        for kind in types:
            for code,corp in targets.items():
                k=('dart_' if kind=='A' else kind+'_')+code
                if kind=='A' and k in (periodic or {}):
                    query,body,observed=periodic[k]
                    if query['corp_code']==corp and query['end_de']==end:
                        raw=json.dumps(body,ensure_ascii=False).encode()
                        if key.encode() in raw:raise ValueError('INVALID_RESPONSE')
                        (root/(k+'.json')).write_bytes(raw)
                        index[k]=dict(url='https://opendart.fss.or.kr/api/list.json',query=query,
                            sha256=hashlib.sha256(raw).hexdigest(),observed=observed,status=body['status'],
                            rows=len(body['list']),encoding='JSON_REENCODED')
                        (root/'index.json').write_text(json.dumps(dict(day=day,entries=index),indent=2))
                        continue
                rec=take(k,'https://opendart.fss.or.kr/api/list.json',
                    dict(corp_code=corp,bgn_de=day[:4]+'0101',end_de=end if kind=='A' else min(entry_day or day,end),
                         pblntf_ty=kind,last_reprt_at='N',page_count=100,page_no=1))
                if rec['status'] in ('010','011','012','020','HTTPError429','JSONDecodeError'):return
    if not market:return
    for name,bld,mkt in [('session','01501','ALL'),('industry','03901','STK')]:
        status=take(name,'https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd',
            dict(bld='dbms/MDC/STAT/standard/MDCSTAT'+bld,mktId=mkt,trdDd=day,
                 share='1',money='1',locale='ko_KR'),True)
        if status['status'] in ('HTTPError401','HTTPError403','HTTPError429','JSONDecodeError'):break
        if name=='industry' and status.get('rows'):
            take('industry_ksq',status['url'],dict(status['query'],mktId='KSQ'),True)
