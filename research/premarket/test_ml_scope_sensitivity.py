from unittest import TestCase
from ml_scope_sensitivity import ACTIVITY_FIELDS, FEATURES, WINDOWS, features


class ScopeStudyTest(TestCase):
    def test_drop_all_five_aggregate_fields_without_changing_feature_order(self):
        keys=features(False)
        self.assertEqual(len(keys),8)
        self.assertEqual(tuple(k for k in FEATURES if k not in ACTIVITY_FIELDS),keys)
        self.assertTrue(ACTIVITY_FIELDS.isdisjoint(keys))
        self.assertEqual(features(True),FEATURES)

    def test_bands_are_chronological_and_nonoverlapping(self):
        self.assertTrue(all(a<=b for a,b in WINDOWS))
        self.assertTrue(all(u[1]<v[0] for u,v in zip(WINDOWS,WINDOWS[1:])))

    def test_config_is_explicit(self):
        with self.assertRaisesRegex(ValueError,'CONFIGURATION'):
            features('false')
