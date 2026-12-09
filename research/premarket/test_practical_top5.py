import unittest

from practical_top5 import assess, proximity, render_mobile


def sample():
    n={'name':'sample','entry_low':38750,'entry_high':40000,'stop_ref':38000,'financial_verdict':'REVIEW_REQUIRED'}
    expiry='2026-12-08T15:30:00+09:00'
    g=n|{'asof_close':40850,'geometry_validated':True,'r1_ref':43200,
         'archive_source_id':'archive','entry_valid_until':expiry}
    s={'asof':'20261207','metrics':{'close':40850,'atr14':1417,'rs':.02,'rvol':.34},
       'pharmaceutical_biotech_excluded':False,'overheated':False,'research_observation_only':False,
       'representative_plan':{'valid':True,'state':'WATCH','signal_not_backdated':True,'original_plan_changed':False,
           'trigger_date':'20261127','targets':{'r1':43200},
           'geometry':{'valid':True,'entry_low':38750,'entry_high':40000,'stop':38000},
           'original_plan':{'code':'000002','source_id':'archive','initial_entry_low':38750,
                            'initial_entry_high':40000,'initial_structural_stop':38000}}}
    q={'growth_bonus':6,'base':59.75,'quarter':None,'sector_link':None}
    r={'status':'CORE_PASS','pending':[]}
    return '000002',n,g,s,q,r,set(),expiry


class TopTests(unittest.TestCase):
    def test_does_not_require_optional_sector_or_volume_every_time(self):
        r=assess(*sample())
        self.assertEqual((r['price_state'],r['state']),('NEAR_ENTRY','RESEARCH_TOP5_POOL'))
        self.assertEqual(r['band'],[38750,40000])
        self.assertFalse(r['trade_approved'])

    def test_core_unknown_is_review_and_known_failure_is_block(self):
        c,n,g,s,q,r,b,e=sample()
        review=assess(c,n,g,s,q,r|{'status':'REVIEW_REQUIRED','pending':['KRX_UNKNOWN']},b,e)
        self.assertEqual(review['state'],'NEAR_OR_READY_PENDING_CORE')
        self.assertEqual(review['reasons'],['KRX_UNKNOWN'])
        self.assertEqual(assess(c,n,g,s,q,r|{'status':'FAIL'},b,e)['state'],'NOT_SELECTED')

    def test_legacy_observation_stays_review_not_top(self):
        c,n,g,s,q,r,b,e=sample()
        s['research_observation_only']=True
        s['metrics']['failed_legacy_filters']=['CLOSE_GE_MA20']
        row=assess(c,n,g,s,q,r,b,e)
        self.assertEqual((row['price_state'],row['state']),('NEAR_ENTRY','NEAR_OR_READY_PENDING_CORE'))
        self.assertEqual(row['band'],[38750,40000])
        self.assertEqual(row['reasons'],['LEGACY_FILTER_OBSERVATION_ONLY'])
        self.assertEqual(row['legacy_filter_reasons'],['CLOSE_GE_MA20'])
        self.assertEqual(assess(c,n,g,s,q,r,{c},e)['state'],'NOT_SELECTED')
        self.assertEqual(assess(c,n,g,s,q,r|{'status':'FAIL'},b,e)['state'],'NOT_SELECTED')

    def test_strict_geometric_stop_and_no_chase(self):
        self.assertEqual(proximity(40850,38750,40000,38000,43200,1417),'NEAR_ENTRY')
        self.assertEqual(proximity(40850,38750,40000,37999,43200,1417),'STOP_RISK_ABOVE_5PCT')
        self.assertEqual(proximity(41300,38750,40000,38000,43200,2500),'TOO_FAR_ABOVE_BAND')
        self.assertEqual(proximity(40850,38750,40000,38000,43200,1000),'TOO_FAR_ABOVE_BAND')
        self.assertEqual(proximity(40000,38750,40000,38000,43200,1417),'ENTRY_READY')
        self.assertEqual(proximity(38749,38750,40000,38000,43200,1417),'BELOW_BAND_NEEDS_NEW_CONFIRMATION')
        self.assertEqual(proximity(43200,38750,40000,38000,43200,1417),'RESISTANCE_ALREADY_REACHED')

    def test_duplicates_biotech_and_overheat_always_block(self):
        c,n,g,s,q,r,b,e=sample()
        self.assertIn('DUPLICATE_WITHIN_20_SESSIONS',assess(c,n,g,s,q,r,{c},e)['reasons'])
        self.assertEqual(assess(c,n,g,s|{'pharmaceutical_biotech_excluded':True},q,r,b,e)['state'],'NOT_SELECTED')
        self.assertEqual(assess(c,n,g,s|{'overheated':True},q,r,b,e)['state'],'NOT_SELECTED')

    def test_alternate_preview_band_cannot_fill_active_rank(self):
        c,n,g,s,q,r,b,e=sample()
        x=assess(c,n|{'entry_high':40500},g,s,q,r,b,e)
        self.assertIn('UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE',x['reasons'])
        self.assertEqual(x['state'],'NOT_SELECTED')

    def test_wrong_date_mobile_is_rejected(self):
        with self.assertRaises(ValueError):
            render_mobile('2026-12-06 종가 기준</main>',{'asof':'20261207','trade_approved':False})


if __name__=='__main__':
    unittest.main()
