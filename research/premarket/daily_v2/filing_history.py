"""Read disclosure metadata only for unresolved Q3 matches. Never fetch statements."""
from pathlib import Path
import hashlib,json,zipfile,os,time,re,concurrent.futures
from urllib.parse import urlencode
from urllib.request import urlopen
from collections import Counter

def read(file,pin,member):
    assert hashlib.sha256(Path(file).read_bytes()).hexdigest()==pin
    return json.loads(zipfile.ZipFile(file).read(member))

def main():
    a=read('audit.zip','25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4','audit560.json')
    q=read('quarter.zip','c33ebe47e22f95c2582dd8f186f3317262bb08ebc4c25de38a318bbaaa7453cc','quarter.json')
    old=read('finance.zip','fa6622f1d2d9406cdaefd55f1ad47c387008938682bb960fdffccf53762589c1','finance.json')['rows']
    todo=[r['code'] for r in a['rows'] if r['financial']['status']!='MATCH']
    assert len(todo)==56
    def one(c):
        time.sleep(.6)
        corp=q[c]['corp_code']
        args=dict(crtfc_key=os.environ['DART_API_KEY'],corp_code=corp,bgn_de='20251001',end_de='20261218',pblntf_detail_ty='A003',last_reprt_at='N',page_count=100)
        try:
            with urlopen('https://opendart.fss.or.kr/api/list.json?'+urlencode(args),timeout=25) as f:
                doc=json.loads(f.read(2000000))
            if doc['status']!='000' or int(doc['total_count'])!=len(doc['list']):return dict(status='INCOMPLETE')
            hits=[]
            for v in doc['list']:
                if v['corp_code']!=corp or v['stock_code']!=c or v['rcept_dt']>'20261218':return dict(status='SCOPE')
                if '분기보고서' in v['report_nm']:
                    hits.append(dict(receipt=v['rcept_no'],date=v['rcept_dt'],title=v['report_nm'],remark=v.get('rm','')))
            refs=[next(iter(old[c][y]['CFS'])) for y in ('2025','2026')]
            titles={r['receipt']:r['title'] for r in hits}
            if not all(k in titles for k in refs):return dict(status='MISSING_REFERENCE',reports=hits)
            keys={re.sub(r'^.*?분기보고서','분기보고서',titles[k]).replace(' ','') for k in refs}
            linked=[r for r in hits if re.sub(r'^.*?분기보고서','분기보고서',r['title']).replace(' ','') in keys]
            return dict(status='MATCHED',references=refs,reports=linked,correction_flag=any('정정' in x['title'] or '정' in x['remark'] for x in linked))
        except Exception as e:return dict(status=type(e).__name__)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        result=dict(zip(todo,pool.map(one,todo)))
    print(Counter(x['status'] for x in result.values()))
    Path('filing_history.json').write_text(json.dumps(dict(asof='20261218',rows=result,trade_approved=False,delivery_authorized=False),ensure_ascii=False))
if __name__=='__main__':main()
