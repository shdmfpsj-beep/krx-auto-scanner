from unittest import TestCase

from liquidity_boundary_study import comparison_bucket


class LiquidityBoundaryTests(TestCase):
    def test_comparison_counts_only_two_matched_signal_and_price_buckets(self):
        a={'data':'OBSERVED','flag':'OBSERVED_ATTENTION_PICKUP'}
        p={'positive_and_top_quartile':True}
        for value,group in ((999_999_999,None),(1_000_000_000,'OBSERVATIONAL_LOWER_BAND'),
                            (1_999_999_999,'OBSERVATIONAL_LOWER_BAND'),(2_000_000_000,'CURRENT_RESEARCH_BAND')):
            self.assertEqual(comparison_bucket(a|{'prior20_median_daily_turnover_krw':value},p),group)
        self.assertIsNone(comparison_bucket(a|{'flag':'PRICE_ALREADY_EXPANDED'},p))
        self.assertIsNone(comparison_bucket(a,None))
