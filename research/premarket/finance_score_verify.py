"""Read-only five-point financial score reference for the DOTS research branch.

Rows must come from a receipt-linked official evidence adapter. This calculator
does not authenticate receipts, infer reporting scope, evaluate financial risk,
approve a candidate, or call a data provider. Amounts can be int or plain decimal
strings, with explicit KRW unit and standard metric definition. Exact fiscal
start (first day of month) and represented period dates are required.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction
import argparse
import json
import re
import sys

KEYS = ('ytd_sales', 'ytd_operating_profit', 'quarter_sales',
        'quarter_operating_profit', 'quarter_margin')
UNITS = {'KRW': 1, 'THOUSAND_KRW': 1000, 'MILLION_KRW': 1000000}


def _time(s):
    t = datetime.fromisoformat(s)
    if t.utcoffset() is None:
        raise ValueError('TIMEZONE_REQUIRED')
    return t


def _shift(d, n):
    month = d.year * 12 + d.month - 1 + n
    return date(month // 12, month % 12 + 1, 1)


def _period(start, quarter, term):
    return (
        start if term == 'YTD' else _shift(start, (quarter - 1) * 3),
        _shift(start, quarter * 3) - timedelta(days=1),
    )


def _money(row):
    value = row.get('amount')
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    if not re.fullmatch(r'[+-]?[0-9]+(?:\.[0-9]+)?', str(value)):
        return None
    factor = UNITS.get(row.get('unit')) if row.get('currency') == 'KRW' else None
    return Fraction(str(value)) * factor if factor else None


def _value(pair):
    return pair['amount'] if pair else None


def _same(a, b):
    return (a is not None and b is not None
            and a['definition'] == b['definition']
            and a['currency'] == b['currency'])


def _pct(a, b):
    return str((a - b) * 100 / b) if b > 0 else None


def audit(rows, *, issuer, fiscal_start, quarter, basis, cutoff):
    """Calculate earnings score for one explicit period/basis; never infer the reporting scope."""
    if basis not in ('CFS', 'OFS') or type(quarter) is not int or quarter not in range(1, 5):
        raise ValueError('EXPLICIT_BASIS_AND_QUARTER_REQUIRED')
    if not isinstance(issuer, str) or not re.fullmatch(r'[0-9A-Z]{6}', issuer):
        raise ValueError('EXACT_ISSUER_REQUIRED')
    now = _time(cutoff)
    start = date.fromisoformat(fiscal_start)
    if start.day != 1:
        raise ValueError('IRREGULAR_FISCAL_START_UNSUPPORTED')
    prior = _shift(start, -12)
    buckets = defaultdict(list)
    ignored = defaultdict(int)
    for row in rows:
        if row.get('issuer') != issuer or row.get('basis') != basis:
            ignored['ISSUER_OR_BASIS_MISMATCH'] += 1
            continue
        if row.get('standard_comparable') is not True or row.get('pit_verified') is not True:
            ignored['ACCOUNT_OR_PIT_UNVERIFIED'] += 1
            continue
        term = row.get('term')
        q = row.get('quarter')
        metric = row.get('metric')
        if (term not in ('YTD', 'QUARTER') or type(q) is not int or q not in range(1,5)
                or metric not in ('sales', 'operating_profit')
                or not isinstance(row.get('definition'), str) or not row['definition']
                or not isinstance(row.get('receipt'), str) or not row['receipt']):
            ignored['AMBIGUOUS_ACCOUNT_OR_RECEIPT'] += 1
            continue
        try:
            yr = date.fromisoformat(row['fiscal_start'])
            span = date.fromisoformat(row['period_start']), date.fromisoformat(row['period_end'])
            published = _time(row['published_at'])
        except (TypeError, ValueError, KeyError):
            ignored['MISSING_DATES_OR_POINT_IN_TIME'] += 1
            continue
        if yr not in (start, prior) or q > quarter or span != _period(yr, q, term):
            ignored['MISMATCHED_FISCAL_PERIOD'] += 1
            continue
        # Publication timestamp is the adapter-proven first public availability
        # of these exact values/version, not capture or parse time.
        if published > now or published.date() < span[1]:
            ignored['NOT_PUBLISHED_AT_CUTOFF_OR_BAD_TIMESTAMP'] += 1
            continue
        buckets[yr, q, term, metric].append((published, _money(row), row))

    def select(yr, q, term, metric):
        matches = buckets.get((yr, q, term, metric), ())
        if not matches:
            return None, 'NO_VERIFIED_ACCOUNT'
        latest = max(p for p, _, _ in matches)
        selected = [(a, r) for p, a, r in matches if p == latest]
        meanings = {(a, r['definition'], r.get('currency')) for a, r in selected}
        if len(meanings) != 1:
            return None, 'CONFLICTING_LATEST_VERSIONS'
        amount, definition, currency = next(iter(meanings))
        if amount is None:
            return None, 'UNKNOWN_AMOUNT_OR_UNIT'
        return dict(amount=amount, definition=definition, currency=currency,
                    receipts=sorted({r['receipt'] for _, r in selected}),
                    published_at=latest.isoformat(), method='DIRECT_'+term), None

    def get(yr, q, term, metric):
        requested, reason = select(yr, q, term, metric)
        if q == 1:
            other, err = select(yr, q, 'YTD' if term == 'QUARTER' else 'QUARTER', metric)
            if requested and other:
                if not _same(requested, other) or _value(requested) != _value(other):
                    return None, 'Q1_CUMULATIVE_AND_SINGLE_CONFLICT'
                return requested, None
            if reason not in (None, 'NO_VERIFIED_ACCOUNT') or err not in (None, 'NO_VERIFIED_ACCOUNT'):
                return None, reason if reason not in (None, 'NO_VERIFIED_ACCOUNT') else err
            return (requested or other, None) if requested or other else (None, reason)
        if term == 'YTD' or reason not in (None, 'NO_VERIFIED_ACCOUNT'):
            return requested, reason
        total, terr = select(yr, q, 'YTD', metric)
        prev, perr = select(yr, q-1, 'YTD', metric)
        bounds_may_derive = terr is None and perr is None and _same(total, prev)
        if bounds_may_derive:
            derived = dict(amount=_value(total)-_value(prev), definition=total['definition'],
                           currency=total['currency'], receipts=sorted(set(total['receipts']+prev['receipts'])),
                           published_at=max(_time(total['published_at']),_time(prev['published_at'])).isoformat(),
                           method='ANNUAL_MINUS_Q3' if q == 4 else 'YTD_MINUS_PRIOR_YTD')
            if requested and (not _same(requested, derived) or _value(requested) != _value(derived)):
                return None, 'DIRECT_AND_DERIVED_QUARTER_CONFLICT'
            return requested or derived, None
        if requested:
            return requested, None
        return None, 'NO_COMPARABLE_CUMULATIVE_BOUNDS'

    def describe(cur, prev, point, reason, pct=None):
        def evidence(record):
            return (dict(record, amount=str(record['amount'])) if record else None)
        return dict(point=point, reason=reason, current=evidence(cur), prior=evidence(prev),
                    percent_exact=pct)

    def growth(term, metric):
        cur, cerr = get(start, quarter, term, metric)
        old, oerr = get(prior, quarter, term, metric)
        if not cur or not old:
            return describe(cur, old, None, 'CURRENT_'+cerr if not cur else 'PRIOR_'+oerr)
        if not _same(cur, old):
            return describe(cur, old, None, 'NON_COMPARABLE_METRIC_DEFINITION')
        a, b = _value(cur), _value(old)
        if metric == 'sales':
            p = a > b
            reason = 'INCREASED' if p else 'NOT_INCREASED'
        else:
            p = a > 0 and a > b
            reason = ('TURNAROUND' if a > 0 and b < 0 else
                      'POSITIVE_FROM_ZERO' if a > 0 and b == 0 else
                      'POSITIVE_AND_INCREASED' if p else
                      'LOSS_NARROWED_NOT_TURNAROUND' if b < a <= 0 and a < 0 else
                      'BREAK_EVEN_NOT_PROFITABLE' if a == 0 else
                      'NOT_POSITIVE_AND_INCREASED')
        return describe(cur, old, int(p), reason, _pct(a,b))

    def margin():
        sales, serr = get(start, quarter, 'QUARTER', 'sales')
        operating, oerr = get(start, quarter, 'QUARTER', 'operating_profit')
        if not sales or not operating:
            return describe(operating, sales, None,
                            'SALES_'+serr if not sales else 'OPERATING_PROFIT_'+oerr)
        a,b = _value(operating),_value(sales)
        if b <= 0:
            return describe(operating, sales, 0, 'NONPOSITIVE_SALES')
        return describe(operating, sales, int(a > 0),
                        'POSITIVE_MARGIN' if a > 0 else 'NONPOSITIVE_MARGIN', str(a*100/b))

    result = {}
    for term, prefix in (('YTD','ytd'),('QUARTER','quarter')):
        for metric in ('sales','operating_profit'):
            result[prefix+'_'+metric] = (
                describe(None,None,None,'Q1_DUPLICATE_NOT_SCORABLE')
                if quarter == 1 and term == 'QUARTER' else growth(term,metric))
    result['quarter_margin'] = margin()
    verified = [k for k in KEYS if result[k]['point'] is not None]
    return dict(issuer=issuer, cutoff=now.isoformat(), fiscal_start=str(start), quarter=quarter,
                basis=basis, maximum_points=5, period_applicable_points=3 if quarter==1 else 5,
                verified_points=len(verified),
                earned_points=sum(result[k]['point'] for k in verified) if verified else None,
                evidence_mask=verified, items=result, ignored_counts=dict(ignored),
                # Only rank equal masks within the same quarter, date and accounting basis.
                comparison_key=[now.isoformat(), str(start),quarter,basis,verified],
                evaluation_only=True, risk_clearance=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', nargs='?', default='-', help='JSON request, or stdin')
    args = parser.parse_args()
    if args.input == '-':
        request = json.load(sys.stdin)
    else:
        with open(args.input, encoding='utf-8') as handle:
            request = json.load(handle)
    print(json.dumps(audit(**request), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
