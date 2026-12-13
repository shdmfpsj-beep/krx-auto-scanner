import unittest
from ultimate_reality import disposition
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from ultimate_reality import (build_buckets, excluded_business, observe, observation_rows, observed_continuity, mobile_state,
                              price_read, sector_relationship, choose_archived_route, scoped_observation, opening_access, followup)


def setup():
    days=[f'202612{d:02}' for d in range(1,8)]
    code='000001'
    row={'asof':days[-1],'market':'KOSDAQ','name':'test','overheated':False,
         'pharmaceutical_biotech_excluded':False,'trade_approved':False,'research_observation_only':False,
         'metrics':{'close':40850,'atr14':1417,'value20':1_500_000_000,'rs':.025},
         'representative_plan':{'pattern':'P2','valid':True,'signal_not_backdated':True,
             'original_plan_changed':False,'trigger':5,'trigger_date':days[5],'signal_use_session_index':6,
             'targets':{'r1':43200},'support':{'known':3},
             'geometry':{'valid':True,'entry_low':38750,'entry_high':40000,'stop':38000},
             'original_plan':{'code':code,'source_id':'source','initial_r1':43200,
                'initial_entry_low':38750,'initial_entry_high':40000,'initial_structural_stop':38000}}}
    return code,row,days,'source',('KOSDAQ',40850)


