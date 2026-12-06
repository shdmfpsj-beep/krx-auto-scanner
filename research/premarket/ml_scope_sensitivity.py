"""Price-structure comparison that does not interpret aggregate activity as regular-only."""
import argparse
import json
from pathlib import Path

from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

from ml_intelligence import FEATURES, build, load_archives, original_volume, time_split
from ml_regime_check import compare_rankings

ACTIVITY_FIELDS=frozenset(('market_turn_share','turn_to_prior20','close_above_paid',
                           'vwap_move3','qty_to_prior20'))
WINDOWS=(('20261102','20261113'),('20261116','20261119'),('20261120','20261127'))


def features(include_aggregate):
    if type(include_aggregate) is not bool or not ACTIVITY_FIELDS.issubset(FEATURES):
        raise ValueError('INVALID_ACTIVITY_FEATURE_CONFIGURATION')
    return tuple(k for k in FEATURES if include_aggregate or k not in ACTIVITY_FIELDS)


def run(table):
    out=[]
    for start,end in WINDOWS:
        train,hold=time_split(table,start,end)
        block={'start':start,'end':end,'latest_training_outcome':train.label_end_5.max()}
        for label,use_activity in (('all_fields',True),('without_aggregate_activity',False)):
            keys=list(features(use_activity))
            model=make_pipeline(SimpleImputer(strategy='median',add_indicator=True),
                RandomForestClassifier(n_estimators=48,max_depth=6,min_samples_leaf=40,max_features='sqrt',
                                       random_state=23,n_jobs=2))
            model.fit(train[keys],train.label_rapid5)
            pos=list(model.classes_).index(1.0)
            x=compare_rankings(hold,model.predict_proba(hold[keys])[:,pos])
            block[label]={'hits':x['rf_hits'],'observations':x['total_picks']}
            block['relative_strength_hits']=x['rs_hits']
        out.append(block)
    return {'mode':'RESEARCH_ONLY_SCOPE_SENSITIVITY','outcomes':out,
            'aggregate_turnover_retained_in_shared_liquidity_universe':True,
            'price_scope_certified_by_this_test':False,'trade_approved':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',nargs=2,required=True)
    args=parser.parse_args()
    src,sha=args.archive
    f,days,_,_=load_archives([(Path(src),sha)])
    f['qty']=original_volume(Path(src),f)
    print(json.dumps(run(build(f,days)),sort_keys=True))
