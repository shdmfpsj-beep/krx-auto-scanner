import unittest

from scanner import Bar, Plan
from entry_risk_study import attribution, exit_components, tighter_plan


class TestEntryRiskStudy(unittest.TestCase):
    def test_lower_entry_preserves_stop_resistance_and_lower_band(self):
        p = Plan('a','000001','A','KOSPI',970,1000,951,1100)
        q = tighter_plan(p)
        self.assertEqual((q.low,q.high,q.stop,q.resistance),(970,980,951,1100))
        self.assertLessEqual(100*(q.high-q.stop),3*q.high)

    def test_infeasible_is_pass_not_a_relocated_stop(self):
        self.assertIsNone(tighter_plan(Plan('a','000001','A','KOSPI',981,1000,951,1100)))

    def test_gap_loss_reconciles_without_double_counting(self):
        p = Plan('a','000001','A','KOSPI',980,1000,960,1100)
        days=['a','b','c','d']
        x = exit_components({'state':'MODELED_EXIT','entry_price_assumed':1000,'exit_price_assumed':920,
                'exit_day':'d','entry_day':'b','net_pct':-8.4,'exit_reason':'CLOSE_STOP'},p,days,
                 {d:i for i,d in enumerate(days)},{('c','000001'):Bar(970,980,935,950,10,0)})
        self.assertAlmostEqual(x['entry_to_trigger_close_pp'],-5)
        self.assertAlmostEqual(x['exit_open_gap_pp'],-3)
        self.assertAlmostEqual(x['assumed_cost_pp'],-.4)
        self.assertEqual(attribution([x,None])['CLOSE_STOP']['within_5_sessions'],1)

    def test_unknown_exit_has_no_invented_attribution(self):
        self.assertIsNone(exit_components({'state':'AMBIGUOUS_ENTRY_AND_STOP'},None,[],{},{}))
        self.assertIsNone(attribution([])['all']['net_pct'])


if __name__=='__main__':
    unittest.main()
