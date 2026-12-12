from datetime import date, timedelta
import unittest

from scanner import Bar
from ultimate_weekly_context import completed_weeks, entry_quality, weekly_context

CODE='439260'


def fixture(weeks=12, end=None):
    start=date(2026,8,3)
    data={}
    days=[]
    for i in range(weeks):
        for j in range(5):
            d=(start+timedelta(days=7*i+j)).strftime('%Y%m%d')
            if end and d>end:
                break
            days.append(d)
            v=1000+20*i+j
            data[d,CODE]=Bar(v,v+10,v-10,v,100000,.1)
    return days,data


class WeeklyContextTest(unittest.TestCase):
    def test_excludes_current_open_week_and_all_future(self):
        days,b=fixture(14)
        asof=days[-7] # Thursday in week 13
        old=weekly_context(days,b,CODE,asof)
        for d in days:
            if d>=days[-10]:
                b[d,CODE]=Bar(99999,99999,99999,99999,1000,99)
        new=weekly_context(days,b,CODE,asof)
        self.assertEqual(old,new)
        self.assertTrue(new['asof_week_excluded'])
        self.assertEqual(new['source_completed_weeks'],12)

    def test_friday_is_closed_and_20_week_52_week_stay_unknown(self):
        days,b=fixture()
        r=weekly_context(days,b,CODE,days[-1])
        self.assertEqual(r['short_weekly_trend'],'RISING')
        self.assertEqual(r['long_weekly_trend'],'UNKNOWN')
        self.assertEqual(r['usable_contiguous_weeks'],12)
        self.assertIsNone(r['ma20_week'])
        self.assertIsNone(r['52_week_high'])
        self.assertTrue(r['weekly_score_added']==0)
        self.assertFalse(r['weekly_filter_applied'])

    def test_missing_or_rights_discontinuity_cannot_pass_as_long_history(self):
        ds,b=fixture(25)
        r=weekly_context(ds,b,CODE,ds[-1])
        self.assertEqual(r['long_weekly_trend'],'RISING')
        del b[ds[-11],CODE]
        r=weekly_context(ds,b,CODE,ds[-1])
        self.assertEqual(r['usable_contiguous_weeks'],2)
        self.assertEqual(r['short_weekly_trend'],'UNKNOWN')
        for d in ds[-5:]:
            a=b[d,CODE]
            b[d,CODE]=Bar(a.o,a.h,a.l,a.c,a.shares+1,a.change)
        r=weekly_context(ds,b,CODE,ds[-1])
        self.assertEqual(r['usable_contiguous_weeks'],1)

    def test_first_truncated_week_not_counted(self):
        ds,b=fixture(8)
        self.assertEqual(len(completed_weeks(ds[3:],ds[-1])),7)

    def test_holiday_shortened_week_waits_for_next_week_without_calendar_proof(self):
        ds,b=fixture(8)
        ds = ds[:-6]+ds[-5:-1]
        last_thursday=ds[-1]
        self.assertEqual(len(completed_weeks(ds,last_thursday)),7)
        later=(date.fromisoformat(last_thursday)+timedelta(days=4)).strftime('%Y%m%d')
        self.assertEqual(len(completed_weeks([*ds,later],later)),8)

    def test_reward_risk_is_distinct_from_selection(self):
        weekly={'short_weekly_trend':'RISING','confirmed_weekly_resistances':[{'price':41000}]}
        row={'band':[37300,38100],'stop':36200,'r1':40650,'r2':41850,'close':38700}
        r=entry_quality(row,weekly)
        self.assertEqual(r['r1_reward_risk'],1.3421)
        self.assertEqual(r['r2_reward_risk'],1.9737)
        self.assertEqual(r['upper_band_planned_stop_pct'],4.9869)
        self.assertEqual(r['state'],'CURRENTLY_ABOVE_BAND_RETRACE_OR_PASS')
        self.assertFalse(r['rr_below_two_is_automatic_veto'])
        self.assertEqual(r['trend_type'],'A_WEEKLY_TREND_ALIGNED')
        self.assertEqual(entry_quality(row|{'stop':36000},weekly)['state'],'PLAN_EXCEEDS_5PCT_CAP')

    def test_b_requires_dated_turnover_breakout_retest_reclaim_and_same_plan(self):
        row={'code':CODE,'band':[37300,38100],'stop':36200,'r1':40650,'r2':41850,'close':38700}
        weekly={'asof':'20261210','short_weekly_trend':'MIXED','confirmed_higher_low':True}
        a=entry_quality(row,weekly)
        self.assertEqual(a['trend_type'],'B_WEEKLY_REPAIR_CANDIDATE_PENDING_DATED_CONFIRMATION')
        self.assertEqual((a['r1_upside_pct'],a['r2_upside_pct']),(6.6929,9.8425))
        source={'code':CODE,'route':'DATED_TURNOVER_LEAD_FIRST_BREAKOUT_RETEST','trade_approved':False,
                'asof':'20261210','turnover_lead_on':'20261204','breakout_on':'20261207',
                'first_retest_on':'20261208','reclaim_on':'20261210','entry_low':37300,'entry_high':38100,
                'structural_stop':36200,'resistance_reference':40650}
        self.assertEqual(entry_quality(row,weekly,trend_confirmation=source)['trend_type'],
                         'B_WEEKLY_REPAIR_VERIFIED')
        for change in ({'first_retest_on':'20261211'},{'reclaim_on':'20261211'},{'entry_high':38150}):
            self.assertEqual(entry_quality(row,weekly,trend_confirmation=source|change)['trend_type'],a['trend_type'])

    def test_current_week_cannot_confirm_pivot(self):
        ds,b=fixture(10)
        # A local low in week 8 needs two *completed* right-hand weeks.
        for d in ds[-15:-10]:
            a=b[d,CODE]
            b[d,CODE]=Bar(a.o,a.h,100,a.c,a.shares,a.change)
        partial=weekly_context(ds,b,CODE,ds[-2])
        full=weekly_context(ds,b,CODE,ds[-1])
        self.assertFalse(partial['confirmed_weekly_supports'])
        self.assertEqual(full['confirmed_weekly_supports'][-1]['known_on'],ds[-1])

    def test_valuation_trading_volume_proxy_requires_full_positive_source(self):
        ds,b=fixture(6)
        turn={(d,CODE):1_000_000 for d in ds}
        for d in ds[-5:]:
            turn[d,CODE]=2_000_000
        r=weekly_context(ds,b,CODE,ds[-1],turnover=turn)
        self.assertEqual(r['traded_value_per_session_vs_previous_4w_median'],2.0)
        del turn[ds[-1],CODE]
        self.assertIsNone(weekly_context(ds,b,CODE,ds[-1],turnover=turn)['traded_value_per_session_vs_previous_4w_median'])


if __name__=='__main__':
    unittest.main()
