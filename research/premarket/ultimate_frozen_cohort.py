"""Connect the existing first-pullback plan to the common research queue."""
from math import isfinite

from scanner import valid_day
from ultimate_first_pullback import ROUTE


def finite_number(v):
    return type(v) in (int,float) and isfinite(v)


def date_chain(row,asof):
    dates=tuple(row.get(k) for k in ('turnover_lead_on','breakout_on','first_retest_on','reclaim_on'))
    return (all(isinstance(d,str) and valid_day(d) for d in dates)
            and dates[0]<dates[1]<dates[2]<dates[3]==asof==row.get('asof'))


def override_flags(row):
    return (row.get('trade_approved') is False and row.get('finance')=='REVIEW_REQUIRED'
            and row.get('route')==ROUTE and row.get('expires_next_session') is True
            and row.get('entry_state') in ('A_GEOMETRY_NO_FILL','B_GEOMETRY_RETRACE_OR_PASS'))

def attach(existing, pullback, relative, attention, asof):
    # Existing verified plan/score stays authoritative; matching a method is
    # informative but never itself a second candidate or a score boost.
    index={row['code']:dict(row) for row in existing}
    if len(index)!=len(existing):
        raise ValueError('DUPLICATE_EXISTING_TECHNICAL_PLAN')
    route_seen=set()
    for row in pullback:
        code=row['code']; route=row['route']
        if code in route_seen:
            raise ValueError('DUPLICATE_FIRST_PULLBACK_PLAN')
        route_seen.add(code)
        b0,b1,stop,r1=(row[k] for k in ('entry_low','entry_high','structural_stop','resistance_reference'))
        if not (date_chain(row,asof) and override_flags(row) and
                all(type(v) is int for v in (b0,b1,stop,r1)) and
                0<stop<b0<=b1<r1 and 20*(b1-stop)<=b1):
            raise ValueError('INVALID_FIRST_PULLBACK_HANDOFF')
        if code in index:
            old=index[code]
            old['also_observed_routes']=sorted(set(old.get('also_observed_routes',[]))|{route})
            continue
        strength=(relative.get(code) or {}).get('relative_to_median_5d_pp')
        rv=((attention.get(code) or (None,None,{}))[2] or {}).get('market_share_5d_vs_prior20_multiple')
        if not finite_number(strength) or strength<=0:
            raise ValueError('FIRST_PULLBACK_RELATIVE_STRENGTH_MISMATCH')
        index[code]={'code':code,'source':'RESEARCH_TECHNICAL_SHORTLIST_PENDING_INDEPENDENT_FINANCE',
                     'route':route,'finance_state':'NOT_ADJUDICATED_IN_NATIVE_POOL',
                     'relative_5d_pp':strength,'turnover_share_multiple':rv if finite_number(rv) else None,
                     'research_plan':{'entry_low':b0,'entry_high':b1,'structural_stop':stop,
                        'resistance_reference':r1,'setup_first_usable_on':asof,'band_computed_asof':asof,
                        'band_basis':route,'planned_risk_pct_at_upper':round(100*(b1-stop)/b1,4),
                        'headroom_to_resistance_pct_from_upper':round(100*(r1-b1)/b1,4),
                        'entry_state':{'A_GEOMETRY_NO_FILL':'IN_BAND_AT_SNAPSHOT_NOT_FILL',
                          'B_GEOMETRY_RETRACE_OR_PASS':'WAIT_FOR_PULLBACK_INTO_BAND_OR_PASS'}[row['entry_state']],
                        'expiry_policy':'NEXT_REGULAR_SESSION_ONLY_RESEARCH_ASSUMPTION',
                        'stop_policy':'CLOSE_BELOW_FIXED_STOP_NO_REALIZED_LOSS_GUARANTEE'}}
    return list(index.values())
