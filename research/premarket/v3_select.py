"""Replay WORK eligibility on the frozen evidence, using V3 full scores within tiers."""
from math import isfinite
from collections import Counter
from datetime import datetime,timezone
from v3_daily_join import require
from ultimate_v3_confirmed_score import structure_points

# Exact practical_top5.py proximity, pinned 81d4e3c6.
MAX_GAP_PCT = 3  # Above the band; never raises the actual buy ceiling.
MAX_GAP_ATR = 2/3  # No pursuit beyond these limits; an unvalidated research policy.


def finite(x):
    return type(x) in (int, float) and isfinite(x)


def proximity(close, low, high, stop, resistance, atr):
    if (not all(type(x) is int for x in (close, low, high, stop, resistance))
            or not 0 < stop < low <= high < resistance):
        return 'INVALID_GEOMETRY'
    if 20*(high-stop) > high:
        return 'STOP_RISK_ABOVE_5PCT'
    if close < low:
        return 'BELOW_BAND_NEEDS_NEW_CONFIRMATION'
    if close >= resistance:
        return 'RESISTANCE_ALREADY_REACHED'
    if close <= high:
        return 'ENTRY_READY'
    distance = close-high
    if (not finite(atr) or atr <= 0 or 100*distance > MAX_GAP_PCT*high
            or distance > MAX_GAP_ATR*atr):
        return 'TOO_FAR_ABOVE_BAND'
    return 'NEAR_ENTRY'



def valid_prices(row,close):
    band=row.get('band')
    if not isinstance(band,(list,tuple)) or len(band)!=2 or all(v is None for v in band):
        return 'NO_CONFIRMED_ENTRY_BAND'
    lo,hi=band
    disallowed={'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE','NO_VALID_ENTRY_BAND'}
    if row.get('close')!=close or disallowed.intersection(row['reasons']):
        return 'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE'
    return proximity(close,lo,hi,row.get('stop'),row.get('r1'),row.get('atr14'))



def select(snapshot,scored,now=None,*,eligible_plans=frozenset()):
    now=now or datetime.now(timezone.utc)
    require(all(snapshot[k]==scored[k] for k in ('asof','source_sha256','source_artifact')))
    rows={r['code']:r for r in scored['rows']}
    evidence=snapshot['candidate_disposition']
    require(len(evidence)==len(rows)==len(scored['rows']) and {x['code'] for x in evidence}==rows.keys())
    market=all(snapshot.get(k) is True for k in ('regular_session_certified','duplicate_scope_verified','source_complete','signal_active'))
    active=now<datetime.fromisoformat(snapshot['expiry'])
    counts=Counter()
    eligible=[]
    review=False
    for r in evidence:
        code=r['code']
        item=rows[code]
        state=valid_prices(r,r['close'])
        counts[state]+=1
        require(r['price_state']==state and item['bucket']==r['bucket'])
        if state not in ('ENTRY_READY','NEAR_ENTRY'):continue
        if r['veto_reasons'] or r['bucket']=='EXCLUDED':continue
        if r['bucket']=='REVIEW' or not r['core_pass'] or r['core_risk_reasons']:
            review=True
            continue
        if not (code in eligible_plans and state=='ENTRY_READY' and r['bucket']=='WATCH' and not r['reasons']) and r['bucket'] not in ('TOP A','TOP B') and r.get('reasons')!=['BELOW_SHARED_TOP5_CAP']:continue
        if r['technical_reasons'] or r.get('legacy_observation_only') or not r.get('duplicate_clear_20d'):continue
        if r.get('entry_valid_until') is None or now>=datetime.fromisoformat(r['entry_valid_until']):continue
        if item['total'] is None or item['missing']:
            review=True
            continue
        eligible.append(dict(code=code,tier='TOP A' if state=='ENTRY_READY' else 'TOP B',score=item['total']))
    eligible.sort(key=lambda r:(r['tier'],-r['score'],r['code']))
    top=eligible[:5] if market and active else []
    decision='HOLD' if not market or not active else 'RESEARCH_TOP' if top else 'HOLD' if review else 'CASH'
    return dict(asof=snapshot['asof'],decision=decision,top=top,states=dict(counts),
        active=active,market_verified=market,trade_approved=False,delivery_authorized=False,orders_enabled=False)
