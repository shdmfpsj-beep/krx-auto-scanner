import copy
import unittest
import pandas as pd

from attention_context import SCHEMA
from attention_persistence import characterize, current_context, enrich, five_day_descriptor, structure_guard
from direction_context import SCHEMA_DIRECTION
from pivot_timing_audit import audit_band


class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.days=pd.bdate_range('2026-10-01',periods=30).strftime('%Y%m%d').tolist()
        self.asof=self.days[27]
        rows=[]
        for i,d in enumerate(self.days):
            rows += [(d,'000001','KOSPI',100,2 if i<25 else 5,0,20),
                     (d,'000002','KOSPI',100,10,0,20),
                     (d,'000003','KOSDAQ',100,10,0,20)]
        self.df=pd.DataFrame(rows,columns='day code market c turn change shares'.split())

    def test_dominant_single_day_is_not_sustained(self):
        x=five_day_descriptor([1.0]*20+[1.,1.,1.,1.,8.])
        self.assertEqual(x['shape'],'ONE_DAY_DOMINANT_SHOCK')
        self.assertEqual(x['elevated_days_of_5'],1)

    def test_recent_first_and_ongoing_sustained_are_distinct(self):
        first=characterize([1.]*25+[1.5]*3)
        ongoing=characterize([1.]*22+[1.5]*6)
        self.assertEqual(first['label'],'FIRST_SUSTAINED_PICKUP_IN_4_WINDOWS')
        self.assertEqual(ongoing['label'],'SUSTAINED_PICKUP_OBSERVED_IN_PRIOR_WINDOWS')

    def test_observations_after_cutoff_change_nothing(self):
        d=self.df.copy()
        d.loc[d.day>self.asof,'turn']*=123
        self.assertEqual(current_context(self.df,self.days,self.asof),
                         current_context(d,self.days,self.asof))
        r=current_context(self.df,self.days,self.asof)['000001'][2]
        self.assertEqual(r['label'],'FIRST_SUSTAINED_PICKUP_IN_4_WINDOWS')

    def test_missing_or_noncomparable_data_do_not_get_pattern_labels(self):
        d=self.df[~((self.df.day==self.days[19])&(self.df.code=='000001'))].copy()
        self.assertEqual(current_context(d,self.days,self.asof)['000001'][2]['label'],
                         'INSUFFICIENT_CONTIGUOUS_COMPARABLE_HISTORY')
        d=self.df.copy()
        d.loc[(d.day==self.days[19])&(d.code=='000001'),'shares']*=2
        self.assertEqual(current_context(d,self.days,self.asof)['000001'][2]['label'],
                         'INSUFFICIENT_CONTIGUOUS_COMPARABLE_HISTORY')

    def test_preserve_sidelined_observation(self):
        prices=[{'sha256':'one'}]
        a={'schema':SCHEMA,'direction_context_schema':SCHEMA_DIRECTION,'inputs':prices,
           'delivery_enabled':False,'order_enabled':False,'selection_modified':False,
           'rows':[{'code':'000001','market':'KOSPI','close':100,'archived_native_decision':None,
                    'archived_native_price_fields':None,
                    'record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE'}]}
        original=copy.deepcopy(a)
        r=enrich(a,prices,current_context(self.df,self.days,self.asof))['rows'][0]
        self.assertEqual(a,original)
        self.assertIsNone(r['archived_native_price_fields'])
        self.assertIsNone(r['archived_native_decision'])
        self.assertEqual(r['attention_persistence_context']['price_structure_reference'],
                         'NO_VERIFIED_NATIVE_PRICE_BAND')

    def test_fixed_archive_structure_is_rechecked_not_rewritten(self):
        r={'record_source':'ARCHIVED_NEXTGEN','archived_native_price_fields':
            {'entry_low':975,'entry_high':1000,'stop_ref':950},
            'archived_structure_timing':{'risk_audit':audit_band(975,1000,950),'evidence':'VERIFIED_ARCHIVED_PLAN'}}
        self.assertEqual(structure_guard(r),'VERIFIED_NATIVE_BAND_UNCHANGED_NOT_ADMISSION')
        r['archived_native_price_fields']['stop_ref']=951
        with self.assertRaisesRegex(ValueError,'PERSISTENCE_NATIVE_STRUCTURE_MISMATCH'):
            structure_guard(r)

if __name__=='__main__':
    unittest.main()
