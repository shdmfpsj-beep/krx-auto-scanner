"""NEXTGEN-only observations for previously unscanned growth inputs."""
import json,hashlib,zipfile
from pathlib import Path
from statistics import median
from datetime import datetime
from c3_source_archive import ENDPOINTS,validate_payloads
from c3_nextgen_shadow import normalize_payloads
from c3_nextgen_engine import analyze_symbol
from c3_nextgen_operating import candidate
from work_krx_kind import excluded_product
PIN='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
DAY='20261218'
def inputs():
    assert hashlib.sha256(Path('raw.zip').read_bytes()).hexdigest()==PIN
    with zipfile.ZipFile('raw.zip') as z:
        days=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        assert len(days)==60 and days[-1]==DAY
        data={(d,e):json.loads(z.read(f'krx_live_attempt/{e}_{d}.json'))['OutBlock_1'] for d in days for e in ENDPOINTS.values()}
    validate_payloads(data,days)
    series=normalize_payloads(data,days)[0]
    med={m:median(s['bars'][-1]['close']/s['bars'][-21]['close']-1 for s in series if s['market']==m) for m in ('KOSPI','KOSDAQ')}
    codes=json.loads(Path(__file__).with_name('scope560.json').read_bytes())
    lookup={s['code']:s for s in series}
    for code in codes:
        s=lookup[code]
        t=analyze_symbol(s['bars'],s['market'],code,s['name'],med[s['market']],PIN)
        yield code,s,t

def inspect(s,t,expiry,day=DAY):
    m=t['metrics']
    close=int(m['close'])
    p=t.get('representative_plan') or {}
    g=None
    if p.get('valid'):
        a=p['geometry']
        lo,hi,stop=a['entry_low'],a['entry_high'],a['stop']
        r1,r2=p['targets'].get('r1'),p['targets'].get('r2')
        if r1 and 0<stop<lo<=hi<r1 and 20*(hi-stop)<=hi:
            if not r2 or r2<=r1:r2=None
            low=s['bars'][-1]['low']
            recovery=low<=hi and close>=lo and close>s['bars'][-2]['close'] and 2*close>=s['bars'][-1]['high']+low
            g=dict(low=lo,high=hi,stop=stop,r1=r1,r2=r2,within_band=lo<=close<=hi,risk_pct=100*(hi-stop)/hi,recovered=recovery,expiry=expiry,status='REFERENCE_ONLY')
    native=candidate(t,expiry)
    product=excluded_product(s['code'],s['name'],day,s['market'],datetime.strptime(day,'%Y%m%d').replace(hour=15,minute=30,tzinfo=datetime.fromisoformat(expiry).tzinfo))
    return dict(code=s['code'],name=s['name'],close=close,market=s['market'],reference_geometry=g,native_verified=bool(native and native['geometry_validated']),kind_exclusion=product,overheated=t['overheated'],nextgen_reasons=t['reasons'],metrics={k:m[k] for k in ('rs','value20','rvol','atr14')})
if __name__=='__main__':
    with zipfile.ZipFile('prior.zip') as z:expiry=json.loads(z.read('scope.json'))['expiry']
    rows=[inspect(s,t,expiry) for c,s,t in inputs()]
    print(len(rows),sum(x['native_verified'] for x in rows),sum(bool(x['reference_geometry']) for x in rows),sum(bool(x['kind_exclusion']) for x in rows))
    Path('technical560.json').write_text(json.dumps(rows,ensure_ascii=False,allow_nan=False))
