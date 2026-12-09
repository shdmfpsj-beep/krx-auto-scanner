from dataclasses import replace
from datetime import date
import unittest
from quarterly_growth_state import Quarter,compare_quarters

class TestGrowthState(unittest.TestCase):
    Q2=Quarter('00000001',2026,2,'CFS','20260814001234','1'*64,((100,110),(100,120),(300,350)))
    Q3=Quarter('00000001',2026,3,'CFS','20261116001235','2'*64,((100,120),(100,150),(300,380)))

    def run_compare(self,a,b,cut=date(2026,12,8)):
        return compare_quarters(a,b,cut)

    def test_all_three_positive_changes_cannot_promote_rank(self):
        d=self.run_compare(self.Q2,self.Q3)
        self.assertEqual(d['state'],'ALL_THREE_REPORTED_YOY_RATES_IMPROVED')
        self.assertEqual(d['metrics']['basic_eps']['delta_pct_points'],10)
        for k in ('rank_applied','trade_approved','adjusted_for_one_offs','evidence_authenticated_by_this_module'):
            self.assertIs(d[k],False)

    def test_operating_improvement_does_not_hide_eps_loss_turn(self):
        d=self.run_compare(self.Q2,replace(self.Q3,pairs=((100,120),(100,150),(300,-380))))
        self.assertEqual(d['state'],'EPS_LOSS_TURN_REPORT_SEPARATELY')
        self.assertIsNone(d['metrics']['basic_eps']['latest_yoy_pct'])

    def test_scope_period_cutoff_and_cumulative_is_not_quarter(self):
        self.assertEqual(self.run_compare(self.Q2,self.Q3,date(2026,11,16))['state'],'MISSING_OR_UNVERIFIED_PERIOD')
        self.assertEqual(self.run_compare(self.Q2,replace(self.Q3,division='OFS'))['state'],'INCOMPARABLE_PERIODS')
        self.assertEqual(self.run_compare(self.Q2,replace(self.Q3,span='YEAR_TO_DATE'))['state'],'MISSING_OR_UNVERIFIED_PERIOD')
        self.assertEqual(self.run_compare(self.Q2,replace(self.Q3,quarter=2))['state'],'INCOMPARABLE_PERIODS')
