from unittest import TestCase

from quiet_reclaim import measure


class QuietReclaimTests(TestCase):
    def test_observes_turnover_asymmetry_without_a_large_price_jump(self):
        rel=[0]*6+[-1,0,-1,2]
        movement=[0]*6+[-1,0,-1,2]
        share=[1]*6+[.8,1,.9,1.3]
        where=[.5]*9+[.8]
        self.assertEqual(measure(rel,movement,share,where)['quiet_underperformance_sessions'],2)
        for updates in ([1]*9+[1.3],share[:9]+[1.19]):
            self.assertIsNone(measure(rel,movement,updates,where))
        self.assertIsNone(measure(rel,movement[:9]+[3.6],share,where))
        self.assertIsNone(measure(rel,movement,share,[.5]*10))

    def test_rejects_incomparable_window_lengths(self):
        with self.assertRaises(ValueError):
            measure([0]*11,[0]*10,[1]*10,[1]*10)
