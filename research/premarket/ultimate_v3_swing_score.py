"""ULTIMATE Swing V3.1: user-approved 2026-12-21 KST weights.

Chart 40, value/volume 20, market RS 15, sector 15, upside/reward-risk 10.
Uses existing geometry and official inputs only. Finance remains explanatory.
No new geometry, risk gates, trade approvals, delivery, or orders.
"""
from collections import defaultdict
from ultimate_v3_confirmed_score import finite, fraction, structure_points

WEIGHTS = dict(structure=40, turnover_volume=20, relative_strength=15,
               sector=15, upside_reward_risk=10)
OBSERVATION_AXES = ("turnover_volume", "relative_strength", "sector")


def chart_and_upside(row):
    # Keep precisely the existing geometry admissibility check.
    # Do not reuse the OLD 35-point numerical total: that double-counts upside/risk.
    if structure_points(row) is None:
        return None, None
    hi, stop, r1 = row["band"][1], row["stop"], row["r1"]
    access = {"ENTRY_READY": 12, "NEAR_ENTRY": 8}.get(row.get("price_state"), 0)
    chart = 2 * (8 + access)
    headroom = (r1 - hi) / hi
    reward_risk = (r1 - hi) / (hi - stop)
    upside = 5 * fraction(headroom, .10) + 5 * fraction(reward_risk, 2)
    return chart, upside


def market_components(metrics):
    value, rvol, rs = (metrics.get(k) for k in ("value20", "rvol", "rs"))
    activity = None
    strength = None
    if finite(value) and value >= 0 and finite(rvol) and rvol >= 0:
        activity = (20 / 15) * (8 * fraction(value, 2_000_000_000) + 7 * fraction(rvol - 1, .5))
    if finite(rs):
        strength = 15 * fraction(rs, .10)
    return activity, strength


def summarize(components):
    if set(components) != set(WEIGHTS):
        raise ValueError("incompatible swing axes")
    c={}
    for k, maximum in WEIGHTS.items():
        v=components[k]
        if v is not None and (not finite(v) or not -1e-12 <= v <= maximum+1e-12):
            raise ValueError("invalid swing component: "+k)
        c[k]=None if v is None else round(min(maximum,max(0,v)),3)
    axes=tuple(k for k in WEIGHTS if c[k] is not None)
    weight=sum(WEIGHTS[k] for k in axes)
    points=round(sum(c[k] for k in axes),3)
    return dict(weights=dict(WEIGHTS),components=c,evidence=axes,observed_weight=weight,
                observed_points=points,full_score=points if weight==100 else None)


def score(row, metrics, sector):
    """Live-input signature; only already reviewed sector True/False/None accepted.

    'row' must come from the existing risk/price classifier, not a WATCH reference
    manufactured into a formal entry. Financial metrics are ignored by scoring.
    """
    if sector is not None and type(sector) is not bool:
        raise ValueError("sector requires a reviewed boolean or None")
    chart, upside=chart_and_upside(row)
    activity, rs=market_components(metrics)
    return summarize(dict(structure=chart,turnover_volume=activity,
                           relative_strength=rs,sector=None if sector is None else (15 if sector else 0),
                           upside_reward_risk=upside))


def snapshot_score(row, chart_verified, old_turnover, old_rs, sector_points):
    """Reuse archived, already verified WORK turnover (/15) and RS (/5) components.

    No new KRX retrieval. The old rounded component values can cause a final
    +/- a few thousandths of a point compared to full native precision.
    """
    for v, cap in ((old_turnover,15),(old_rs,5),(sector_points,15)):
        if v is not None and (not finite(v) or not 0<=v<=cap):
            raise ValueError("invalid frozen source score")
    if sector_points not in (None,0,15):
        raise ValueError("sector must be verified 0/15 or None")
    if type(chart_verified) is not bool:
        raise ValueError("formal chart evidence required")
    chart, upside=chart_and_upside(row) if chart_verified else (None,None)
    if chart_verified and chart is None:
        raise ValueError("existing formal chart evidence has invalid geometry")
    return summarize(dict(structure=chart,
                     turnover_volume=None if old_turnover is None else old_turnover*20/15,
                     relative_strength=None if old_rs is None else old_rs*3,
                     sector=sector_points,upside_reward_risk=upside))


def observation50(result):
    """Comparable WATCH score excludes missing geometry; never rescale to 100."""
    c=result["components"]
    return round(sum(c[k] for k in OBSERVATION_AXES),3) if all(c[k] is not None for k in OBSERVATION_AXES) else None


def rank_comparable_slots(eligible):
    """Rank only candidates already classified TOP, within the same tier and coverage.

    Preserve initial slots for incomparable evidence and input order for ties.
    Existing caller handles eligibility and final TOP5 cap.
    """
    top=list(eligible)
    if any(r["bucket"] not in ("TOP A","TOP B") for r in top):
        raise ValueError("existing TOP eligibility required")
    top.sort(key=lambda r:r["bucket"]!="TOP A")
    groups=defaultdict(list)
    for i,r in enumerate(top):
        x=r["ranking_score"]
        if x.get("weights")!=WEIGHTS:raise ValueError("wrong swing weights")
        groups[(r["bucket"],tuple(x["evidence"]))].append(i)
    for slots in groups.values():
        ordered=sorted((top[i] for i in slots),key=lambda r:-r["ranking_score"]["observed_points"])
        for i,r in zip(slots,ordered):top[i]=r
    return top
