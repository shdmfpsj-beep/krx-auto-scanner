"""Synthetic cases only; real archive identity must be proven separately."""
import unittest
from datetime import date
from finance_score_verify import audit, _period


def row(y, q, key, amount, term='YTD', basis='CFS', unit='KRW',
        publication=None, **extra):
    start = date(y,1,1)
    a,b = _period(start,q,term)
    return dict(dict(issuer='123456',fiscal_start=str(start),period_start=str(a),
                period_end=str(b),quarter=q,metric=key,basis=basis,term=term,
                definition='KRX_STANDARD_'+key,receipt=str(b),currency='KRW',
                unit=unit,amount=amount,standard_comparable=True,pit_verified=True,
                published_at=publication or f'{b}T16:00:00+09:00'), **extra)


def run(rows, q=3, cutoff='2026-12-11T15:30:00+09:00'):
    return audit(rows, issuer='123456',fiscal_start='2026-01-01',
                 quarter=q,basis='CFS',cutoff=cutoff)


def base(q=3):
    return [row(y,k,metric,val) for y in (2025,2026)
            for k in (q-1,q) if k >= 1
            for metric,val in (('sales',10*k*(y-2024)),('operating_profit',k*(y-2024)))]


class TestScore(unittest.TestCase):
    def test_krx_alphanumeric_short_code_does_not_parse_as_number(self):
        rows = [dict(x, issuer='0126Z0') for x in base()]
        result = audit(rows, issuer='0126Z0', fiscal_start='2026-01-01', quarter=3,
                       basis='CFS', cutoff='2026-12-11T15:30:00+09:00')
        self.assertEqual(result['earned_points'],5)

    def test_missing_is_not_zero(self):
        result=run([])
        self.assertEqual(result['verified_points'],0)
        self.assertIsNone(result['earned_points'])
        self.assertIsNone(result['risk_clearance'])

    def test_full_growth_after_subtraction(self):
        result=run(base())
        self.assertEqual(result['earned_points'],5)
        self.assertEqual(result['items']['quarter_sales']['current']['amount'],'20')
        self.assertEqual(result['items']['quarter_sales']['current']['method'],'YTD_MINUS_PRIOR_YTD')

    def test_annual_minus_nine_months(self):
        result=run(base(4),4,'2027-04-01T15:30:00+09:00')
        self.assertEqual(result['items']['quarter_sales']['current']['amount'],'20')
        self.assertEqual(result['items']['quarter_sales']['current']['method'],'ANNUAL_MINUS_Q3')

    def test_first_quarter_does_not_double_award(self):
        rows=base(1)+[row(2026,1,'sales',20,'QUARTER')]
        result=run(rows,1)
        self.assertEqual(result['earned_points'],3)
        self.assertEqual(result['period_applicable_points'],3)
        self.assertEqual(result['items']['quarter_sales']['reason'],'Q1_DUPLICATE_NOT_SCORABLE')

    def test_first_quarter_disagreement(self):
        result=run(base(1)+[row(2026,1,'sales',15,'QUARTER')],1)
        self.assertIsNone(result['items']['ytd_sales']['point'])
        self.assertIn('CONFLICT',result['items']['ytd_sales']['reason'])

    def test_recent_correction_after_cutoff_not_used(self):
        rows=base()+[row(2026,3,'sales',1,publication='2026-12-11T15:30:01+09:00')]
        result=run(rows)
        self.assertEqual(result['items']['ytd_sales']['point'],1)
        self.assertEqual(result['ignored_counts']['NOT_PUBLISHED_AT_CUTOFF_OR_BAD_TIMESTAMP'],1)

    def test_published_same_instant_is_visible(self):
        rows=base()+[row(2026,3,'sales',1,publication='2026-12-11T06:30:00+00:00')]
        result=run(rows)
        self.assertEqual(result['items']['ytd_sales']['point'],0)

    def test_units_are_normalized_and_amount_is_exact(self):
        rows=[row(2025,3,'sales',12,unit='THOUSAND_KRW'),
              row(2026,3,'sales','0.011',unit='MILLION_KRW')]
        result=run(rows)
        self.assertEqual(result['items']['ytd_sales']['point'],0)
        self.assertEqual(result['items']['ytd_sales']['current']['amount'],'11000')

    def test_no_basis_or_currency_mixing(self):
        rows=[row(2025,3,'sales',5,basis='OFS'),row(2026,3,'sales',10),
              row(2025,3,'operating_profit',1,currency='USD'),
              row(2026,3,'operating_profit',2)]
        result=run(rows)
        self.assertIsNone(result['items']['ytd_sales']['point'])
        self.assertIsNone(result['items']['ytd_operating_profit']['point'])

    def test_mixed_definition_is_unknown(self):
        rows=[row(2025,3,'sales',20,definition='OLD'),
              row(2026,3,'sales',100)]
        result=run(rows)
        self.assertEqual(result['items']['ytd_sales']['reason'],'NON_COMPARABLE_METRIC_DEFINITION')

    def test_malformed_period_and_noncomparable_finance_accounts(self):
        rows=base()+[row(2026,3,'sales',1000,standard_comparable=False),
                     row(2026,3,'sales',1000,period_start='2026-04-01'),
                     row(2026,3,'sales',1000,pit_verified=False)]
        result=run(rows)
        self.assertEqual(result['items']['ytd_sales']['current']['amount'],'60')
        self.assertEqual(result['ignored_counts']['ACCOUNT_OR_PIT_UNVERIFIED'],2)
        self.assertEqual(result['ignored_counts']['MISMATCHED_FISCAL_PERIOD'],1)

    def test_turnaround_zero_base_loss_narrowing(self):
        for prior,current,point,reason in (
            (-9,2,1,'TURNAROUND'), (0,2,1,'POSITIVE_FROM_ZERO'),
            (-9,-3,0,'LOSS_NARROWED_NOT_TURNAROUND'),
            (-9,0,0,'BREAK_EVEN_NOT_PROFITABLE')):
            with self.subTest(prior=prior,current=current):
                result=run([row(2025,3,'operating_profit',prior),
                            row(2026,3,'operating_profit',current)])
                item=result['items']['ytd_operating_profit']
                self.assertEqual(item['point'],point)
                self.assertEqual(item['reason'],reason)
                self.assertIsNone(item['percent_exact'])

    def test_present_direct_matches_subtraction_and_conflict_is_unknown(self):
        result=run(base()+[row(2026,3,'sales',20,'QUARTER')])
        self.assertEqual(result['items']['quarter_sales']['current']['method'],'DIRECT_QUARTER')
        result=run(base()+[row(2026,3,'sales',21,'QUARTER')])
        self.assertIsNone(result['items']['quarter_sales']['point'])
        self.assertIn('CONFLICT',result['items']['quarter_sales']['reason'])

    def test_latest_conflicting_versions_block_account(self):
        result=run(base()+[row(2026,3,'sales',10,receipt='OTHER_SAME_INSTANT')])
        self.assertIsNone(result['items']['ytd_sales']['point'])
        self.assertIn('CONFLICT',result['items']['ytd_sales']['reason'])

    def test_malformed_latest_no_stale_fallback(self):
        result=run(base()+[row(2026,3,'sales','N/A',publication='2026-10-10T12:00:00+09:00')])
        self.assertIsNone(result['items']['ytd_sales']['point'])
        self.assertIn('UNKNOWN_AMOUNT',result['items']['ytd_sales']['reason'])


if __name__=='__main__':
    unittest.main(verbosity=2)
