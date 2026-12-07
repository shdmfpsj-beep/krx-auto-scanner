from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd

import ml_multi_model_gate as probe
from ml_intelligence import FEATURES


class ModelGateTests(TestCase):
    def table(self):
        def row(day, code, rs, end, label):
            return dict.fromkeys(FEATURES, 1.0) | {
                'day': day, 'code': code, 'market': 'KOSPI', 'rs5': rs,
                'label_end_5': end, 'label_rapid5': label}
        return pd.DataFrame([
            row('20261116', '000002', .1, '20261123', 0.0),
            row('20261116', '000001', .2, '20261123', 1.0),
            row('20261127', '000004', .2, '20261204', 1.0),
            row('20261204', '000001', .3, '20261211', 1.0),
            row('20261204', '000002', .2, '20261211', 0.0),
            row('20261204', '000003', .4, '20261211', 1.0),
        ])

    def test_all_models_hold_identical_scored_universe_and_purged_train(self):
        received = {}
        class Fake:
            classes_ = [0.0, 1.0]
            def __init__(self, name):
                self.name = name
            def fit(self, tra, y):
                received[self.name] = (tra.copy(), y.copy())
            def predict_proba(self, cur):
                received[self.name] += (cur.copy(),)
                return np.array([[.3,.7],[.7,.3]])
        versions = dict.fromkeys(probe.PACKAGES, 'test')
        result = probe.compare(self.table(), '20261204', {'000001','000002'},
                               versions, make=Fake)
        self.assertEqual(result['common_scored'], 2)
        self.assertEqual(result['latest_training_label_end'], '20261123')
        self.assertEqual(result['training_rows'], 2)
        self.assertEqual(len(result['ranks_compared']), 6)
        for a, b in [('RF', 'LightGBM'), ('RF', 'XGBoost')]:
            for left, right in zip(received[a], received[b]):
                self.assertTrue(left.equals(right))
        self.assertTrue(all(list(vals[2].columns) == list(FEATURES)
                            for vals in received.values()))
        self.assertEqual(received['RF'][2].rs5.tolist(), [.3, .2])

    def test_short_or_incomplete_pool_does_not_score(self):
        backends = {'RF': 'test', 'LightGBM': None, 'XGBoost': None}
        def fail(_):
            raise AssertionError('must not fit an estimator')
        a = probe.compare(None, '20261204', {'000001'}, backends, make=fail)
        b = probe.compare(self.table(), '20261204', {'000001','000009'},
                          backends, make=fail)
        self.assertEqual(a['status'], 'INSUFFICIENT_ARCHIVED_COMMON_POOL')
        self.assertEqual(b['status'], 'INSUFFICIENT_SCORED_COMMON_POOL')
        self.assertEqual(a['ranks_compared'], b['ranks_compared'])
        self.assertFalse(a['ranks_compared'])

    def test_cpu_xgboost_distribution_is_recognized(self):
        def installed(package):
            if package in ('scikit-learn', 'xgboost-cpu'):
                return 'test'
            raise probe.PackageNotFoundError(package)
        with patch.object(probe, 'version', side_effect=installed):
            self.assertEqual(probe.backends(),
                             {'RF':'test', 'LightGBM':None, 'XGBoost':'test'})

    def test_missing_dependency_is_explicit(self):
        backends = dict.fromkeys(probe.PACKAGES, None)
        ans = probe.compare(self.table(), '20261204', {'000001','000002'}, backends)
        self.assertEqual(ans['status'], 'INSUFFICIENT_IMPLEMENTED_MODELS')
        self.assertEqual(ans['model_status']['LightGBM'], 'DEPENDENCY_MISSING')
        self.assertEqual(ans['model_status']['XGBoost'], 'DEPENDENCY_MISSING')
        self.assertFalse(ans['ranks_compared'])

    def test_archive_can_abstain_without_loading_or_training(self):
        with patch.object(probe, 'archive_gate', return_value=({'000001'}, 1)), \
             patch.object(probe, 'load_archives', side_effect=AssertionError('must not load')):
            a = probe.run('20261204', Path('unused'), 'test')
        self.assertEqual(a['native_top5'], 1)
        self.assertIsNone(a['common_scored'])
        self.assertFalse(a['operation_changed'])
