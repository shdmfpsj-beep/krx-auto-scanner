import unittest
from types import SimpleNamespace
import pandas as pd

from case_audit import geometry, identify, matched_controls
from scanner import Bar
from setup_comparison import horizon_statistics, metrics, plans_for, prepare


class TestCaseAudit(unittest.TestCase):
    def test_exact_identity_and_first_crossing(self):
        dates = ['20261130','20261201','20261202']
        x = pd.DataFrame([['A','000001','KOSPI',dates[0],12.0],
                          ['A','000001','KOSPI',dates[1],14.0],
                          ['B','000002','KOSDAQ',dates[1],-3.0]],
                         columns=['name','code','market','day','change'])
        a,b,c = identify(x,dates,['A','B','C'])
        self.assertEqual(a['large_up_day'], dates[0])
        self.assertEqual(b['audit_reference'], dates[1])
        self.assertIsNone(b['large_up_day'])
        self.assertNotIn('code',c)

    def test_case_identity_is_not_guessed_by_similar_name(self):
        dates=['20261130','20261201','20261202']
        x=pd.DataFrame([['A','000001','KOSPI',dates[1],13.0],
                        ['A','000002','KOSPI',dates[2],12.0]],
                       columns=['name','code','market','day','change'])
        a,=identify(x,dates,['A'])
        self.assertEqual(a['identity'],'AMBIGUOUS_OR_MISSING')

    def test_control_ranking_ignores_outcomes(self):
        x=pd.DataFrame([['d','000001','KOSPI','A',2.0,.20],
                        ['d','000002','KOSPI','B',2.1,.19],
                        ['d','000003','KOSPI','C',3.,.40]],
                       columns=['day','code','market','name','liquid','compression'])
        a=SimpleNamespace(market='KOSPI',liquid=2.,compression=.2)
        first=matched_controls(x,'d',a,{('e','000003'):Bar(100,130,100,126,1000,26)},'e',{'000001'})
        second=matched_controls(x,'d',a,{('e','000002'):Bar(100,112,100,111,1000,11)},'e',{'000001'})
        self.assertEqual([i['code'] for i in first],[i['code'] for i in second])
        self.assertEqual(first[0]['code'],'000002')
        self.assertIsNone(first[0]['event_day_return_pct'])
        self.assertTrue(second[0]['reached_case_threshold'])

    def test_geometry_is_exact_and_does_not_invent_upper_resistance(self):
        row=SimpleNamespace(day='d',code='000001',name='A',market='KOSPI',
                            c=1000,support=974,resistance=1020,high60=1020,
                            compression=.2,liquid=3000000000)
        a=geometry(row)
        self.assertEqual(a['plan']['stop'],973)
        self.assertEqual(a['risk_at_close_pct'],2.7)
        self.assertIsNone(a['higher_resistance_prior_60d'])

    def test_fresh_breakout_two_percent_and_duplicate_gate(self):
        c=['20261201','20261202']
        frame=pd.DataFrame([dict(day=c[0],code='000001',name='A',market='KOSPI',c=1020,
              resistance=1000,prior_c=999,prior_pivot=1000,compression=.3,liquid=3000000000,ix=21),
              dict(day=c[0],code='000002',name='B',market='KOSPI',c=1021,
              resistance=1000,prior_c=999,prior_pivot=1000,compression=.3,liquid=3000000000,ix=21),
              dict(day=c[1],code='000001',name='A',market='KOSPI',c=1010,
              resistance=1000,prior_c=999,prior_pivot=1000,compression=.3,liquid=3000000000,ix=22)])
        plans=plans_for(frame,c,'BREAKOUT')
        self.assertEqual(list(plans),[c[0]])
        self.assertEqual([p.code for p in plans[c[0]]],['000001'])
        self.assertEqual(plans[c[0]][0].stop,999)
        self.assertEqual(plans[c[0]][0].high,1020)

    def test_appending_future_price_does_not_change_prior_features(self):
        days = pd.bdate_range('2026-10-01',periods=35).strftime('%Y%m%d').tolist()
        rows=[]
        previous=1000
        for i, day in enumerate(days):
            c = 1000+i if i < 30 else 1800+i
            rows.append([day,'000001','A','KOSPI',c,c+20,c-20,3_000_000_000,
                         100*(c/previous-1), 1000])
            previous=c
        df=pd.DataFrame(rows,columns='day code name market c h l turn change shares'.split())
        prefix=prepare(df.iloc[:30],days[:30]).reset_index(drop=True)
        full=prepare(df,days).query('day <= @days[29]').reset_index(drop=True)
        self.assertGreater(len(prefix),0)
        pd.testing.assert_frame_equal(prefix,full)

    def test_horizons_exclude_censored_and_distinguish_target_from_realized(self):
        rows=[dict(state='MODELED_EXIT', net_pct=-6, max_close_gain_pct=16,
                   max_adverse_pct=-6.5, entry_day='a',exit_day='b'),
              dict(state='CENSORED_AFTER_ENTRY')]
        report=horizon_statistics(rows,{'a':1,'b':4})
        self.assertEqual(report['mean_net_loss_pct'],-6)
        self.assertEqual(report['mean_holding_sessions_to_exit_open'],3)
        self.assertEqual(report['target_close_observation_pct'],{'10':100.0,'15':100.0,'20':0.0})
        self.assertIsNone(horizon_statistics([], {})['target_close_observation_pct']['15'])

    def test_stress_keeps_empty_slots_and_ambiguity_separate(self):
        report=metrics([{'state':'AMBIGUOUS_ENTRY_AND_STOP'},{'state':'PASS_NO_FILL'}],
                       ['1','2'],1)
        self.assertEqual(report['unresolved'],1)
        self.assertEqual(report['blank_slots'],8)
        self.assertEqual(report['stressed_net_per_slot_pct'],-1.0)


if __name__ == '__main__':
    unittest.main()
