"""Carry the frozen finance evidence only. Native eligibility is always date-specific."""
from pathlib import Path
import json,hashlib,zipfile
from c3_source_archive import ENDPOINTS
from c3_nextgen_shadow import normalize_payloads
from prior_support import zones,observe,panel

BASE='20261218'
ID=17316486604
PIN='25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4'
def seed(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=PIN: raise ValueError('finance seed hash')
    d=json.loads(zipfile.ZipFile(path).read('actual_classification.json'))
    assert d['asof']==BASE and d['trade_approved'] is False and d['delivery_authorized'] is False
    result={}
    for r in d['candidate_disposition']:
        g=r['source_growth'] or {}
        if g.get('score') is None:continue
        assert g['score_period']=='NINE_MONTH_CUMULATIVE' and g['receipt'][:8]<BASE
        basis=g.get('score_basis')
        if not basis:
            x=g['growth']
            basis=dict(sales_yoy=x['sales_yoy_pct'],op_yoy=x['op_yoy_pct'],margin=x['margin_pct'],margin_change=x['margin_yoy_pp'])
        c=r['code']
        result[c]=dict(code=c,name=r['name'],score_basis=basis,score=g['score'],score_period=g['score_period'],
            receipt=g['receipt'],source_url=g['source_url'],official_statement_rows=g['official_statement_rows'],
            both_periods_growing=g['both_periods_growing'],finance_asof=BASE,finance_artifact=ID,
            amendment_chain_verified=False,research_only=True,approved=False,trade_approved=False)
    assert len(result)==349
    return result

def merge(day,market,native,fresh,cache):
    if day<=BASE:raise ValueError('requires newer panel')
    merged=dict(fresh)
    skipped={}
    for c,g in cache.items():
        if c in fresh:continue
        if not g['both_periods_growing'] and c not in native:continue
        s=market.get(c)
        if not s or s['name']!=g['name'] or s['bars'][-1]['date']!=day:
            skipped[c]='NAME_OR_MARKET_PANEL_UNAVAILABLE'
            continue
        merged[c]=dict(g,close=int(s['bars'][-1]['close']))
    return merged,skipped

def attach(day,days,native,grow):
    from source import api,download,origins
    cache=seed(download(json.loads(api(f'artifacts/{ID}')))[0])
    dates,market=panel('raw.zip')
    if dates!=days:raise ValueError('calendar mismatch')
    merged,skipped=merge(day,market,native,grow,cache)
    meta=dict(artifact=ID,finance_asof=BASE,retained=len(merged)-len(grow),skipped=skipped,prior_support='PENDING')
    if days[-2]<BASE:return merged,meta
    # Read prior archive only. A missing snapshot must not cause a live request.
    try:
        prev=origins(days[-2])
    except ValueError as err:
        if not str(err).startswith('No verified base'):raise
        return merged,meta
    if prev[0][:2]!=('work_complete',days[-2]):return merged,meta
    old,lookup=panel(prev[0][4])
    if old[1:]!=days[:-1]:raise ValueError('prior session mismatch')
    observations={}
    for c in sorted(set(merged)|set(native)):
        if c not in lookup or c not in market:continue
        b=market[c]['bars']
        if lookup[c]['bars'][1:]!=b[:-1]:continue
        observations[c]=observe(zones(lookup[c]['bars']),b[-2]['close'],b[-1])
    meta.update(prior_support=observations,prior_day=old[-1])
    return merged,meta
