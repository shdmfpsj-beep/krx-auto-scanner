from unittest import TestCase
from unittest.mock import patch

from early_attention import enrich, shape, shadow_gate
from attention_persistence import SCHEMA_PERSISTENCE


class EarlyAttentionTests(TestCase):
    def setup_shape(self, tail=(1.0,1.12,1.3), final=100):
        return shape([1]*20+list(tail),[100]*22+[final],[104]*20+[101]*3,[96]*20+[99]*3)

    def test_detects_moderate_sequential_pickup_with_price_contained(self):
        self.assertTrue(self.setup_shape()['observed'])

    def test_single_shock_and_price_chase_are_distinct(self):
        self.assertFalse(self.setup_shape(tail=(.9,1,3))['observed'])
        self.assertFalse(self.setup_shape(final=105)['observed'])
        self.assertFalse(self.setup_shape(tail=(1.8,1.16,1.4))['observed'])

    def test_financial_and_native_approval_are_not_relaxed(self):
        row={'record_source':'ARCHIVED_NEXTGEN','close':100,
             'archived_native_decision':{'status':'NEAR_ENTRY','top5':True,'financial_verdict':'REVIEW_REQUIRED'}}
        self.assertIn('FINANCE_NOT_PASS',shadow_gate(row))
        row['archived_native_decision'].update(financial_verdict='PASS',top5=False)
        self.assertIn('NOT_CURRENT_NATIVE_TOP5',shadow_gate(row))
        self.assertIn('NO_NATIVE_ADMISSION',shadow_gate({'record_source':'OBSERVATION_ONLY'}))

    def test_only_existing_verified_band_and_no_chase(self):
        row={'record_source':'ARCHIVED_NEXTGEN','close':100,
             'archived_native_decision':{'status':'NEAR_ENTRY','top5':True,'financial_verdict':'PASS'},
             'archived_native_price_fields':{'entry_low':99,'entry_high':101,'stop_ref':98}}
        self.assertIn('NO_VERIFIED_NATIVE',shadow_gate(row))
        with patch('early_attention.structure_guard',return_value='VERIFIED_NATIVE_BAND_UNCHANGED_NOT_ADMISSION'):
            self.assertIn('NOT_FILL',shadow_gate(row))
            self.assertIn('NOT_YET_REACHED',shadow_gate(row|{'close':98}))
            self.assertIn('ABOVE_NATIVE_BAND',shadow_gate(row|{'close':102}))

    def test_overlay_changes_no_original_values_or_symbol_set(self):
        r={'code':'000001','record_source':'ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE',
           'market':'KOSPI','close':100}
        s={'persistence_context_schema':SCHEMA_PERSISTENCE,'delivery_enabled':False,
           'order_enabled':False,'selection_modified':False,'inputs':[],'rows':[r]}
        out=enrich(s,[],{'000001':('KOSPI',100,{'observed':True}),
                         '000002':('KOSPI',100,{'observed':True})})
        self.assertEqual([{k:v for k,v in x.items() if k in r} for x in out['rows']],[r])
        self.assertEqual(out['early_attention_research_counts']['outside_existing_sidecar'],1)
        with self.assertRaisesRegex(ValueError,'IDENTITY_MISMATCH'):
            enrich(s,[],{'000001':('KOSDAQ',100,{'observed':True})})
