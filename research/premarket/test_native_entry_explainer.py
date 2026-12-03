from unittest import TestCase

from native_entry_explainer import explain, band_relation, kst
from pivot_timing_audit import audit_band


class NativeEntryExplainerTests(TestCase):
    def row(self, lo=100, hi=104, stop=99, close=105):
        b=audit_band(lo,hi,stop)
        return {'record_source':'ARCHIVED_NEXTGEN','close':close,
                'archived_native_decision':{'financial_verdict':'PASS','top5':True,'reasons':[]},
                'archived_native_price_fields':{'geometry_validated':True,'entry_low':lo,
                    'entry_high':hi,'stop_ref':stop,'entry_valid_until':'2026-12-02T15:30:00+09:00'},
                'archived_structure_timing':{'risk_audit':b,'evidence':'VERIFIED_ARCHIVED_PLAN'
                    if b['whole_native_band_within_cap'] else 'ARCHIVED_BAND_NOT_WITHIN_5_PCT_NO_CANDIDATE'}}

    def test_band_nearness_is_different_from_planned_risk(self):
        r=self.row()
        x=explain(r,False,None)
        self.assertEqual(x['tags'],['SNAPSHOT_CLOSE_ABOVE_BAND_NO_CHASE'])
        self.assertAlmostEqual(x['plan_detail']['distance_to_existing_band_pct_of_snapshot_close'],.9524)
        self.assertAlmostEqual(x['plan_detail']['planned_risk_pct_at_existing_upper'],4.8077)
        self.assertFalse(x['plan_detail']['realized_loss_cap_guaranteed'])
        self.assertEqual(band_relation(101,102,104,99),('SNAPSHOT_CLOSE_BELOW_BAND',1))
        self.assertEqual(band_relation(99,102,104,99),('AT_OR_BELOW_ARCHIVED_STOP',3))
        self.assertEqual(band_relation(104,102,104,99),('SNAPSHOT_CLOSE_IN_BAND_NOT_FILL',0))

    def test_whole_band_not_rounded_into_five_percent(self):
        r=self.row(lo=100,hi=110,stop=95)
        x=explain(r,False,None)
        self.assertIn('ARCHIVED_WHOLE_BAND_EXCEEDS_5PCT',x['tags'])
        self.assertIsNone(x['plan_detail'])
        r=self.row(lo=98,hi=100,stop=95)
        self.assertEqual(explain(r,False,None)['plan_detail']['planned_risk_pct_at_existing_upper'],5)

    def test_finance_duplicate_watch_and_invalidated_never_expose_distance(self):
        for decision,blocked,tag in [
            ({'financial_verdict':'REVIEW_REQUIRED'},False,'ARCHIVED_FINANCE_NOT_PASS_OR_UNVERIFIED'),
            ({'top5':False},False,'NOT_ARCHIVED_TOP5'),
            ({},True,'ARCHIVED_20_SESSION_DUPLICATE_BLOCK'),
            ({'reasons':['SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER']},False,'ARCHIVED_SUPPORT_CLOSED_BELOW')]:
            r=self.row()
            r['archived_native_decision'].update(decision)
            x=explain(r,blocked,None)
            self.assertIn(tag,x['tags'])
            self.assertIsNone(x['plan_detail'])
        obs=explain({'record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE'},True,None)
        self.assertIn('ARCHIVED_20_SESSION_DUPLICATE_BLOCK',obs['tags'])
        self.assertIsNone(obs['plan_detail'])

    def test_expiry_boundary_requires_valid_native_plan_and_explicit_clock(self):
        r=self.row()
        self.assertIsNotNone(explain(r,False,kst('2026-12-02T15:30:00+09:00'))['plan_detail'])
        now=kst('2026-12-02T15:30:01+09:00')
        x=explain(r,False,now)
        self.assertIn('ARCHIVED_PLAN_EXPIRED_AT_REQUESTED_TIME',x['tags'])
        self.assertIsNone(x['plan_detail'])
        r['archived_native_price_fields']['geometry_validated']=False
        self.assertNotIn('ARCHIVED_PLAN_EXPIRED_AT_REQUESTED_TIME',explain(r,False,now)['tags'])
        with self.assertRaisesRegex(ValueError,'KST'):
            kst('2026-12-02T15:30:01+00:00')

    def test_rejects_substituted_stop_or_unverified_audit(self):
        r=self.row()
        r['archived_native_price_fields']['stop_ref']=98
        with self.assertRaisesRegex(ValueError,'MISMATCH'):
            explain(r,False,None)
