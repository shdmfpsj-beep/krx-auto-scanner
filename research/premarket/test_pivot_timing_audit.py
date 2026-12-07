import unittest

from attention_context import SCHEMA
from pivot_timing_audit import (augment_sidecar, audit_band, audit_native_row, checked_pivots,
                                next_session_observation, previous_snapshot, resolve_support)
from scanner import Bar


class PivotTimingTest(unittest.TestCase):
    def setUp(self):
        self.days=['20261125','20261126','20261127','20261130']
        self.p={'id':'known','center':0,'known':1,'occurred':0,'confirmed':1,
                'recognized':1,'available_from':2,'occurred_date':self.days[0],
                'confirmed_date':self.days[1],'recognized_date':self.days[1],
                'usable_date':self.days[2],'usable_on_next_observed_session':False}

    def test_confirmed_pivot_usable_from_following_session_not_center(self):
        got=checked_pivots([self.p],self.days,self.days)['known']
        self.assertEqual(got['usable_date'],self.days[2])
        with self.assertRaisesRegex(ValueError,'PIVOT_AVAILABLE_DATE_MISMATCH'):
            checked_pivots([self.p|{'usable_date':self.days[0]}],self.days,self.days)

    def test_pivot_confirmed_on_snapshot_close_waits(self):
        p=self.p|{'usable_date':None,'usable_on_next_observed_session':True}
        self.assertEqual(checked_pivots([p],self.days[:2],self.days)['known']['usable_date'],self.days[2])
        with self.assertRaisesRegex(ValueError,'PIVOT_MUST_WAIT_NEXT_SESSION'):
            checked_pivots([self.p],self.days[:2],self.days)

    def test_support_cannot_use_later_pivot(self):
        p=checked_pivots([self.p],self.days,self.days)
        with self.assertRaisesRegex(ValueError,'SUPPORT_USES_FUTURE_EVIDENCE'):
            resolve_support({'known':0,'source_ids':['known']},p,self.days)
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_SUPPORT_SOURCE'):
            resolve_support({'known':1,'source_ids':['GUESS']},p,self.days)

    def test_math_bound_does_not_move_stops_or_make_new_band(self):
        exact=audit_band(971,1000,950)
        self.assertTrue(exact['whole_native_band_within_cap'])
        big=audit_band(971,1001,950)
        self.assertFalse(big['whole_native_band_within_cap'])
        self.assertTrue(big['band_intersects_5pct_cap'])
        self.assertEqual((big['entry_high'],big['fixed_stop']),(1001,950))

    def test_watch_without_geometry_does_not_get_a_broker_date(self):
        r=audit_native_row({'code':'000001','entry_status':'WATCH',
                           'geometry_validated':False},self.days[2],self.days,{})
        self.assertEqual(r['evidence'],'NO_ARCHIVED_VALID_GEOMETRY')
        self.assertIsNone(r['first_broker_eligible_date'])
        self.assertFalse(r['trade_approved_by_audit'])

    def test_loose_intraday_evidence_is_not_a_fill(self):
        p=audit_band(970,990,950)
        before=Bar(1000,1010,989,1000,100,0)
        self.assertEqual(next_session_observation(p,before,Bar(1000,1010,990,1000,100,0)),
                         'TOUCH_ONLY_NOT_A_FILL')
        self.assertEqual(next_session_observation(p,before,Bar(1000,1010,948,1000,100,0)),
                         'AMBIGUOUS_BAND_AND_STOP_SAME_DAY')
        self.assertEqual(next_session_observation(p,before,Bar(1000,1010,980,1000,100,0)),
                         'DAILY_BAR_INSIDE_OR_CROSSED_BAND_NOT_A_FILL')
        self.assertEqual(next_session_observation(p,before,Bar(1000,1010,980,1000,200,0)),
                         'DAY_NOT_COMPARABLE_OR_CORPORATE_ACTION')

    def test_gap_below_band_distinguishes_miss_touch_and_ambiguous_recovery(self):
        p=audit_band(970,990,950)
        before=Bar(1000,1010,989,1000,100,0)
        cases=(
            (Bar(960,969,952,965,100,-3.5),'PASS_BAND_NOT_REACHED'),
            (Bar(960,970,952,965,100,-3.5),'TOUCH_ONLY_NOT_A_FILL'),
            (Bar(960,980,952,970,100,-3.0),'AMBIGUOUS_OPEN_BELOW_BAND'),
            (Bar(960,970,948,965,100,-3.5),'AMBIGUOUS_OPEN_BELOW_BAND'),
            (Bar(950,970,945,965,100,-3.5),'PASS_OPEN_AT_OR_BELOW_STOP'),
        )
        for bar,want in cases:
            with self.subTest(bar=bar):
                self.assertEqual(next_session_observation(p,before,bar),want)

    def test_join_does_not_add_future_bar_or_create_an_unverified_price_band(self):
        h={'asof':'20261201','native_sha256':'abc','schema':SCHEMA,'order_enabled':False,
           'delivery_enabled':False,'selection_modified':False,'rows':[
           {'code':'000001','record_source':'ARCHIVED_NEXTGEN','archived_native_price_fields':
            {'entry_low':975,'entry_high':1000,'stop_ref':950}},
           {'code':'000002','record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE'}]}
        a={'schema':'NEXTGEN_PIVOT_TIMING_AUDIT_V1','snapshots':[{'asof':h['asof'],'archive_sha256':'abc',
           'rows':[{'code':'000001','risk_audit':audit_band(975,1000,950),
                    'subsequent_bar_observation_only':'PASS_BAND_NOT_REACHED'}]}]}
        out=augment_sidecar(h,a)
        self.assertNotIn('subsequent_bar_observation_only',out['rows'][0]['archived_structure_timing'])
        self.assertIsNone(out['rows'][1]['archived_structure_timing'])
        with self.assertRaisesRegex(ValueError,'ATTENTION_ASOF_OR_NATIVE_ARCHIVE_MISMATCH'):
            augment_sidecar(h|{'native_sha256':'different'},a)

    def test_earlier_event_is_not_evidence_of_earlier_archived_band(self):
        prev={'snapshot_asof':'20261130','evidence':'NO_ARCHIVED_VALID_GEOMETRY',
              'native_plan_diagnostics':{'reasons':['NO_CONFIRMED_R1']}}
        result=previous_snapshot({'code':'000001'},{'000001':[prev]})
        self.assertEqual(result['status'],'EARLIER_ROW_WITHOUT_VERIFIED_PRICE_BAND')
        self.assertEqual(result['native_reasons'],['NO_CONFIRMED_R1'])


if __name__=='__main__':
    unittest.main()
