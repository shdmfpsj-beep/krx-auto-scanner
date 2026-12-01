import unittest
from copy import deepcopy
from c3_nextgen_watch_plan import conditional_watch_plan

class WatchPlanTest(unittest.TestCase):
    def setUp(self):
        self.a = dict(asof='20261130', structure_watch_candidate=True, overheated=False,
            metrics=dict(ma20=10000, atr14=200, close=10200),
            representative_plan=dict(support=dict(low=9900, high=10000, active=True),
                original_plan=dict(initial_invalidation=9700),
                targets=dict(r1=11000, r2=12000), reasons=[]))
    def plan(self):
        return conditional_watch_plan(self.a, '2026-12-01T15:30:00+09:00')
    def test_conditional(self):
        before=deepcopy(self.a)
        p=self.plan()
        self.assertEqual(p['status'],'CONDITIONAL_INTEREST')
        self.assertFalse(p['trade_approved'])
        self.assertLessEqual(p['risk_pct'],5)
        self.assertEqual(self.a,before)
    def test_invalidated(self):
        self.a['representative_plan']['reasons']=['PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER']
        self.assertIsNone(self.plan()['entry_low'])
    def test_excess_risk(self):
        self.a['representative_plan']['original_plan']['initial_invalidation']=8000
        self.assertIsNone(self.plan()['entry_low'])
    def test_missing_target(self):
        self.a['representative_plan']['targets']={}
        self.assertIsNone(self.plan()['entry_low'])
    def test_chase(self):
        self.a['metrics']['close']=12000
        self.assertIsNone(self.plan()['entry_low'])
    def test_overheat(self):
        self.a['overheated']=True
        self.assertIsNone(self.plan()['entry_low'])

if __name__=='__main__':
    unittest.main()
