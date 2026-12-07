"""Single frozen November CPU benchmark. No approvals, names or trade claims."""
import argparse
from pathlib import Path
import json
import numpy as np

from ml_intelligence import build, original_volume, FEATURES
from ml_multi_model_gate import backends, make_model, MODELS
from scanner import features, load_archives, make_plan, comparable

START, END = '20261102', '20261130'


def benchmark(source, digest):
    raw, days, bars, _ = load_archives([(source,digest)])
    raw['qty'] = original_volume(source,raw)
    t = build(raw,days)
    trade_days = [d for d in days if START<=d<=END]
    labels = t.set_index(['day','market','code']).label_rapid5
    technical = { (r.day,r.market,r.code): plan
        for r in features(raw,days).itertuples(index=False)
        if r.day<=END and (plan:=make_plan(r)) is not None}
    t = t.loc[[k in technical for k in
                t[['day','market','code']].itertuples(index=False,name=None)]].copy()
    t = t.loc[np.isfinite(t.rs5)].sort_values(['day','market','code'],kind='stable')
    train = t.loc[t.day.lt(START) & t.label_end_5.lt(START) & t.label_rapid5.notna()]
    eval_rows = t.loc[t.day.between(START,END),['day','market','code',*FEATURES]]
    assert train.label_rapid5.nunique()==2 and not eval_rows.empty
    assert train.label_end_5.max()<min(trade_days)
    assert not any(k.startswith('label') for k in eval_rows)
    result={'role':'PRE_APPROVAL_PRICE_DIAGNOSTIC_NO_PRODUCTION_OR_FILL',
            'sha256':digest,'packages':backends(),'market_sessions':len(trade_days),
            'same_technical_cohort':len(eval_rows),'training_rows':len(train),
            'training_last_feature_date':train.day.max(),
            'training_last_label_end':train.label_end_5.max(),
            'benchmark_window':[START,END],'models':{}}

    for name in MODELS:
        if name=='RS5':
            s=eval_rows.rs5.to_numpy()
        else:
            model=make_model(name)
            model.fit(train[list(FEATURES)].copy(),train.label_rapid5.copy())
            s=np.asarray(model.predict_proba(eval_rows[list(FEATURES)].copy()))[
                :,list(model.classes_).index(1.0)]
        assert np.isfinite(s).all()
        picks=eval_rows.assign(score=s).sort_values(['day','score','market','code'],
                                            ascending=[True,False,True,True]).groupby('day').head(5)
        known=hit=inside=inside_hit=unobservable=0
        for d,m,c in picks[['day','market','code']].itertuples(index=False,name=None):
            y=labels.at[(d,m,c)]
            if not np.isnan(y): known+=1; hit+=int(y)
            plan=technical[(d,m,c)]
            there=bars.get((days[days.index(d)+1],c))
            now=bars[d,c]
            if there is None or not comparable(now,there): unobservable+=1
            elif plan.low<=there.o<=plan.high and there.l>plan.stop:
                inside+=1
                inside_hit+=int(y==1)
        result['models'][name]={'slots':len(picks),'rapid5_evaluable':known,
          'rapid5_hit':hit,'rapid5_censored':len(picks)-known,
          'next_bar_open_in_band_and_low_above_stop_proxy_only':inside,
          'proxy_and_rapid5_hit':inside_hit,'next_bar_unobservable':unobservable}
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--sha256',required=True)
    a=p.parse_args()
    print(json.dumps(benchmark(a.archive,a.sha256),sort_keys=True))
