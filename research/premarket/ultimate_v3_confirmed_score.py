"""Approved ULTIMATE V3.0 scoring, separate from trading and risk policy.

Approval: 2026-12-21 KST. Fixed maxima 35/25/20/15/5.
Caller provides existing verified geometry, comparable financial period,
native technical metrics and reviewed sector boolean. No new data acquisition,
classification, orders, deliveries or score from missing inputs.
Financial percentages are percentage points; native rs is a fraction.
"""
from math import isfinite
from collections import defaultdict

WEIGHTS = dict(structure=35, growth=25, profitability=20,
               sector=15, turnover_relative_strength=5)


def finite(v):
    return type(v) in (int, float) and isfinite(v)


def fraction(value, target):
    return min(1.0, max(0.0, value / target))


def structure_points(row):
    # Exact previous WORK chart structure formula. No new price generation.
    lo, hi = row.get("band") or [None, None]
    stop, r1, price = (row.get(k) for k in ("stop", "r1", "close"))
    if (all(type(x) is int for x in (lo, hi, stop, r1, price))
            and 0 < stop < lo <= hi < r1 and 20 * (hi - stop) <= hi
            and "UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE" not in row.get("reasons", [])):
        access = {"ENTRY_READY": 12, "NEAR_ENTRY": 8}.get(row.get("price_state"), 0)
        return 8 + access + 10 * fraction((r1 - hi) / hi, .10) + 5 * (1 - 20 * (hi - stop) / hi)
    return None


def finance_components(q):
    """Only comparable, verified inputs from one reporting period.

    The caller's established finance evidence gate masks both axes when unavailable.
    Never use an old composite score as input. The old verified turnaround flag
    may be reused. Prior-period operating profit is optional when the verified
    YoY value or turnaround flag already establishes the comparison.
    """
    sales = q.get("sales_yoy_pct")
    op = q.get("operating_profit_krw")
    op_yoy = q.get("op_yoy_pct")
    prior = q.get("operating_profit_prior_krw")
    turnaround = q.get("state") == "TURNAROUND_REPORTED"
    op_component = None
    if finite(op):
        if op > 0 and (turnaround or (finite(prior) and prior <= 0)):
            op_component = 12.5
        elif op <= 0 and (finite(prior) or finite(op_yoy)):
            op_component = 0.0
        elif op > 0 and finite(op_yoy):
            op_component = 12.5 * fraction(op_yoy, 30)
    growth = (12.5 * fraction(sales, 20) + op_component
              if finite(sales) and op_component is not None else None)
    margin, improvement = (q.get(k) for k in ("margin_pct", "margin_yoy_pp"))
    # Preserve old 5:4 relative weighting, scaled to exactly 20.
    profit = ((20 / 9) * (5 * fraction(margin, 15) + 4 * fraction(improvement, 4))
              if finite(margin) and finite(improvement) else None)
    return growth, profit


def activity_points(metrics):
    value, rvol, rs = (metrics.get(k) for k in ("value20", "rvol", "rs"))
    if not (finite(value) and value >= 0 and finite(rvol) and rvol >= 0 and finite(rs)):
        return None
    # Same thresholds; original 15:5 split reduced proportionally to 5.
    return 2 * fraction(value, 2_000_000_000) + 1.75 * fraction(rvol - 1, .5) + 1.25 * fraction(rs, .10)


def summarize(components):
    if set(components) != set(WEIGHTS):
        raise ValueError("incompatible scoring components")
    c = {}
    for k, maximum in WEIGHTS.items():
        v = components[k]
        if v is not None and (not finite(v) or not -1e-12 <= v <= maximum + 1e-12):
            raise ValueError("invalid component: " + k)
        c[k] = None if v is None else round(min(maximum, max(0.0, v)), 3)
    axes = tuple(k for k in WEIGHTS if c[k] is not None)
    weight = sum(WEIGHTS[k] for k in axes)
    points = round(sum(c[k] for k in axes), 3)
    return dict(components=c, evidence=axes, observed_weight=weight,
                observed_points=points, full_score=points if weight == 100 else None,
                weights=dict(WEIGHTS))


def score(row, metrics, sector):
    """WORK-compatible score signature; sector must be reviewed True/False/None."""
    if sector is not None and type(sector) is not bool:
        raise ValueError("sector requires verified boolean or None")
    growth, profit = finance_components(row.get("growth") or {})
    return summarize(dict(structure=structure_points(row), growth=growth,
                          profitability=profit, sector=None if sector is None else (15 if sector else 0),
                          turnover_relative_strength=activity_points(metrics)))


def with_finance(prior, auxiliary):
    """Preserve existing WORK finance evidence gates; discard old numeric score.

    WORK calls this separately for research and point-in-time ranking. The old
    auxiliary weight=25 denotes an existing verified finance observation,
    NOT a numerical input to the approved growth/profitability calculation.
    """
    weight = auxiliary.get("weight", 0)
    if type(weight) is not int or weight not in (0, 25):
        raise ValueError("unsupported legacy finance evidence weight")
    c = dict(prior["components"])
    if weight == 0:
        c["growth"] = c["profitability"] = None
    out = summarize(c)
    finance_axes = tuple(k for k in ("growth", "profitability") if c[k] is not None)
    out["finance"] = dict(evidence=tuple(auxiliary.get("evidence", ())) if finance_axes else (),
                          weight=sum(WEIGHTS[k] for k in finance_axes),
                          points=round(sum(c[k] for k in finance_axes), 3) if finance_axes else None)
    return out


def technical_points(result):
    """Replacement for WORK's old sum(structure, turnover, relative_strength).

    Only comparable evidence signatures should be ranked by numerical points.
    This helper does not decide eligibility or order candidates.
    """
    c = result["components"]
    return sum(c[k] for k in ("structure", "turnover_relative_strength") if c[k] is not None)


def rank_comparable_slots(eligible):
    """Sort only existing TOP candidates within tier and identical evidence.

    Keep initial relative slots for incomparable evidence; preserve input order
    on ties. The existing classifier enforces eligibility and final TOP5 cap.
    No missing-data normalization and no promotion from WATCH/REVIEW.
    """
    top = list(eligible)
    if any(r["bucket"] not in ("TOP A", "TOP B") for r in top):
        raise ValueError("existing TOP eligibility required")
    top.sort(key=lambda r: r["bucket"] != "TOP A")
    groups = defaultdict(list)
    for i, r in enumerate(top):
        x = r["ranking_score"]
        if x.get("weights") != WEIGHTS:
            raise ValueError("incompatible ranking weights")
        groups[(r["bucket"], tuple(x["evidence"]), tuple(x["finance"]["evidence"]))].append(i)
    for positions in groups.values():
        rows = sorted((top[i] for i in positions),
                      key=lambda r: -r["ranking_score"]["observed_points"])
        for i, r in zip(positions, rows):
            top[i] = r
    return top
