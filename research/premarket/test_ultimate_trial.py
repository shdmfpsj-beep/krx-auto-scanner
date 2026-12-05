import copy
import unittest
from combined_discovery import finish_band
from discovery_handoff import ROLE
from pilot_compare import EXTRA, NATIVE
from pivot_timing_audit import audit_band
from ultimate_trial import evaluate, join_archived_watch_study, package

DATE='20261202'
FLAGS=dict(trade_approved=False,delivery_enabled=False,live_selection_changed=False)


class UltimateTrialTest(unittest.TestCase):
    def fixture(self):
        # Synthetic math only: actual archived case is separately run with pinned data.
        band=finish_band(audit_band(102,103,100),117,103,
                         'NEW_CONFIRMED_HIGHER_LOW_GEOMETRY',DATE,DATE)
        original=dict(code='000001',source=NATIVE,research_plan=None)
        additional=dict(code='000002',source=EXTRA,
             route='MARKET_SHARE_PICKUP_AND_PRICE_STRENGTH',relative_5d_pp=4.2,
             turnover_share_multiple=1.25,finance_state='NOT_ADJUDICATED_IN_NATIVE_POOL',
             research_plan=band)
        r=dict(FLAGS,asof=DATE,production_top5_unchanged=1, research_shortlist_size=1,
               rows=[original,additional],native_sha256='a'*64,
               diagnostics={'ADDITIONAL_SIGNAL_PASSED':1})
        return dict(FLAGS,schema=ROLE,requested_asof=DATE,state='NATIVE_JOINED_RESEARCH_ONLY',
                    result=r,research_shortlist_size=1)

    def test_single_trial_preserves_native_and_is_not_approval(self):
        h=self.fixture()
        original=copy.deepcopy(h)
        out=package(h)
        self.assertEqual(h,original)
        self.assertEqual(out['comparison']['native_top5_count'],1)
        self.assertEqual(out['comparison']['additional_trade_approved_count'],0)
        plan,=out['research_entry_plans']
        self.assertEqual((plan['entry_low'],plan['entry_high'],plan['structural_stop_close_rule']),
                         (102,103,100))
        self.assertEqual(plan['outside_band'],'PASS')
        self.assertEqual(plan['finance'],'PENDING_INDEPENDENT_ISSUER_REVIEW')
        self.assertFalse(plan['trade_approved'] or out['delivery_enabled'] or out['live_selection_changed'])

    def test_unofficial_or_missing_receipt_cannot_expose_entries(self):
        h=dict(FLAGS,schema=ROLE,requested_asof=DATE,state='HOLD_RESEARCH_INPUT',
               reason='REQUESTED_DATE_MISSING_NO_SUBSTITUTION')
        out=package(h)
        self.assertIsNone(out['comparison']['native_top5_count'])
        self.assertEqual(out['research_entry_plans'],[])
        self.assertFalse(out['trade_approved'])

    def test_rejects_altered_risk_and_duplicate_code(self):
        h=self.fixture()
        h['result']['rows'][1]['code']='000001'
        with self.assertRaisesRegex(ValueError,'DUPLICATE_OR_INVALID_COMPARISON_CODE'):
            package(h)
        h=self.fixture()
        h['result']['rows'][1]['research_plan']['entry_high']=106
        with self.assertRaisesRegex(ValueError,'REVIEW_BAND_DOES_NOT_MATCH_ASOF_OR_RISK_LIMIT'):
            package(h)

    def test_watch_frozen_support_never_enqueues_finance_or_entry(self):
        h=self.fixture()
        r=h['result']
        plan=r['rows'][1].pop('research_plan')
        r['rows']=r['rows'][:1]
        r['research_shortlist_size']=h['research_shortlist_size']=0
        r['research_watch_only']=[{'code':'000002','market':'KOSPI',
            'state':'WATCH_ONLY_NO_ENTRY_NO_FINANCE',
            'price_structure_reference':plan,'trade_approved':False}]
        v=package(h)
        self.assertEqual(v['comparison']['native_top5_count'],1)
        self.assertEqual(v['research_entry_plans'],[])
        self.assertEqual(v['review_state'],'NO_TECHNICALLY_ELIGIBLE_RESEARCH_ROWS')
        self.assertFalse(v['research_watch_only'][0]['trade_approved'])
        self.assertNotIn('entry_low',v['research_watch_only'][0])

    def test_optional_later_study_does_not_leak_plans_or_change_earlier_selection(self):
        v=package(self.fixture())
        v['research_watch_only']=[{'code':'000003','market':'KOSPI'}]
        old=copy.deepcopy(v)
        study=dict(FLAGS,schema='ULTIMATE_WATCH_FOLLOWUP_V1',origin=DATE,asof='20261203',
            verified_followup_sessions=1,awaiting_further_archives=True,
            rows=[{'code':'000003','market':'KOSPI','state':'NEW_PLAN','trade_approved':False,
                   'technical_plan':{'dummy_later_price':123}}])
        joined=join_archived_watch_study(v,study)
        self.assertEqual(v,old)
        self.assertEqual(joined['research_entry_plans'],v['research_entry_plans'])
        self.assertEqual(joined['later_watch_study']['rows'],[{'code':'000003','state':'NEW_PLAN',
            'consists_of_later_evidence':True,'used_in_origin_selection':False}])
        study['rows'][0]['code']='000004'
        with self.assertRaisesRegex(ValueError,'WATCH_STUDY_ORIGIN_CODES_DIVERGE'):
            join_archived_watch_study(v,study)

    def test_requires_native_and_rejects_misdated_later_section(self):
        with self.assertRaisesRegex(ValueError,'FOLLOWUP_REQUIRES_SAME_DATE_NATIVE_ARCHIVE'):
            evaluate(DATE,[],None,[('x','sha')])
        v=package(self.fixture())
        study=dict(FLAGS,schema='ULTIMATE_WATCH_FOLLOWUP_V1',origin='20261127',asof=DATE,
                   verified_followup_sessions=2,rows=[],awaiting_further_archives=True)
        with self.assertRaisesRegex(ValueError,'WATCH_STUDY_NOT_TIED_TO_VERIFIED_ORIGIN'):
            join_archived_watch_study(v,study)
