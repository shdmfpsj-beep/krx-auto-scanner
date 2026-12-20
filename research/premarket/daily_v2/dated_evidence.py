"""Load reviewed session, listing and issuer documents without altering WORK."""
import json,zipfile,re
from hashlib import sha256
from pathlib import Path
from datetime import datetime,timezone
from work_krx_provenance import market_scan
from work_krx_evidence import historical_prices,scoped_risks

def reference(day,pin):
    path=Path(__file__).with_name('evidence_refs')/(day+'.json')
    if not path.exists():return None
    ref=json.loads(path.read_bytes())
    if (ref['asof']!=day or ref['source_sha256']!=pin or type(ref['artifact'])!=int or
        not re.fullmatch('[0-9a-f]{64}',ref['sha256'])):raise ValueError('dated evidence scope')
    return ref

def materialize(ref,root):
    from source import api,download
    key=ref['artifact']
    info=json.loads(api(f'artifacts/{key}'))
    if info['id']!=key or info['digest']!='sha256:'+ref['sha256']:raise ValueError('evidence pin')
    path,digest=download(info)
    if digest!=ref['sha256']:raise ValueError('evidence archive')
    with zipfile.ZipFile(path) as z:
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('duplicate documents')
        for name in z.namelist():
            if name in ('manifest.json','session.csv','listing.json','risk.json') or re.fullmatch('[0-9a-f]{64}',name):
                (root/name).write_bytes(z.read(name))

def session(root,day,pin,dates,payloads,cutoff):
    doc=json.loads((root/'manifest.json').read_bytes())
    item=doc['session']
    if (doc['asof']!=day or doc['price_set']!=pin or dates[-1]!=day or item['asof']!=day
        or item['format']!='MDCSTAT015_CSV' or item['complete'] is not True
        or item['market_scope']!=['KOSPI','KOSDAQ']):raise ValueError('session scope')
    _,ohlc=market_scan(payloads,dates)
    if {r['MKT_NM'] for r in ohlc.values()}!={'KOSPI','KOSDAQ'}:raise ValueError('missing market')
    result=historical_prices(root,item,day,cutoff,ohlc)
    return dict(result,receipt=item['download_receipt_sha256'],csv=item['sha256'])

def resolve(d,dates,payloads):
    from tempfile import TemporaryDirectory
    from work_krx_dated import reviewed
    from swing_core_finance import listing_evidence
    day,pin=d['asof'],d['source_sha256']
    cutoff=min(datetime.now(timezone.utc),datetime.fromisoformat(d['expiry']))
    old,_=reviewed(day,pin,dates,cutoff)
    scope=old.get('price_scope') or {}
    certified=scope.get('asof')==day and scope.get('asof_ohlc') is True and old.get('price_set')==pin
    ref=d.get('dated_evidence')
    if ref!=reference(day,pin):raise ValueError('stale evidence key')
    listing,risk={},{}
    audit={'asof':day,'source_sha256':pin,'session':'WORK' if certified else 'DATA_PENDING'}
    if ref:
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            materialize(ref,root)
            manifest=json.loads((root/'manifest.json').read_bytes())
            if (manifest['asof'],manifest['price_set'])!=(day,pin):raise ValueError('manifest scope')
            if 'session' in manifest:
                audit['export']=session(root,day,pin,dates,payloads,cutoff)
                certified=True
                audit['session']='MDCSTAT015_CSV'
            if 'listing_sha256' in manifest:
                listing=listing_evidence(root/'listing.json',manifest['listing_sha256'],day)
            if 'risk_sha256' in manifest:
                risk,_,invalid=scoped_risks(root/'risk.json',manifest['risk_sha256'],day,pin,cutoff)
                audit['invalid_rows']=len(invalid)
    audit.update(listing_rows=len(listing),risk_rows=len(risk))
    return certified,listing,risk,audit
