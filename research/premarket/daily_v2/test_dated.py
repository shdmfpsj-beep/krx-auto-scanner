"""Synthetic rows only, no certificates persisted."""
import json,tempfile
from datetime import datetime,timezone
from pathlib import Path
from hashlib import sha256
from dated_evidence import session
from work_krx_provenance import ENDPOINTS
day='20000103'
pin='f'*64
raw={}
for n,(market,ep) in enumerate(ENDPOINTS.items(),1):
    raw[day,ep]=[dict(ISU_CD=str(n),BAS_DD=day,MKT_NM=market,TDD_OPNPRC='2',TDD_HGPRC='3',TDD_LWPRC='1',TDD_CLSPRC='2',ACC_TRDVOL='5',ACC_TRDVAL='10')]
def trial(root,case):
    csv='종목코드,시장구분,시가,고가,저가,종가,거래량,거래대금\n1,KOSPI,2,3,1,2,5,10\n'
    if case!='partial':csv+='2,KOSDAQ,2,3,1,'+('3' if case=='close' else '2')+',5,10\n'
    (root/'session.csv').write_bytes(csv.encode())
    h=sha256(csv.encode()).hexdigest()
    when='2000-01-04T08:00:00+09:00'
    ticket=json.dumps(dict(screenId='MDCSTAT015',trdDd=day if case!='date' else '20000104',mktId='ALL' if case!='market' else 'STK',share='1',money='1',observed_at=when,sha256=h)).encode()
    key=sha256(ticket).hexdigest()
    (root/key).write_bytes(ticket)
    doc=dict(asof=day,price_set=pin if case!='pin' else '0'*64,session=dict(asof=day,market_scope=['KOSPI','KOSDAQ'],format='MDCSTAT015_CSV',complete=True,observed_at=when,sha256=h,download_receipt_sha256=key,url='https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015'))
    (root/'manifest.json').write_text(json.dumps(doc))
    return session(root,day,pin,[day],raw,datetime(2000,1,4,tzinfo=timezone.utc))
with tempfile.TemporaryDirectory() as tmp:
    assert trial(Path(tmp),'match')['rows']==2
    for case in ('date','market','pin','partial','close'):
        try:trial(Path(tmp),case)
        except ValueError:continue
        raise AssertionError(case)
print('SYNTHETIC_SESSION_ACCEPT_1_REJECT_5')
