"""One bounded OpenDART gap check. No decision changes from intraday observations."""
import json,os,hashlib,sys,re
from pathlib import Path
from datetime import datetime
from work_krx_intake import get,KST

URL='https://opendart.fss.or.kr/api/list.json'

def parse(data,code,corp,start,end):
    if data.get('status')=='013' and not data.get('list'):return 'NO_ROWS',[]
    if data.get('status')!='000':return 'QUERY_FAILED',[]
    rows=data['list']
    if (int(data['total_page'])!=1 or int(data['page_no'])!=1 or not rows or
            len(rows)!=int(data['total_count']) or len({r['rcept_no'] for r in rows})!=len(rows)):
        return 'INCOMPLETE',[]
    result=[]
    for r in rows:
        n=r['rcept_no']
        if (r['corp_code']!=corp or r['stock_code']!=code or not re.fullmatch('[0-9]{14}',n)
                or r['rcept_dt']!=n[:8] or not start<=n[:8]<=end):return 'CONFLICT',[]
        result.append({k:r.get(k) for k in ('rcept_no','rcept_dt','report_nm','rm')})
    return 'INDEX_ONLY',result

def capture(report,out):
    key=os.environ.get('WORK_STANDARD_DART_KEY')
    if not key or datetime.now(KST).strftime('%Y%m%d')!='20261214':
        print('NO_NEW_CAPTURE')
        return
    out.mkdir(exist_ok=True)
    rows=json.loads(report.read_bytes())['rows']
    idx={}
    for row in rows:
        f=row['findings']
        if not f.get('halt_signal_day') or f.get('periodic_check',{}).get('state')!='MATCHED_IN_PERIODIC_INDEX':
            continue
        c=row['code']
        corp=f['audit']['corp_code']
        for category,start,end in [('F','20260101','20261214'),('I','20261212','20261214'),
                                   ('B','20261212','20261214'),('A','20261214','20261214')]:
            name=c+'_'+category
            q=dict(corp_code=corp,bgn_de=start,end_de=end,pblntf_ty=category,last_reprt_at='N',page_count=100,page_no=1)
            entry=idx[name]=dict(query=q,url=URL,code=c)
            try:
                raw=get(URL,dict(q,crtfc_key=key))
                if key.encode() in raw:raise ValueError('RESPONSE')
                data=json.loads(raw)
                status,items=parse(data,c,corp,start,end)
                entry.update(state=status,documents=items,sha256=hashlib.sha256(raw).hexdigest(),
                             observed=datetime.now(KST).isoformat())
                if status in ('NO_ROWS','INDEX_ONLY'):(out/(name+'.json')).write_bytes(raw)
            except Exception as err:
                entry.update(state='FAILED_'+type(err).__name__)
            print(name,entry['state'],[(r['rcept_no'],r['report_nm']) for r in entry.get('documents',[])])
            (out/'index.json').write_text(json.dumps(idx,ensure_ascii=False,indent=2))
if __name__=='__main__':capture(Path(sys.argv[1]),Path(sys.argv[2]))
