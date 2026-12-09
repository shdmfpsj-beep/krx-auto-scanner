"""Shadow-only comparison of two separately verified, reported quarterly periods."""
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
import re

METRICS = ('sales','operating_income','basic_eps')


@dataclass(frozen=True)
class Quarter:
    """Inputs from a receipt-verified research adapter, not raw DART responses."""
    corp: str
    year: int
    quarter: int
    division: str
    receipt: str
    receipt_sha256: str
    pairs: tuple  # ordered METRICS: tuples of prior-year and current-year three-month values
    span: str = 'THREE_MONTH_COMPARATIVE_AS_REPORTED'


def checked(q,asof):
    if not isinstance(q,Quarter) or type(q.year) is not int or q.year<1900 or type(q.quarter) is not int:
        return False
    if not (q.quarter in (1,2,3,4) and q.division in ('CFS','OFS')
            and q.span=='THREE_MONTH_COMPARATIVE_AS_REPORTED' and all(isinstance(v,str) for v in (q.corp,q.receipt,q.receipt_sha256))
            and re.fullmatch(r'[0-9]{8}',q.corp)
            and re.fullmatch(r'[0-9]{14}',q.receipt) and re.fullmatch(r'[0-9a-f]{64}',q.receipt_sha256)
            and isinstance(q.pairs,tuple) and len(q.pairs)==3
            and all(isinstance(p,tuple) and len(p)==2 and all(type(v) is int for v in p) for p in q.pairs)):
        return False
    try:
        months=(3,6,9,12)
        days=(31,30,30,31)
        return date(q.year,months[q.quarter-1],days[q.quarter-1]) < date.fromisoformat(q.receipt[:8]) < asof
    except ValueError:
        return False


def change(p):
    old,new=p
    if old>0 and new>0:
        return Fraction(new-old,old), 'COMPARABLE_POSITIVE_BASE'
    if old>0 and new<0:
        return None,'LOSS_TURN_REPORTED'
    if old<=0 and new>0:
        return None,'PROFIT_TURN_REPORTED'
    return None,'NONPOSITIVE_OR_ZERO_BASE'


def compare_quarters(earlier,later,asof):
    base={'rank_applied':False,'trade_approved':False,'adjusted_for_one_offs':False,
          'scope':'REPORTED_ONLY','evidence_authenticated_by_this_module':False}
    if not all(checked(x,asof) for x in (earlier,later)):
        return base|{'state':'MISSING_OR_UNVERIFIED_PERIOD','metrics':{}}
    if ((earlier.corp,earlier.division)!=(later.corp,later.division)
            or earlier.receipt==later.receipt
            or earlier.year*4+earlier.quarter+1!=later.year*4+later.quarter):
        return base|{'state':'INCOMPARABLE_PERIODS','metrics':{}}
    details={}
    rising=[]
    for label,a,b in zip(METRICS,earlier.pairs,later.pairs):
        old,os=change(a); new,ns=change(b)
        delta=new-old if old is not None and new is not None else None
        if delta is not None:
            rising.append(delta>0 and new>0)
        details[label]={'previous_yoy_pct':float(old*100) if old is not None else None,
                        'latest_yoy_pct':float(new*100) if new is not None else None,
                        'delta_pct_points':float(delta*100) if delta is not None else None,
                        'previous_state':os,'latest_state':ns}
    if details['basic_eps']['latest_state']=='LOSS_TURN_REPORTED':
        state='EPS_LOSS_TURN_REPORT_SEPARATELY'
    elif len(rising)!=3:
        state='PARTIAL_GROWTH_EVIDENCE'
    elif all(rising):
        state='ALL_THREE_REPORTED_YOY_RATES_IMPROVED'
    else:
        state='MIXED_OR_FLAT_REPORTED_YOY'
    return base|{'state':state,'metrics':details,'receipts':[earlier.receipt,later.receipt]}
