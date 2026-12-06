import pandas as pd
from unittest import TestCase

from ml_regime_check import compare_rankings


def days():
    return pd.DataFrame([
        ('d1','KOSPI','000002',1,0), ('d1','KOSPI','000001',0,1),
        ('d2','KOSDAQ','000004',1,0), ('d2','KOSDAQ','000003',1,1)],
        columns=['day','market','code','label_rapid5','rs5'])


class RankingTests(TestCase):
    def test_daily_comparison_uses_same_universe_and_explicit_ties(self):
        out = compare_rankings(days(), [1,1,1,0], k=1)
        assert out['total_picks'] == 2
        assert out['rf_hits'] == out['rs_hits'] == 1
        assert [d['positive'] for d in out['dates']] == [1,2]


    def test_duplicates_and_missing_days_do_not_create_extra_picks(self):
        frame = days()
        with self.assertRaisesRegex(ValueError, 'INVALID_EVAL_UNIVERSE'):
            compare_rankings(pd.concat([frame,frame.iloc[:1]]), [0]*5, k=1)
        with self.assertRaisesRegex(ValueError, 'COVERAGE'):
            compare_rankings(frame, [0]*4, k=3)


    def test_censored_data_is_never_an_observed_negative(self):
        frame = days().astype({'label_rapid5':float})
        frame.loc[0,'label_rapid5'] = float('nan')
        with self.assertRaisesRegex(ValueError, 'INVALID_EVAL_UNIVERSE'):
            compare_rankings(frame, [0]*4, k=1)
