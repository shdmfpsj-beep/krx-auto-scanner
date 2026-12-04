import unittest
from source_reconciliation import exact_nonnegative_integer, reconcile


class SourceReconciliationTest(unittest.TestCase):
    def test_numeric_source_precision(self):
        self.assertEqual(exact_nonnegative_integer(1098.0),1098)
        for val in (True,-1,12.345,float('inf'),float(2**53)):
            with self.assertRaisesRegex(ValueError,'INVALID_PRELIMINARY_NUMERIC_TYPE'):
                exact_nonnegative_integer(val)

    def test_no_previous_dated_substitution(self):
        with self.assertRaisesRegex(ValueError,'EXACT_SESSION_REQUIRED'):
            reconcile(dict(asof='20261204'),dict(asof='20261203'),'20261204')

    def test_match_counts_distinguish_price_volume_and_identity(self):
        x=('KOSPI',100,120,90,110,1000)
        other=('KOSDAQ',100,120,90,110,1000)
        a=dict(asof='20261204',rows={'000001':x,'000002':x,'000003':x,'000005':x})
        b=dict(asof='20261204',rows={'000001':x,'000002':x[:-1]+(1001,),
                                    '000004':x,'000005':other})
        o=reconcile(a,b,'20261204')
        self.assertEqual(o['market_counts']['KOSPI'],dict(
            matched_market_and_code=2,all_five_values_match=1,any_value_difference=1,
            turnover_krw_difference=1,preliminary_only=1,official_only=1,
            preliminary_market_conflict=1))
        self.assertEqual(o['market_counts']['KOSDAQ'],{'official_market_conflict':1})
        self.assertFalse(o['trade_approved'])
        self.assertFalse(o['live_selection_changed'])
        self.assertFalse(o['delivery_enabled'])
