"""Research-only CPU model comparison on one shared archived approval cohort."""
import argparse
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
from itertools import combinations
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from ml_common_gate import eligible
from ml_forward_freeze import partitions
from ml_intelligence import FEATURES, build, load_archives, original_volume
from research_replay import native_status
from scanner import digest_check, valid_day

MODELS = ('RF', 'LightGBM', 'XGBoost', 'RS5')
PACKAGES = {'RF': 'scikit-learn', 'LightGBM': 'lightgbm', 'XGBoost': 'xgboost'}


def backends():
    found = {}
    for name, package in PACKAGES.items():
        try:
            found[name] = version(package)
        except PackageNotFoundError:
            found[name] = None
    if found['XGBoost'] is None:
        try:
            found['XGBoost'] = version('xgboost-cpu')
        except PackageNotFoundError:
            pass
    return found


def make_model(name):
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline

    if name == 'RF':
        cls = import_module('sklearn.ensemble').RandomForestClassifier
        model = cls(n_estimators=48, max_depth=6, min_samples_leaf=40,
                    max_features='sqrt', random_state=23, n_jobs=2)
    elif name == 'LightGBM':
        cls = import_module('lightgbm').LGBMClassifier
        model = cls(n_estimators=48, max_depth=6, num_leaves=16,
                    min_child_samples=40, learning_rate=.05, random_state=23,
                    n_jobs=2, device_type='cpu', verbosity=-1, deterministic=True,
                    force_col_wise=True)
    elif name == 'XGBoost':
        cls = import_module('xgboost').XGBClassifier
        model = cls(n_estimators=48, max_depth=6, min_child_weight=10,
                    learning_rate=.05, tree_method='hist', random_state=23,
                    n_jobs=2, eval_metric='logloss')
    else:
        raise ValueError('UNKNOWN_RESEARCH_MODEL')
    return make_pipeline(SimpleImputer(strategy='median', add_indicator=True), model)


def archive_gate(path, digest, day):
    if not valid_day(day):
        raise ValueError('INVALID_COMPARISON_SESSION')
    digest_check(path, digest)
    state, count = native_status(path, day)
    with ZipFile(path) as z:
        dec, pool, dup = (json.loads(z.read(n)) for n in
                          ('candidate_decisions.json', 'qualified_chart_pool.json',
                           'duplicate_signal_audit.json'))
    if (dec.get('operational_status') != state or
            sum(row.get('top5') is True for row in dec['candidates']) != count):
        raise ValueError('NATIVE_COUNT_NOT_RECONCILED')
    return eligible(day, dec, pool, dup), count


def summary(day, policy, installed):
    return {'asof': day, 'role': 'RESEARCH_ONLY_NO_OUTCOME_OR_APPROVAL',
            'archived_policy_eligible': len(policy), 'common_scored': None,
            'operation_changed': False, 'trade_approved': False,
            'backends': installed, 'ranks_compared': []}


def compare(table, day, policy, installed, *, make=make_model):
    result = summary(day, policy, installed)
    if len(policy) < 2:
        return result | {'status': 'INSUFFICIENT_ARCHIVED_COMMON_POOL'}
    train, now = partitions(table, day)
    train = train.sort_values(['day', 'market', 'code'], kind='stable')
    now = now.loc[now.code.isin(policy) & np.isfinite(now.rs5)].sort_values(
        ['market', 'code'], kind='stable')
    result['common_scored'] = len(now)
    if len(now) < 2:
        return result | {'status': 'INSUFFICIENT_SCORED_COMMON_POOL'}
    orders = {}
    matrix = now[list(FEATURES)]
    details = {'RS5': 'FIXED_BASELINE'}
    for name in MODELS:
        if name == 'RS5':
            score = now.rs5.to_numpy()
        elif installed.get(name) is None:
            details[name] = 'DEPENDENCY_MISSING'
            continue
        else:
            try:
                model = make(name)
                model.fit(train[list(FEATURES)].copy(), train.label_rapid5.copy())
                pos = list(model.classes_).index(1.0)
                score = np.asarray(model.predict_proba(matrix.copy()))[:, pos]
            except (ImportError, OSError):
                details[name] = 'DEPENDENCY_UNUSABLE'
                continue
        if len(score) != len(now) or not np.isfinite(score).all():
            raise ValueError('MODEL_SCORE_INVALID_ON_COMMON_POOL')
        orders[name] = now.assign(_score=score).sort_values(
            ['_score', 'market', 'code'], ascending=[False, True, True]).code.tolist()
        details[name] = 'SCORED'
    pairs = [{'left': a, 'right': b, 'same_order': orders[a] == orders[b],
              'top5_overlap': len(set(orders[a][:5]) & set(orders[b][:5]))}
             for a, b in combinations(orders, 2)]
    return result | {
        'status': ('COMMON_POOL_ORDER_ONLY_NO_OUTCOME_CLAIM' if pairs else
                   'INSUFFICIENT_IMPLEMENTED_MODELS'), 'model_status': details,
        'ranks_compared': pairs, 'training_rows': len(train),
        'latest_training_label_end': train.label_end_5.max(),
    }


def run(day, path, digest):
    policy, native_count = archive_gate(path, digest, day)
    installed = backends()
    if len(policy) < 2:
        return summary(day, policy, installed) | {
            'status': 'INSUFFICIENT_ARCHIVED_COMMON_POOL', 'native_top5': native_count}
    df, days, _, _ = load_archives([(path, digest)])
    if day not in days:
        raise ValueError('REQUESTED_SESSION_MISSING_FROM_PRICE_ARCHIVE')
    point = df.loc[df.day.le(day)].copy()
    point['qty'] = original_volume(path, point)
    t = build(point, days[:days.index(day)+1])
    return compare(t, day, policy, installed) | {'native_top5': native_count}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', required=True, nargs=2, metavar=('ZIP', 'SHA256'))
    p.add_argument('--asof', required=True)
    args = p.parse_args()
    print(json.dumps(run(args.asof, Path(args.archive[0]), args.archive[1]), sort_keys=True))
