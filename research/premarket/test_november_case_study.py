import unittest
from november_case_study import evidence,match,prior_holdout_days
from scanner import Bar

class CaseStudy(unittest.TestCase):
    def sample(self, low=10000):
        rows=[(10300,10800,10100,10400)]*25
        rows[9]=(10500,12000,10200,10400)
        rows[-4]=(10300,10650,low,10480)
        rows[-3]=(10400,10610,10300,10500)
        rows[-2]=(10450,10600,10400,10520)
        rows[-1]=(10520,10720,10450,10620)
        p=[];prev=10400
        for o,h,l,c in rows:
            p.append(Bar(o,h,l,c,1000000,100*(c/prev-1)))
            prev=c
        q=[3_000_000_000]*25;q[-4]=q[-3]=4_000_000_000
        return p,q,[10**12]*25

    def test_current_turnover_is_not_a_prior_signal(self):
        p,q,m=self.sample(low=10100)
        a=evidence(p,q,m)
        self.assertTrue(a['joint_price_and_rotation'])
        q[-1]*=10
        self.assertEqual(a,evidence(p,q,m))

    def test_independent_floor_not_adjusted_to_force_fit(self):
        e=evidence(*self.sample())
        self.assertTrue(e['staircase'])
        self.assertFalse(e['fixed_price_shape'])

    def test_matched_controls_bounded_by_both_price_size_and_turnover(self):
        a={'liquidity':4_000_000_000,'cap':100_000_000_000}
        self.assertIsNone(match(a,[dict(a,code='X',cap=200_000_000_000)]))
        self.assertEqual(match(a,[dict(a,code='Z',cap=110_000_000_000),dict(a,code='X')])['code'],'X')

    def test_prior_holdout_needs_25_history_closes_and_ends_before_november(self):
        days=[f'202610{i:02d}' for i in range(1,32)]+[f'202611{i:02d}' for i in range(1,8)]
        self.assertEqual(prior_holdout_days(days),['20261025','20261026'])
        self.assertEqual(prior_holdout_days(days[9:]),[])
