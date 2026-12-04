from unittest import TestCase

from retained_turnover import retained_observation, sequential_route
from scanner import Bar


class RetainedTurnoverTests(TestCase):
    code='123456'
    days=['20261130','20261201','20261202','20261203','20261204']

    def fixture(self, event):
        bars={(d,self.code):Bar(100,103,98,100,10,0) for d in self.days}
        points={d:{self.code:('KOSPI',100,{
            'data':'OBSERVED','prior20_median_daily_turnover_krw':2_000_000_000,
            'flag':'OBSERVED_ATTENTION_PICKUP' if i==event else 'NO_PICKUP_BY_RESEARCH_RULE',
            'market_share_5d_vs_prior20_multiple':1.3})} for i,d in enumerate(self.days)}
        return bars,points

    def select(self, bars,points):
        return retained_observation(self.days,bars,self.code,'KOSPI',points)

    def test_within_three_sessions_and_future_evidence_not_consumed(self):
        b,p=self.fixture(1)
        self.assertEqual(self.select(b,p)['age_sessions'],3)
        p[self.days[-1]][self.code][2]['flag']='OBSERVED_ATTENTION_PICKUP'
        self.assertEqual(self.select(b,p)['turnover_observed_asof'],self.days[1])
        for age_out in (0,4):
            self.assertIsNone(self.select(*self.fixture(age_out)))

    def test_an_intervening_break_cannot_be_repaired_by_todays_close(self):
        for changed in (Bar(100,104,98,100,10,0),Bar(100,103,97,100,10,0),
                        Bar(100,103,98,100,11,0),None):
            b,p=self.fixture(1)
            b[(self.days[2],self.code)]=changed
            self.assertIsNone(self.select(b,p))
        b,p=self.fixture(1)
        del p[self.days[2]]
        self.assertIsNone(self.select(b,p))

    def test_reject_thin_or_overheated_event_and_lost_price_setup(self):
        for day in (1,2,4):
            b,p=self.fixture(1)
            p[self.days[day]][self.code][2]['prior20_median_daily_turnover_krw']=1_999_999_999
            self.assertIsNone(self.select(b,p))
        b,p=self.fixture(1)
        evidence=self.select(b,p)
        established={'positive_and_top_quartile':True}
        emerging={'positive_and_top_quartile':False}
        self.assertEqual(sequential_route(evidence,established,None,None),
                         'RETAINED_TURNOVER_THEN_ESTABLISHED_PRICE')
        self.assertEqual(sequential_route(evidence,emerging,None,{'transition_pass':True}),
                         'RETAINED_TURNOVER_THEN_EMERGING_RANK')
        self.assertIsNone(sequential_route(evidence,established,{'stage':'COMPRESSED_SETUP_LOST'},None))
        self.assertIsNone(sequential_route(evidence,emerging,None,None))

    def test_retained_path_requires_retest_not_earlier_than_turnover(self):
        from combined_discovery import route_recovery

        days=self.days[-4:]
        bars={(d,self.code):bar for d,bar in zip(days,(
            Bar(100,103,100,101,10,0),
            Bar(101,103,99,100,10,100*(100/101-1)),
            Bar(103,104,103,104,10,4),
            Bar(104,106,104,105,10,100*(105/104-1)),
        ))}
        geometry={'setup_first_usable_on':days[0],
                  'entry_low':99,'entry_high':102,'structural_stop':98}
        self.assertIsNotNone(route_recovery(days,bars,self.code,geometry,
                                           {'turnover_observed_asof':days[1]}))
        self.assertIsNone(route_recovery(days,bars,self.code,geometry,
                                         {'turnover_observed_asof':days[2]}))
