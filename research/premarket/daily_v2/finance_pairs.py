"""Research coverage, separate filing periods. No scores or selections."""
import json,hashlib,zipfile,sys
from pathlib import Path
from c3_nextgen_shadow import normalize_payloads
from c3_source_archive import ENDPOINTS
from c3_nextgen_engine import NG_EXCLUDED_TERMS

def paired(path,raw):
    f=json.loads(Path(path).read_bytes())
    assert hashlib.sha256(Path(raw).read_bytes()).hexdigest()==f['source_sha256']
    with zipfile.ZipFile(raw) as z:
        days=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        assert days[-1]==f['asof']
        payloads={(day,ep):json.loads(z.read(f'krx_live_attempt/{ep}_{day}.json'))['OutBlock_1'] for day in days for ep in ENDPOINTS.values()}
    series,_,_,_=normalize_payloads(payloads,days)
    names={x['code']:x['name'] for x in series}
    out={}
    for c,x in f['rows'].items():
        if c not in names or any(k in names[c] for k in NG_EXCLUDED_TERMS) or c in ('003090','122900','145720'):continue
        pair={}
        for year in ('2025','2026'):
            items=x.get(year,{}).get('CFS',{})
            if len(items)!=1:break
            key,v=next(iter(items.items()))
            if key[:8]>=f['asof'] or any(type(v.get(k))!=int for k in ('sales','op')):break
            pair[year]=dict(receipt=key,**v)
        if len(pair)==2:
            out[c]=dict(name=names[c],financials=pair,both_ytd_up=all(pair['2026'][k]>pair['2025'][k]>0 for k in ('sales','op')))
    return dict(asof=f['asof'],mapped=f['additional_mapped'],any_amount=len(f['rows']),market_valid=len(series),pairs=len(out),positive_ytd_growth=sum(x['both_ytd_up'] for x in out.values()),scope='CFS nine months, distinct filings. Q3 standalone, restatements, product exclusions and PIT not verified. Not eligible for selection.',rows=out,trade_approved=False,delivery_authorized=False)
if __name__=='__main__':print(json.dumps(paired(*sys.argv[1:]),ensure_ascii=False,indent=2))
