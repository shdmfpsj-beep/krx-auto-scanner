import unittest
from datetime import date,timedelta
from compressed_reversal import setup
from combined_discovery import compressed_band
from scanner import Bar


class CompressionTest(unittest.TestCase):
    def fixture(self):
        # Fictitious series to test causality; not a market result.
        first=date(2026,10,5)
        days=[]
        for i in range(40):
            q=first+timedelta(days=i)
            if q.weekday()<5:days.append(q.strftime('%Y%m%d'))
        days=days[:25]
        code='000001'
        rows=[(116-i//2,122-i//2,110-i//2,116-i//2) for i in range(20)]
        rows += [(101,103,100,102),(102,103,100,102),(102,103,101,102),
                 (102,103,101,103),(103,105,102,104)]
        bars={}
        prev=rows[0][-1]
        for d,(o,h,l,c) in zip(days,rows):
            bars[d,code]=Bar(o,h,l,c,1000,100*(c/prev-1))
            prev=c
        turnover={d:3_000_000_000 for d in days}
        turnover[days[-1]]=4_000_000_000
        market={d:10**12 for d in days}
        relative={'relative_to_median_5d_pp':1.2}
        return days,bars,code,turnover,market,relative

    def test_detects_compressed_turn_requiring_both_absolute_and_relative_turnover(self):
        args=self.fixture()
        e=setup(*args)
        self.assertEqual((e['support_low'],e['old_ceiling'],e['current_close']),(100,103,104))
        self.assertTrue(e['absolute_KRW_turnover_higher_than_base'])
        days,bars,code,turn,market,rel=args
        turn[days[-1]]=turn[days[-2]]
        self.assertIsNone(setup(*args))

    def test_falling_market_does_not_supply_absolute_increase(self):
        args=self.fixture()
        days,bars,code,turn,market,rel=args
        market[days[-1]]//=2
        turn[days[-1]]=turn[days[-2]]-1
        self.assertIsNone(setup(*args))

    def test_no_overhead_reference_no_research_plan(self):
        args=self.fixture()
        e=setup(*args)
        self.assertIsNone(compressed_band({'code':args[2]},args[0],args[1],e))

    def test_known_overhead_does_not_permit_overrisk(self):
        args=self.fixture()
        days,bars,code,*_=args
        e=setup(*args)
        r={'code':code,'structure':{'pivots':[
            {'id':'old-H','kind':'H','center':2,'confirmed':4,'available_from':5,
             'occurred_date':days[2],'confirmed_date':days[4],'usable_date':days[5],
             'price':121}]}}
        ok=compressed_band(r,days,bars,e)
        self.assertEqual((ok['entry_low'],ok['entry_high'],ok['structural_stop'],ok['resistance_reference']),
                         (103,104,100,121))
        self.assertIsNone(compressed_band(r,days,bars,e|{'support_low':98}))
        rejected=r|{'representative_plan':{'valid':False,
                    'reasons':['PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER']}}
        self.assertIsNone(compressed_band(rejected,days,bars,e))
