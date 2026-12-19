"""Only missing same-filing CFS evidence. No scoring or live delivery."""
import concurrent.futures,hashlib,json,os,re,threading,time,zipfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from dart_financial_screen import corp_codes
from collections import Counter
codes=json.loads(Path(__file__).with_name('scope560.json').read_text())
assert len(set(codes))==len(codes)==560
archive=Path('finance.zip')
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='fa6622f1d2d9406cdaefd55f1ad47c387008938682bb960fdffccf53762589c1'
old=json.loads(zipfile.ZipFile(archive).read('finance.json'))['rows']
key=os.environ['DART_API_KEY']
try: ids=corp_codes(key)
except Exception: raise RuntimeError('DART_MAP_UNAVAILABLE') from None
halt=threading.Event()
def one(c):
    if halt.is_set() or c not in ids:return {'status':'SKIPPED'}
    time.sleep(0.55)
    params=dict(crtfc_key=key,corp_code=ids[c],bsns_year='2026',reprt_code='11014',fs_div='CFS')
    try:
        with urlopen('https://opendart.fss.or.kr/api/fnlttSinglAcntAll.json?'+urlencode(params),timeout=24) as response:
            raw=response.read(5000000)
        d=json.loads(raw)
        status=d.get('status')
        if status in ('020','010','011','012'): halt.set()
        if status!='000':return dict(status=status if re.fullmatch('[0-9]{3}',status or '') else 'INVALID')
        receipt,=old[c]['2026']['CFS']
        rows=[]
        for x in d['list']:
            if x.get('sj_div') not in ('IS','CIS'):continue
            if x.get('account_id') not in ('ifrs-full_Revenue','ifrs_Revenue','ifrs-full_RevenueFromContractsWithCustomers','dart_OperatingIncomeLoss') and x.get('account_nm','').replace(' ','') not in ('매출액','영업이익','영업이익(손실)'):continue
            if (x['rcept_no'],x['corp_code'],x['bsns_year'],x['reprt_code'])!=(receipt,ids[c],'2026','11014'):return dict(status='IDENTITY_MISMATCH')
            rows.append({k:x.get(k) for k in ('sj_div','account_id','account_nm','currency','thstrm_nm','frmtrm_q_nm','thstrm_amount','frmtrm_q_amount','thstrm_add_amount','frmtrm_add_amount')})
        return dict(status='000',receipt=receipt,corp_code=ids[c],payload_sha256=hashlib.sha256(raw).hexdigest(),rows=rows)
    except Exception as exc:return dict(status=type(exc).__name__)
out={}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    futures={pool.submit(one,c):c for c in codes}
    for job in concurrent.futures.as_completed(futures):
        out[futures[job]]=job.result()
        if len(out)%20==0:
            Path('quarter.json').write_text(json.dumps(out,ensure_ascii=False))
            print(len(out),Counter(x['status'] for x in out.values()),flush=True)
assert len(out)==560 and not halt.is_set()
