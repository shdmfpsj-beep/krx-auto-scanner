from datetime import date,timedelta
import unittest
from ultimate_first_pullback import inspect
from scanner import Bar

class RetestTests(unittest.TestCase):
    def fixture(self):
        days=[(date(2026,10,1)+timedelta(days=i)).strftime('%Y%m%d') for i in range(19)]
        a=[(98,112,93,102)]*9+[(98,101,97,99),(99,101,97,100),(99,102,98,101),
             (100,102,99,101),(100,102,99,101),(101,103,100,102),
             (103,105,102,104),(105,107,105,106),(104,105,102,103),(103,106,103,104)]
        return days,a
    def run_case(self,change=lambda a:a, share_falls=False, jump=False, cut=None):
        days,a=self.fixture(); change(a)
        t={d:100 for d in days}; t[days[13]]=110;t[days[14]]=150
        mk={d:1000 for d in days}
        if share_falls:mk[days[14]]=2000
        b={(d,'000001'):Bar(*x,100 if not jump or i<18 else 200,
                 100*(x[3]/a[i-1][3]-1) if i else 0.0) for i,(d,x) in enumerate(zip(days,a))}
        return inspect(days[:cut],b,'000001',t,mk,{'relative_to_median_5d_pp':2},4)
    def test_independent_price_band_and_distinct_dates(self):
        state,plan=self.run_case()
        self.assertEqual(state,'TECHNICAL_ONLY_PENDING_INDEPENDENT_GATES')
        self.assertEqual((plan['entry_low'],plan['entry_high'],plan['structural_stop']),(103,105,102))
        self.assertEqual(plan['entry_state'],'A_GEOMETRY_NO_FILL')
        self.assertLess(plan['turnover_lead_on'],plan['breakout_on'])
        self.assertLess(plan['first_retest_on'],plan['reclaim_on'])
        self.assertFalse(plan['trade_approved'])
    def test_conditional_retrace_never_raises_fixed_band(self):
        _,p=self.run_case(lambda a:a.__setitem__(18,(103,107,103,106)))
        self.assertEqual(p['entry_state'],'B_GEOMETRY_RETRACE_OR_PASS')
        self.assertEqual(p['entry_high'],105)
    def test_no_turnover_lead_on_weak_share(self):
        self.assertIsNone(self.run_case(share_falls=True)[1])
    def test_missing_confirmation_or_corporate_action(self):
        self.assertIsNone(self.run_case(cut=-1)[1])
        self.assertEqual(self.run_case(jump=True)[0],'CORPORATE_ACTION_OR_PRICE_SERIES_DISCONTINUITY')
    def test_support_breach_cannot_use_second_retest(self):
        state,p=self.run_case(lambda a:a.__setitem__(18,(103,106,102,104)))
        self.assertEqual(state,'FIRST_RETEST_LOST_AFTER_CONTACT')
        self.assertIsNone(p)
    def test_chase_and_overrisk_fixed_band(self):
        state,p=self.run_case(lambda a:a.__setitem__(18,(103,111,103,110)))
        self.assertEqual(state,'RECLAIM_TOO_FAR_ABOVE_FIXED_BAND')
        self.assertIsNone(p)
        state,p=self.run_case(lambda a:a.__setitem__(17,(104,109,102,103)))
        self.assertEqual(state,'FIXED_RETEST_BAND_OVER_5_PERCENT_OR_INVALID')
        self.assertIsNone(p)
