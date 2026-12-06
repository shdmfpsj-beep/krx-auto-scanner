"""Freeze an unlabeled research ranking before evaluating future prices."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

from ml_intelligence import FEATURES, build, load_archives, original_volume
from research_replay import native_status
from scanner import valid_day


def partitions(table, asof):
    if not valid_day(asof) or table.duplicated(['day','code']).any():
        raise ValueError('INVALID_POINT_IN_TIME_RANKING_INPUT')
    train=table.loc[table.day.lt(asof) & table.label_end_5.lt(asof) &
                    table.label_rapid5.notna()]
    current=table.loc[table.day.eq(asof),['market','code',*FEATURES]]
    if train.empty or train.label_rapid5.nunique()!=2 or current.empty:
        raise ValueError('INSUFFICIENT_TRAINING_OR_UNOBSERVED_SESSION')
    return train,current


def scores(train,current):
    model=make_pipeline(SimpleImputer(strategy='median',add_indicator=True),
                        RandomForestClassifier(n_estimators=48,max_depth=6,min_samples_leaf=40,
                            max_features='sqrt',random_state=23,n_jobs=2))
    model.fit(train[list(FEATURES)],train.label_rapid5)
    pos=list(model.classes_).index(1.0)
    ranks=current.assign(rf=model.predict_proba(current[list(FEATURES)])[:,pos])
    def order(key):
        return ranks.sort_values([key,'market','code'],ascending=[False,True,True]).code.tolist()
    return order('rf'),order('rs5')


def native_overlap(path,day):
    status,count=native_status(path,day)
    with ZipFile(path) as z:
        d=json.loads(z.read('candidate_decisions.json'))
    if d.get('asof')!=day or d.get('operational_status')!=status:
        raise ValueError('NATIVE_CUTOFF_MISMATCH')
    top={r['code'] for r in d['candidates'] if r.get('top5') is True
         and r.get('financial_verdict')=='PASS'}
    if len(top)!=count:
        raise ValueError('NATIVE_APPROVAL_COUNT_MISMATCH')
    return top


def document(table,day,path,archive_sha,top_k=5):
    train,current=partitions(table,day)
    a,b=scores(train,current)
    top=native_overlap(path,day)
    # Preserve the complete frozen ordering privately. The summary has no codes.
    record={'asof':day,'archive_sha256':archive_sha,'model_order':a,'rs_order':b,
            'latest_training_outcome':train.label_end_5.max(),
            'trade_approved':False,'use':'PRIVATE_RESEARCH_ONLY','labels_included':False}
    fingerprint=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
    summary={'asof':day,'training_rows':len(train),'latest_training_outcome':train.label_end_5.max(),
             'scored_rows':len(current),'native_top5':len(top),'native_top5_scored':len(top&set(a)),
             'RF_overlap_native':len(top&set(a[:top_k])),'RS_overlap_native':len(top&set(b[:top_k])),
             'same_codes_top5':len(set(a[:top_k])&set(b[:top_k])),
             'outcomes_evaluated':False,'rank_fingerprint':fingerprint,'not_candidate_approval':True}
    return record,summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--out',type=Path,required=True)
    q=p.parse_args()
    path,digest=Path(q.archive[0]),q.archive[1]
    frame,days,_,_=load_archives([(path,digest)])
    if q.asof not in days:
        raise ValueError('REQUESTED_DATE_MISSING')
    # Restrict source before feature construction; no later rows even in memory passed to build.
    frame=frame.loc[frame.day.le(q.asof)].copy()
    frame['qty']=original_volume(path,frame)
    record,summary=document(build(frame,days[:days.index(q.asof)+1]),q.asof,path,digest)
    with q.out.open('x') as f:
        json.dump(record,f,sort_keys=True)
    print(json.dumps(summary,sort_keys=True))