class RealityTests(unittest.TestCase):
    def test_independent_market_route_and_watch_separation(self):
        code,r,days,source,raw=setup()
        v=price_read(code,r,days,source,raw)
        self.assertEqual((v['route'],v['price_state'],v['reasons']),
                         ('BREAKOUT_SUPPORT','NEAR_ENTRY',[]))
        r['metrics']['value20']=700_000_000
        o=price_read(code,r,days,source,raw)
        self.assertIn('BELOW_EXISTING_20D_LIQUIDITY_FLOOR',o['reasons'])
        top,watch,review=build_buckets({'research_top5':[],'pending_core_review':[]},[o],True)
        self.assertEqual([len(x) for x in (top,watch,review)],[0,1,0])

    def test_no_change_to_archived_bands_or_forbidden_business(self):
        code,r,days,source,raw=setup()
        for key,value in [('pharmaceutical_biotech_excluded',True),('overheated',True),('trade_approved',True)]:
            self.assertIsNone(price_read(code,r|{key:value},days,source,raw))
        c=deepcopy(r);c['representative_plan']['geometry']['entry_high']=41000
        self.assertIsNone(price_read(code,c,days,source,raw))
        c=deepcopy(r);c['representative_plan']['support']['known']=6
        self.assertIsNone(price_read(code,c,days,source,raw))

    def test_alternate_archived_route_only_when_primary_not_actionable(self):
        code,r,days,source,raw=setup()
        prior=deepcopy(r['representative_plan'])
        p=deepcopy(prior)
        p['geometry'].update(entry_low=39000, entry_high=39500, stop=38000)
        p['original_plan'].update(initial_entry_low=39000, initial_entry_high=39500)
        alternate=prior | {'pattern':'P3'}
        r['representative_plan']=p
        r['plans']=[p,alternate]
        found, routes=choose_archived_route(code,r,days,source,raw)
        self.assertEqual(routes,{'BREAKOUT_SUPPORT','SUPPORT_RECLAIM'})
        self.assertEqual(found['representative_route_state'],'TOO_FAR_ABOVE_BAND')
        self.assertEqual((found['route'],found['band'],found['stop']),('SUPPORT_RECLAIM',[38750,40000],38000))
        self.assertTrue(found['archived_route_fallback'])
        self.assertFalse(found['trade_approved'])
        r['representative_plan']=prior
        self.assertNotIn('archived_route_fallback',choose_archived_route(code,r,days,source,raw)[0])

    def test_alternate_does_not_bypass_risk_or_common_liquidity(self):
        code,r,days,source,raw=setup()
        alternate=deepcopy(r['representative_plan'])
        r['representative_plan']=None
        r['plans']=[alternate]
        self.assertTrue(choose_archived_route(code,r,days,source,raw)[0]['archived_route_fallback'])
        r['metrics']['value20']=999_999_999
        self.assertIsNone(choose_archived_route(code,r,days,source,raw)[0])
        r['metrics']['value20']=1_500_000_000
        alternate['geometry']['stop']=37999
        alternate['original_plan']['initial_structural_stop']=37999
        self.assertIsNone(choose_archived_route(code,r,days,source,raw)[0])

    def test_no_promotion_without_core_and_rights(self):
        row={'code':'000001','core_state':'REVIEW_REQUIRED','price_state':'NEAR_ENTRY','score':75,
             'sector_evidence':False,'reasons':['KRX_RESTRICTION_STATUS_UNVERIFIED']}
        rv={'research_top5':[],'pending_core_review':[row]}
        top,_,review=build_buckets(rv,[],False)
        self.assertFalse(top)
        self.assertIn('KRX_CORPORATE_ACTIONS_UNVERIFIED',review[0]['reasons'])

    def test_disposition_partitions_and_review_does_not_promote_observation(self):
        row={'code':'000001','core_state':'CORE_PASS','price_state':'NEAR_ENTRY','score':75,
             'legacy_observation_only':True,'sector_evidence':False,'reasons':['LEGACY_FILTER_OBSERVATION_ONLY']}
        top,watch,review=build_buckets({'research_top5':[],'pending_core_review':[row]},[],True)
        self.assertEqual([len(top),len(watch),len(review)],[0,0,1])
        issuer={'name':'name','overheated':False,'pharmaceutical_biotech_excluded':False}
        scan={'000001':issuer,'000002':issuer}
        result=disposition(scan,{'000001':{}},{'000001':row},{'TOP':top,'WATCH':watch,'REVIEW':review},
                           {'000002'},set(scan),'20261208')
        self.assertEqual([(x['code'],x['bucket']) for x in result],[('000001','REVIEW'),('000002','REJECTED')])
        self.assertIn('DUPLICATE_WITHIN_20_SESSIONS',result[1]['reasons'])
        with self.assertRaisesRegex(ValueError,'DUPLICATE_CANDIDATE_DISPOSITION'):
            disposition(scan,{}, {},{'TOP':review, 'REVIEW':review},set(),set(scan),'20261208')

    def test_missing_or_watch_price_state_never_defaults_to_top_b(self):
        core={'code':'000001','core_state':'CORE_PASS','price_state':'NO_ENTRY_BAND',
              'score':80,'sector_evidence':False,'reasons':[]}
        result={'research_top5':[core],'pending_core_review':[]}
        top,watch,review=build_buckets(result,[],True)
        self.assertFalse(top or review)
        self.assertIn('PRICE_ACCESS_NOT_READY',watch[0]['reasons'])
        top,watch,review=build_buckets(result,[],False)
        self.assertFalse(top or watch)
        self.assertIn('KRX_CORPORATE_ACTIONS_UNVERIFIED',review[0]['reasons'])

    def test_limits_five_and_uses_entry_tiers(self):
        eligible=[{'code':f'{i:06}', 'core_state':'CORE_PASS','price_state':'NEAR_ENTRY',
                   'score':67-i,'sector_evidence':False,'reasons':[]} for i in range(1,7)]
        eligible[-1]['price_state']='ENTRY_READY'
        rv={'research_top5':eligible[:5], 'policy_eligible_pool':eligible,'pending_core_review':[]}
        top,_,_=build_buckets(rv,[],True)
        self.assertEqual(len(top),5)
        self.assertEqual([r['tier'] for r in top],['TOP A']+['TOP B']*4)
        self.assertEqual(top[0]['code'],eligible[-1]['code'])
        with self.assertRaises(ValueError):
            build_buckets(rv | {'pending_core_review':[eligible[0]]},[],True)

    def test_biotech_and_business_sector_cannot_be_inferred(self):
        self.assertTrue(excluded_business('004720','20261207'))
        self.assertFalse(excluded_business('004720','20260501'))
        self.assertEqual(sector_relationship(None,None,False),'UNVERIFIED')
        q={'receipt':'20261113000604','corp_code':'00596677','period':'11014','division':'CFS'}
        seg=q|{'receipt_namespace':'DART','document_locator':'report table',
                'external_revenue_share':.6,'source':'OPENDART_VERIFIED_SEGMENT_DISCLOSURE'}
        self.assertEqual(sector_relationship(seg,q,False),'BUSINESS_RELATED')
        self.assertEqual(sector_relationship(seg,q,True),'DIRECT_EARNINGS_EVIDENCE')
        self.assertEqual(sector_relationship(seg|{'corp_code':'00000000'},q,True),'UNVERIFIED')
        self.assertEqual(sector_relationship({'source':'DATED_RESEARCH_THEME_CROSSREFERENCE',
                      'theme_only':True,'document_locator':'dated research source'},None,False),'THEME_ONLY')

    def test_prior_native_band_wins_over_shadow_for_comparison_only(self):
        old={'000001':{'top5':True,'entry_low':95,'entry_high':100,'stop_ref':96},
             '000002':{'top5':True,'entry_low':98,'entry_high':100,'stop_ref':96}}
        review=[{'code':'000002','band':[99,101],'stop':97},{'code':'000003','band':[96,100],'stop':95}]
        observed=observation_rows(old,[],review)
        self.assertEqual([(x['code'],x['band'],x['observation_role']) for x in observed],
                         [('000002',[98,100],'ARCHIVED_NATIVE_TOP5'),('000003',[96,100],'RESEARCH_REVIEW')])

    def test_mobile_uses_prior_close_and_prints_fixed_expiry_only_outside_watch(self):
        r={'close':40850,'band':[38750,40000],'price_state':'NEAR_ENTRY',
           'entry_valid_until':'2026-12-08T06:30:00+00:00'}
        txt=mobile_state(r,'REVIEW')
        self.assertIn('기준일 종가 40,850원',txt)
        self.assertIn('상단보다 850원 높음',txt)
        self.assertIn('12/08 15:30 KST',txt)
        self.assertNotIn('15:30',mobile_state(r,'WATCH'))
        with self.assertRaises(ValueError):
            mobile_state(r|{'entry_valid_until':'2026-12-08T06:30:00'},'REVIEW')

    def test_close_reference_can_change_with_same_shares(self):
        p=('ksq',(2070,2080,2060,2072,140,299000,6930000,2))
        n=('ksq',(2075,2085,2074,2075,150,313000,6930000,0))
        self.assertEqual(observed_continuity(p,n),'REFERENCE_PRICE_DISCONTINUITY')
        self.assertEqual(observed_continuity(p,(n[0],n[1][:-1]+(3,))),'DAILY_ARITHMETIC_MATCH_ONLY')
        self.assertEqual(observed_continuity(p,(n[0],n[1][:-1]+(None,))),'REFERENCE_PRICE_UNVERIFIED')

    def test_ohlc_is_not_execution_and_needs_valid_bar(self):
        band, stop = (96, 100), 90
        for bar, state, stop_state in (
            ((105,110,95,98),'RECORDED_IN_BAND_PRICE_NOT_A_FILL','STOP_LEVEL_NOT_OBSERVED'),
            ((105,110,90,100),'RECORDED_BAND_EDGE_PRICE_NOT_A_FILL','INTRADAY_STOP_LEVEL_ONLY'),
            ((105,110,89,94),'RANGE_OVERLAPS_BAND_NOT_A_FILL','INTRADAY_STOP_LEVEL_ONLY'),
            ((105,110,89,90),'RANGE_OVERLAPS_BAND_NOT_A_FILL','CLOSE_AT_OR_BELOW_STOP'),
            ((89,100,88,89),'RECORDED_BAND_EDGE_PRICE_NOT_A_FILL','CLOSE_AT_OR_BELOW_STOP'),
            ((105,110,101,104),'BAND_NOT_REACHED_PASS','STOP_LEVEL_NOT_OBSERVED'),
            ((94,95,89,90),'BAND_NOT_REACHED_PASS','CLOSE_AT_OR_BELOW_STOP')):
            r=observe(bar,band,stop)
            self.assertEqual((r['state'],r['stop_evidence']),(state,stop_state))
            self.assertIsNone(r['fill'])
            self.assertIsNone(r['sequence'])
        with self.assertRaises(ValueError):
            observe([105,100,95,100],band,stop)

    def test_different_tapes_same_ohlc_only_prove_overlap(self):
        band, stop = (9800,10000),9600
        tapes=((10100,10300,9500,10100),(10100,10300,9900,9500,10100))
        self.assertNotEqual(*(any(band[0]<=p<=band[1] for p in tape) for tape in tapes))
        bars=[(t[0],max(t),min(t),t[-1]) for t in tapes]
        self.assertEqual(*bars)
        r=observe(bars[0],band,stop)
        self.assertEqual(r['state'],'RANGE_OVERLAPS_BAND_NOT_A_FILL')
        self.assertEqual(r['stop_evidence'],'INTRADAY_STOP_LEVEL_ONLY')
        self.assertIsNone(r['sequence'])

    def test_uncertified_bar_cannot_be_pass_and_recorded_price_is_not_chase(self):
        band, stop = (96,100),90
        self.assertEqual(scoped_observation((105,110,101,104),band,stop,False),
                         dict(state='DAILY_PRICE_SCOPE_UNVERIFIED',stop_evidence='UNVERIFIED',
                              fill=None,sequence=None))
        bar=(105,110,95,98)
        self.assertEqual(opening_access(bar,band,stop),'OPEN_ABOVE_BAND_NO_CHASE')
        self.assertIsNone(scoped_observation(bar,band,stop,True)['fill'])

    def test_followup_entrypoint_keeps_stop_fill_and_scope_separate(self):
        asof,entry,code='20261211','20261214','000001'
        policy={'entry_session':entry}
        row={'code':code,'band':[96,100],'stop':90,'r1':110,'r2':115}
        prior=('stk',(103,110,98,103,500,53000,1000,1))
        later=('stk',(105,110,89,90,500,50000,1000,-13))
        cert=dict(regular_session_certified=True,corporate_actions_certified=True)
        with TemporaryDirectory() as temp:
            p=Path(temp)/'synthetic.zip'
            with ZipFile(p,'w'):
                pass
            with patch('ultimate_reality.verify_native_evidence',return_value=cert), patch(
                'ultimate_reality.native_input',return_value=({code:True},[asof,entry],None,None)), patch(
                'ultimate_reality.quote_snapshot',side_effect=[{code:later},{code:prior}]*2):
                spec=(p,'synthetic','2026-12-15T08:00:00+09:00')
                r=followup(spec,asof,policy,[row],{code:prior},cert)['rows'][0]
                self.assertEqual(r['state'],'RANGE_OVERLAPS_BAND_NOT_A_FILL')
                self.assertEqual(r['stop_evidence'],'CLOSE_AT_OR_BELOW_STOP')
                self.assertEqual(r['opening_access'],'OPEN_ABOVE_BAND_NO_CHASE')
                self.assertIsNone(r['entry_executed'])
                self.assertEqual(r['r1_evidence'],'DAILY_HIGH_AT_OR_ABOVE_TARGET_NOT_A_FILL')
                self.assertEqual(r['r2_evidence'],'DAILY_HIGH_BELOW_TARGET')
                self.assertIsNone(r['sequence'])
                r=followup(spec,asof,policy,[row],{code:prior},{})['rows'][0]
                self.assertEqual(r['state'],'DAILY_PRICE_SCOPE_UNVERIFIED')
                self.assertIsNone(r['opening_access'])
                self.assertEqual(r['r1_evidence'],'TARGET_SESSION_UNVERIFIED')


if __name__=='__main__':
    unittest.main()
