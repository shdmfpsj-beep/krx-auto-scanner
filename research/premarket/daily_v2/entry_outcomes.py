"""Offline paired research. No orders. Only unambiguous opening observations.
Gross horizon returns use next open after close stop, no assumed profit exits.
"""
from pathlib import Path
from datetime import datetime
import json,sys,hashlib,zipfile
from compare_frozen import load,DAY

def observation(row,bars):
    if row['bucket'] not in ('TOP A','TOP B'): return dict(state='NO_TOP')
    if not row.get('duplicate_clear_20d') or row.get('veto_reasons') or not row.get('band') or not row.get('entry_valid_until'):
        return dict(state='INELIGIBLE')
    lo,hi=row['band']
    stop=row['stop']
    if not (0<stop<lo<=hi and (hi-stop)*100<=5*hi): return dict(state='INVALID_PLAN')
    if not bars: return dict(state='PENDING')
    if datetime.fromisoformat(row['entry_valid_until']).strftime('%Y%m%d')!=bars[0][0]: return dict(state='EXPIRY_MISMATCH')
    day,op,high,low,close=bars[0]
    if op<=stop: return dict(state='PASS_INVALID_OPEN')
    if high<lo or low>hi: return dict(state='PASS_UNREACHED')
    if not lo<=op<=hi: return dict(state='INTRADAY_FILL_UNKNOWN')
    result=dict(state='OPEN_IN_BAND_SCENARIO',entry=op,windows={})
    for n in (5,10,20):
        if len(bars)<n:
            result['windows'][n]=None
            continue
        window=bars[:n]
        idx=next((i for i,b in enumerate(window) if b[4]<stop),None)
        if idx is not None: window=window[:idx+1]
        pending=idx is not None and idx+1>=len(bars)
        exit_price=None if pending else bars[n-1][4] if idx is None else bars[idx+1][1]
        result['windows'][n]=dict(close_stop=idx is not None,exit_basis='PENDING_NEXT_OPEN' if pending else 'NEXT_OPEN' if idx is not None else 'HORIZON_CLOSE',
            horizon_close_pct=round(100*(bars[n-1][4]/op-1),4),
            gross_pct=None if pending else round(100*(exit_price/op-1),4),high_reached_10=max(b[2] for b in window)*100>=110*op,
            high_reached_20=max(b[2] for b in window)*100>=120*op)
    return result

def collect(price_zip,signal_day,codes):
    with zipfile.ZipFile(price_zip) as z:
        dates=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        if signal_day not in dates or dates!=sorted(set(dates)): raise ValueError('calendar')
        series={c:[] for c in codes}
        for day in dates[dates.index(signal_day)+1:][:21]:
            for market in ('stk','ksq'):
                base=f'krx_live_attempt/{market}_bydd_trd_{day}'
                raw=z.read(base+'.json')
                if hashlib.sha256(raw).hexdigest()!=json.loads(z.read(base+'.meta.json'))['sha256']: raise ValueError('digest')
                for x in json.loads(raw)['OutBlock_1']:
                    c=x['ISU_CD']
                    if c not in codes: continue
                    o,h,l,p=(int(x[k].replace(',','')) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC'))
                    if x['BAS_DD']!=day or not 0<l<=min(o,p)<=max(o,p)<=h: raise ValueError('bar')
                    series[c].append((day,o,h,l,p))
            if any(len(v)!=dates.index(day)-dates.index(signal_day) for v in series.values()): raise ValueError('missing or duplicate')
        return series

def paired(old,new,prices):
    baseline=load(old,'57c45edc78b4f1b7aa0e95ced43e58172d01008bb2ccfcf4df5d6fa44e687fe8')
    integrated=load(new,'313437768d5ddfceb244c9e7fb7e86a0964d60ff87f6cf3d791dd3f74e6fa1e0')
    codes={c for group in (baseline,integrated) for c,x in group.items() if x['bucket'] in ('TOP A','TOP B')}
    series=collect(prices,DAY,codes)
    return {k:dict(size=len(g),top={c:observation(r,series[c]) for c,r in g.items() if c in codes and r['bucket'] in ('TOP A','TOP B')}) for k,g in [('technical',baseline),('integrated',integrated)]}
if __name__=='__main__':print(json.dumps(paired(*sys.argv[1:]),indent=2))
