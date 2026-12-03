import copy
import unittest
import pandas as pd

from attention_context import SCHEMA
from direction_context import benchmark_window, enrich, interpret


class TestDirectionContext(unittest.TestCase):
    def setUp(self):
        self.dates=pd.bdate_range('2026-11-18',periods=7).strftime('%Y%m%d').tolist()
        self.asof=self.dates[5]
        data=[]
        for j,step in enumerate((-.02,.0,.01,.025),start=1):
            last=1000
            for i,day in enumerate(self.dates):
                c=round(1000*(1+step)**i)
                data.append((day,f'{j:06d}','KOSPI',c,100*(c/last-1),100))
                last=c
        self.df=pd.DataFrame(data,columns='day code market c change shares'.split())
        self.att={'data':'OBSERVED','flag':'OBSERVED_ATTENTION_PICKUP'}

    def calc(self,df=None,min_market=4):
        return benchmark_window(self.df if df is None else df,self.dates,self.asof,min_market)

    def test_distinguishes_price_alignment_from_counterevidence(self):
        _,r=self.calc()
        self.assertEqual(interpret(self.att,r['000004']),'ATTENTION_AND_PRICE_STRENGTH_ALIGNED')
        self.assertEqual(interpret(self.att,r['000001']),'ATTENTION_WITH_COUNTEREVIDENCE')
        self.assertEqual(interpret({'data':'OBSERVED','flag':'PRICE_ALREADY_EXPANDED'},r['000004']),
                         'PRICE_ALREADY_EXPANDED_NO_EARLY_LABEL')

    def test_future_market_data_does_not_change_the_benchmark(self):
        df=self.df.copy()
        df.loc[df.day>self.asof,'c']*=10
        self.assertEqual(self.calc(),self.calc(df))

    def test_market_minimum_and_incomplete_series(self):
        self.assertEqual(self.calc(min_market=5),({},{}))
        missing=self.df[~((self.df.day==self.dates[2]) & (self.df.code=='000004'))]
        _,r=self.calc(missing,min_market=3)
        self.assertNotIn('000004',r)

    def test_price_discontinuity_or_share_change_does_not_pollute_benchmark(self):
        df=self.df.copy()
        df.loc[(df.day==self.dates[3]) & (df.code=='000001'),'shares']*=2
        _,r=self.calc(df,min_market=3)
        self.assertNotIn('000001',r)

    def test_enrichment_preserves_official_plan_and_does_not_promote(self):
        market,obs=self.calc()
        price=[{'sha256':'source'}]
        q={'schema':SCHEMA,'structure_audit_schema':'NEXTGEN_PIVOT_TIMING_AUDIT_V1','inputs':price,
           'delivery_enabled':False,'order_enabled':False,'selection_modified':False,
           'rows':[{'code':'000004','market':'KOSPI','close':obs['000004']['close'],
                    'record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE','attention_context':self.att,
                    'archived_native_decision':None,'archived_native_price_fields':None}]}
        snapshot=copy.deepcopy(q)
        out=enrich(q,price,market,obs)['rows'][0]
        self.assertEqual(out['direction_context']['label'],'ATTENTION_AND_PRICE_STRENGTH_ALIGNED')
        self.assertIsNone(out['archived_native_decision'])
        self.assertIsNone(out['archived_native_price_fields'])
        self.assertEqual(q,snapshot)
        with self.assertRaisesRegex(ValueError,'OBSERVATION_SOURCE_DIGEST_MISMATCH'):
            enrich(q,[{'sha256':'wrong'}],market,obs)
        q['rows'][0]['close']+=1
        with self.assertRaisesRegex(ValueError,'DIRECTION_SIDECAR_IDENTITY_MISMATCH'):
            enrich(q,price,market,obs)

if __name__=='__main__':
    unittest.main()
