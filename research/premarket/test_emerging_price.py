from unittest import TestCase

from pandas import DataFrame
from combined_discovery import component
from emerging_price import first_recovery, rank_transitions
from scanner import Bar


class EmergingPriceTests(TestCase):
    def rank_fixture(self):
        dates=[f'202612{j:02d}' for j in range(1,9)]
        data=[]
        for k,(old,new) in enumerate([(-200,300),(-100,-100),(0,0),(100,500)]):
            closes=[10000]*3+[10000+old]*3+[10000+old+new,20000]
            last=None
            for i,(d,c) in enumerate(zip(dates,closes)):
                ret=100*(c/last-1) if last is not None else 0
                data.append({'day':d,'code':f'{k:06d}','market':'KOSPI',
                             'c':c,'shares':1000,'change':ret})
                last=c
        return DataFrame(data),dates

    def test_rank_transition_has_same_cohort_for_both_windows(self):
        df,dates=self.rank_fixture()
        old=rank_transitions(df,dates,dates[-2],min_cohort=4)
        got=old['000000'][2]
        self.assertTrue(got['transition_pass'])
        self.assertEqual((got['prior_rank_pct'],got['recent_rank_pct'],got['rank_change_pp']),(25,75,50))
        self.assertFalse(old['000003'][2]['transition_pass'])
        df.loc[df.day==dates[-1],'c']=1
        self.assertEqual(rank_transitions(df,dates,dates[-2],min_cohort=4),old)
        df.loc[(df.code=='000001')&(df.day==dates[3]),'shares']=10
        self.assertEqual(rank_transitions(df,dates,dates[-2],min_cohort=4),{})

    def test_first_recovery_requires_actual_retest_and_known_support(self):
        span=['20261130','20261201','20261202','20261203']
        code='000001'
        closes=[104,102,103,104]
        pairs={}
        for i,(day,close) in enumerate(zip(span,closes)):
            change=0 if i==0 else 100*(close/closes[i-1]-1)
            pairs[day,code]=Bar(close,close+1,101 if i==1 else 103,close,1,change)
        geometry={'entry_low':102,'entry_high':104,'structural_stop':100,
                  'setup_first_usable_on':span[1]}
        self.assertEqual(first_recovery(span,pairs,code,geometry)['support_retested_asof'],span[-2])
        self.assertIsNone(first_recovery(span,pairs,code,geometry|{'setup_first_usable_on':span[-1]}))
        self.assertIsNone(first_recovery(span,pairs,code,geometry|{'structural_stop':103}))

    def test_emerging_branch_is_distinct_from_existing_high_strength_path(self):
        a={'data':'OBSERVED','flag':'NO_PICKUP_BY_RESEARCH_RULE','prior20_median_daily_turnover_krw':10**10}
        t={'stage':'PRICE_FOLLOWTHROUGH_OBSERVED','setup_observed':'20261201',
           'turnover_observed':'20261202','followthrough_observed':'20261203',
           'known_asof':'20261203'}
        rank={'transition_pass':True}
        self.assertEqual(component(a,{'positive_and_top_quartile':False},t,rank),
                         'EMERGING_RELATIVE_RANK_AFTER_TURNOVER')
        self.assertIsNone(component(a,{'positive_and_top_quartile':False},None,rank))
        self.assertIsNone(component(a,{'positive_and_top_quartile':False},
                                    t|{'stage':'WAITING_FOR_PRICE_CONFIRMATION'},rank))
        self.assertEqual(component(a,{'positive_and_top_quartile':True},t,rank),
                         'SEQUENCED_TURNOVER_AND_PRICE_STRENGTH')
