"""Frozen-model research check across earlier date blocks. Not an entry replay."""
import argparse
import json
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

from ml_intelligence import FEATURES, build, load_archives, original_volume, time_split

# Disjoint decision dates; 5-session outcome windows may overlap between blocks.
# No feature, hyperparameter, or threshold is selected using these outputs.
WINDOWS = (('20261109', '20261113'), ('20261116', '20261119'),
           ('20261120', '20261126'))


def compare_rankings(hold, scores, k=5):
    if len(hold) != len(scores) or k < 1:
        raise ValueError('INVALID_RANKING')
    selected = hold.assign(model=list(scores))
    results = []
    for day, rows in selected.groupby('day', sort=True):
        if rows.duplicated(['market', 'code']).any() or rows.label_rapid5.isna().any():
            raise ValueError('INVALID_EVAL_UNIVERSE')
        if len(rows) < k:
            raise ValueError('INSUFFICIENT_DAILY_COVERAGE')
        def hits(feature):
            return int(rows.sort_values([feature, 'market', 'code'],
                                        ascending=[False, True, True])
                       .head(k).label_rapid5.sum())
        results.append({'day': day, 'rows':len(rows), 'positive':int(rows.label_rapid5.sum()),
                        'rf':hits('model'), 'rs':hits('rs5')})
    return {'dates':results, 'per_date':k,
            'total_picks':len(results)*k,
            'rf_hits':sum(r['rf'] for r in results),
            'rs_hits':sum(r['rs'] for r in results)}


def run(table):
    out = []
    for start, end in WINDOWS:
        train, hold = time_split(table, start, end)
        model = make_pipeline(SimpleImputer(strategy='median', add_indicator=True),
                              RandomForestClassifier(n_estimators=48, max_depth=6,
                                min_samples_leaf=40, max_features='sqrt',
                                random_state=23, n_jobs=2))
        model.fit(train[list(FEATURES)], train.label_rapid5)
        pos = list(model.classes_).index(1.0)
        evidence = compare_rankings(hold, model.predict_proba(hold[list(FEATURES)])[:,pos])
        out.append({'train_days':int(train.day.nunique()), 'train_rows':len(train),
                    'last_training_label':train.label_end_5.max(),
                    'window':[start,end], **evidence})
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', nargs=2, required=True)
    args = parser.parse_args()
    src = Path(args.archive[0])
    frame, dates, _, _ = load_archives([(src, args.archive[1])])
    frame['qty'] = original_volume(src, frame)
    print(json.dumps(run(build(frame, dates)), ensure_ascii=False))
