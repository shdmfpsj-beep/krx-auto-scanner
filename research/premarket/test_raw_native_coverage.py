from unittest import TestCase

from combined_discovery import raw_native_coverage


class RawNativeCoverageTests(TestCase):
    def test_raw_only_signal_separate_from_native_and_without_identity_export(self):
        raw={'123456':('KOSPI',100,{'data':'OBSERVED','flag':'OBSERVED_ATTENTION_PICKUP',
                                  'prior20_median_daily_turnover_krw':3_000_000_000}),
             '123457':('KOSPI',500,{'data':'MISSING'}),
             '123458':('KOSDAQ',100,{'data':'MISSING'})}
        native={'123457':'KOSPI','123458':'KOSDAQ','123459':'KOSDAQ'}
        result=raw_native_coverage(raw,native,{'123456':{'positive_and_top_quartile':True}}, {}, {})
        self.assertEqual(result['KOSPI'],{'NATIVE_SNAPSHOT_ROWS':1,'VALID_RAW_CURRENT_ROWS':2,
            'RAW_ONLY_NO_NATIVE_ADMISSION':1,'RAW_ONLY_COMPARABLE_HISTORY':1,
            'RAW_ONLY_SAME_SESSION_SIGNAL_NOT_A_CANDIDATE':1,'NATIVE_RAW_INTERSECTION':1})
        self.assertEqual(result['KOSDAQ']['NATIVE_WITHOUT_VALID_CURRENT_PRICE_ROW'],1)

    def test_same_code_in_different_markets_is_not_joined(self):
        with self.assertRaisesRegex(ValueError,'RAW_NATIVE_MARKET_IDENTITY_MISMATCH'):
            raw_native_coverage({'123456':('KOSPI',100,{})},{'123456':'KOSDAQ'},{},{},{})
