"""Research-only comparison of like-for-like, publicly dated financial metrics."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Observation:
    issuer: str
    metric: str
    basis: str
    quarter: int
    fiscal_year: int
    span: str
    currency_unit: str
    value: str
    released_on: date
    source_type: str


def yoy(current, prior, cutoff):
    """Never combine cumulative/quarter, consolidated/separate, or units."""
    comparable = ('issuer','metric','basis','quarter','span','currency_unit','source_type')
    if (current.fiscal_year != prior.fiscal_year + 1 or
            any(getattr(current,k) != getattr(prior,k) for k in comparable) or
            current.quarter not in (1,2,3,4) or
            current.span not in ('STANDALONE_QUARTER','YEAR_TO_DATE') or
            current.basis not in ('CONSOLIDATED','SEPARATE')):
        raise ValueError('NONCOMPARABLE_FINANCIAL_PERIODS')
    # Dates without timestamps do not prove availability before a same-day close.
    if max(current.released_on, prior.released_on) >= cutoff:
        raise ValueError('NOT_PROVEN_BEFORE_PRICE_CUTOFF')
    try:
        c, p = Decimal(current.value), Decimal(prior.value)
    except (TypeError, InvalidOperation) as exc:
        raise ValueError('INVALID_AMOUNT') from exc
    if not c.is_finite() or not p.is_finite():
        raise ValueError('INVALID_AMOUNT')
    signed_pct = (c/p-1)*100 if p>0 else None
    return {'asof':cutoff.isoformat(),'period':current.span,'comparison_basis':current.basis,
            'currency_unit':current.currency_unit,'source_type':current.source_type,
            'yoy_percent':str(signed_pct.quantize(Decimal('0.01'))) if signed_pct is not None else None,
            'signed_change':str(c-p),'use':'CONTEXT_ONLY',
            'verified_ml_feature':False,'issuer_approval':False}
