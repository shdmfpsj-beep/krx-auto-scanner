"""Run python bridge.py DAY RAW_SHA256 NEXT_SESSION [PREVIOUS_DAY] in private input directory.
Use '-' for NEXT_SESSION on initial import. Later imports require the previous
bridge_DAY directory and a sector delta ZIP with audit.json and two CSVs.
NEXT_SESSION is the expected trading date supplied by the trading calendar.
Outputs are private staging files, never a certification or trading signal.
"""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
from datetime import datetime
import json,sys,re,tempfile
def check(ok):
    if not ok: raise ValueError("Inconsistent evidence or date")
def digest(b): return sha256(b).hexdigest()
def build(day,raw,expected,previous=None):
    check(re.fullmatch("[0-9]{8}",day))
    datetime.strptime(day,'%Y%m%d')
    check(re.fullmatch('[a-f0-9]{64}',raw))
    initial=day=='20261218'
    check((initial and not previous and expected=='-') or
          (not initial and day==expected and previous and previous<day and re.fullmatch('[0-9]{8}',previous)))
    target=Path('bridge_'+day)
    check(not target.exists())
    session=Path(f'KRX_session_{day}.zip').read_bytes()
    delta=Path('KRX_12025_'+('40d_' if initial else 'delta_')+day+'.zip').read_bytes()
    if initial:
        check(digest(session)=='6b58d1f776aac8e7607dc6e94e239c628e00334affb42301b260485701f8a855')
        check(digest(delta)=='2fc245953508f841a034c2c12f117e0c0107d64be846801d11212b8d352a1090')
    from io import BytesIO
    with ZipFile(BytesIO(session)) as z:
        m=json.loads(z.read('manifest.json'));s=m['session'];r=s['download_receipt_sha256']
        check(m['asof']==day==s['asof'] and m['price_set']==raw and s['complete'] is True)
        check(digest(z.read('session.csv'))==s['sha256'] and digest(z.read(r))==r)
    rows={}; markets={'KOSPI','KOSDAQ'}
    def add(data,n,last):
        with ZipFile(BytesIO(data)) as z:
            audit=json.loads(z.read('audit.json'))
            dates={a['day'] for a in audit}
            check(len(dates)==n and max(dates)==last and len(audit)==2*n)
            for a in audit:
                d,k=a['day'],a['market']
                check(re.fullmatch("[0-9]{8}",d))
                datetime.strptime(d,'%Y%m%d')
                check(k in markets and (d,k) not in rows and a['matched'] is True)
                b=z.read(f'sector_history/{d}/{k}.csv')
                check(digest(b)==a['sha256'])
                rows[d,k]=(a,b)
    if previous:
        p=Path('bridge_'+previous)
        old=(p/'history.zip').read_bytes()
        check(digest(old)==json.loads((p/'index.json').read_text())['history'])
        add(old,40,previous)
    add(delta,40 if initial else 1,day)
    dates=sorted({d for d,k in rows})[-40:]
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        p=Path(tmp)/'stage';p.mkdir()
        (p/'session.zip').write_bytes(session)
        audit=[]
        with ZipFile(p/'history.zip','w',ZIP_DEFLATED) as z:
            for d in dates:
                for k in sorted(markets):
                    a,b=rows[d,k];audit.append(a)
                    z.writestr(f'sector_history/{d}/{k}.csv',b)
            z.writestr('audit.json',json.dumps(audit))
        idx=dict(asof=day,price_set=raw,receipt=r,session=digest(session),sector_input=digest(delta),
                 history=digest((p/'history.zip').read_bytes()),dates=dates,previous=previous,
                 certification_applied=False,score_applied=False)
        (p/'index.json').write_text(json.dumps(idx,indent=2))
        p.rename(target)
if __name__=='__main__': build(*sys.argv[1:])
