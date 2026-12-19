"""Offline observations only. DOTS_PIT_ENTRY_HOLDOUT_20261218 at d3e6a54."""
from pathlib import Path
import json,zipfile,hashlib,sys

def compare(path):
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()=='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
    data={c:{} for c in ['280360','013580','007070','293490']}
    with zipfile.ZipFile(path) as z:
        days=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        for day in days:
            for market in ('stk','ksq'):
                for x in json.loads(z.read(f'krx_live_attempt/{market}_bydd_trd_{day}.json'))['OutBlock_1']:
                    if x['ISU_CD'] in data:
                        data[x['ISU_CD']][day]=[int(x[k].replace(',','')) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC')]
    out={}
    for code,day in [('280360','20261202'),('013580','20261214')]:
        series=[data[code][dt] for dt in days if dt<=day]
        o,h,l,c=series[-1]
        def slope(n):
            return round(100*(sum(v[3] for v in series[-n:])/sum(v[3] for v in series[-n-1:-1])-1),2)
        out[code]=dict(asof=day,close_location_pct=round(100*(c-l)/(h-l),2),ma5_slope_pct=slope(5),ma20_slope_pct=slope(20))
    assert data['293490']['20261118'][2]>11310
    out['293490']='PASS'
    future=days[days.index('20261120')+1:]
    bars=[data['007070'][d] for d in future]
    entry=bars[0][0]
    assert 21800<=entry<=22200 and bars[0][3]<21150
    returns={n:round(100*(bars[1][0]/entry-1),4) if len(bars)>=n else None for n in (5,10,20)}
    out['007070']=dict(entry=entry,exit=bars[1][0],sessions=len(bars),gross_pct_entry_session_included=returns)
    return out
if __name__=='__main__':print(json.dumps(compare(sys.argv[1]),indent=2))
