import copy
import unittest
import pandas as pd

from attention_context import append_market_observations, join_native, metrics_for_date


class TestAttentionContext(unittest.TestCase):
    def setUp(self):
        self.days=pd.bdate_range('2026-10-01',periods=27).strftime('%Y%m%d').tolist()
        self.asof=self.days[24]
        rows=[]
        for i,d in enumerate(self.days):
            for j in range(1,5):
                turn=j*100_000_000 if j!=1 or i<20 else 1_000_000_000
                rows.append((d,f'{j:06d}','KOSPI',1000,turn,0,1_000_000))
        self.data=pd.DataFrame(rows,columns='day code market c turn change shares'.split())
        self.pool={'asof':self.asof,'candidates':[{'code':'000001','market':'KOSPI','close':1000,
            'entry_low':None,'entry_high':None,'stop_ref':None,'geometry_validated':False}]}
        self.dec={'asof':self.asof,'candidates':[{'code':'000001','market':'KOSPI','status':'WATCH',
                                                  'financial_verdict':'REVIEW_REQUIRED','top5':False}]}

    def table(self, df=None):
        return metrics_for_date(self.data if df is None else df,self.days,self.asof)

    def test_early_pickup_without_price_jump_and_without_investor_flow_claim(self):
        p=self.table()['000001'][2]
        self.assertEqual(p['flag'],'OBSERVED_ATTENTION_PICKUP')
        self.assertAlmostEqual(p['market_share_pct_today'],100/1.9,places=5)
        self.assertEqual(p['turnover_rank_move_5d_pp'],75)
        self.assertEqual(p['investor_flow_status'],'NOT_INFERRED_FROM_TURNOVER')

    def test_an_existing_top_rank_can_add_share_without_rank_room(self):
        x=self.data.copy()
        x.loc[x.code=='000001','turn']=100_000_000
        x.loc[(x.code=='000004') & (x.day>=self.days[20]),'turn']=1_500_000_000
        self.assertEqual(self.table(x)['000004'][2]['flag'],'OBSERVED_LEADER_SHARE_PICKUP')

    def test_future_rows_are_excluded_by_cutoff(self):
        copy_=self.data.copy()
        copy_.loc[copy_.day>self.asof,'turn']*=10_000
        self.assertEqual(self.table(),self.table(copy_))

    def test_nonconsecutive_or_share_change_means_no_observation(self):
        missing=self.data[~((self.data.day==self.days[18])&(self.data.code=='000001'))]
        self.assertNotIn('flag',self.table(missing)['000001'][2])
        changed=self.data.copy()
        changed.loc[(changed.day==self.asof)&(changed.code=='000001'),'shares']*=2
        self.assertNotIn('flag',self.table(changed)['000001'][2])

    def test_already_expanded_is_not_early_attention(self):
        changed=self.data.copy()
        test=(changed.day==self.asof)&(changed.code=='000001')
        changed.loc[test,'c']=1060
        changed.loc[test,'change']=6
        self.assertEqual(self.table(changed)['000001'][2]['flag'],'PRICE_ALREADY_EXPANDED')

    def test_join_preserves_watch_geometry_review_and_owned_objects(self):
        snapshot=copy.deepcopy((self.pool,self.dec))
        p,=join_native(self.asof,self.table(),self.pool,self.dec)
        self.assertEqual(p['archived_native_decision']['status'],'WATCH')
        self.assertFalse(p['archived_native_decision']['top5'])
        self.assertIsNone(p['archived_native_price_fields']['entry_high'])
        p['archived_native_decision']['top5']=True
        self.assertEqual((self.pool,self.dec),snapshot)

    def test_archived_operating_decision_can_omit_market(self):
        decision=copy.deepcopy(self.dec)
        del decision['candidates'][0]['market']
        row,=join_native(self.asof,self.table(),self.pool,decision)
        self.assertEqual(row['archived_native_decision']['financial_verdict'],'REVIEW_REQUIRED')

    def test_missing_decision_not_interpreted_as_a_financial_result(self):
        p,=join_native(self.asof,self.table(),self.pool,None)
        self.assertIsNone(p['archived_native_decision'])
        self.assertEqual(p['decision_evidence'],'MISSING_NOT_FINANCIAL_FAIL')

    def test_market_finds_only_liquid_observations_and_never_makes_plan(self):
        obs={'flag':'OBSERVED_ATTENTION_PICKUP','prior20_median_daily_turnover_krw':2_000_000_000}
        rows=[{'code':'000001','record_source':'ARCHIVED_NEXTGEN'}]
        table={'000001':('KOSPI',1000,obs),'000002':('KOSPI',1000,obs),
               '000003':('KOSPI',1000,obs|{'prior20_median_daily_turnover_krw':1999})}
        out=append_market_observations(rows,table)
        self.assertEqual([r['code'] for r in out],['000001','000002'])
        self.assertIsNone(out[1]['archived_native_decision'])
        self.assertIsNone(out[1]['archived_native_price_fields'])
        self.assertEqual(len(rows),1)

    def test_same_date_price_market_and_unique_code_required(self):
        with self.assertRaisesRegex(ValueError,'NATIVE_ASOF_MISMATCH'):
            join_native(self.asof,self.table(),self.pool|{'asof':self.days[25]},self.dec)
        with self.assertRaisesRegex(ValueError,'NATIVE_MARKET_OR_CLOSE_MISMATCH'):
            join_native(self.asof,self.table(),self.pool|{'candidates':[self.pool['candidates'][0]|{'close':1001}]},self.dec)
        with self.assertRaisesRegex(ValueError,'DUPLICATE_OR_INVALID_NATIVE_CODE'):
            join_native(self.asof,self.table(),self.pool|{'candidates':self.pool['candidates']*2},self.dec)


if __name__=='__main__':
    unittest.main()
