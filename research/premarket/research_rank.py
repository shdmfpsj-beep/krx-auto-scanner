"""Order admitted research-only bands without changing any admission decision."""

from fractions import Fraction
from math import isfinite

from pivot_timing_audit import audit_band, safe_integer


def geometry_key(row):
    p=row['research_plan']
    audit=audit_band(p['entry_low'],p['entry_high'],p['structural_stop'])
    upper=audit['entry_high']
    resistance=safe_integer(p['resistance_reference'])
    strength=row['relative_5d_pp']
    if not audit['whole_native_band_within_cap'] or resistance<=upper or not isfinite(strength):
        raise ValueError('UNADMITTED_GEOMETRY_IN_RESEARCH_RANK')
    return (Fraction(upper-audit['fixed_stop'],upper),Fraction(resistance-upper,upper))


def dominates(a,b):
    return a[0]<=b[0] and a[1]>=b[1] and a!=b


def prioritize(rows):
    """Within a headroom group, do not rank strictly worse risk/headroom first."""
    points={r['code']:geometry_key(r) for r in rows}
    if len(points)!=len(rows):
        raise ValueError('DUPLICATE_CODE_IN_RESEARCH_RANK')
    result=[]
    for meets_goal in (True,False):
        pending=sorted((r for r in rows if (points[r['code']][1]>=Fraction(1,10))==meets_goal),
                       key=lambda r:(points[r['code']][0],-points[r['code']][1],r['code']))
        tiers={}
        for k,r in enumerate(pending):
            # Every potential dominator is earlier in this geometry order.
            pt=points[r['code']]
            tiers[r['code']]=1+max((tiers[s['code']] for s in pending[:k]
                                  if dominates(points[s['code']],pt)),default=0)
        pending.sort(key=lambda r:(tiers[r['code']],-r['relative_5d_pp'],
                                    points[r['code']][0],-points[r['code']][1],r['code']))
        result.extend(r|{'research_rank_details':{'resistance_headroom_at_least_10pct':meets_goal,
                       'non_dominated_tier_in_headroom_group':tiers[r['code']]}} for r in pending)
    return result
