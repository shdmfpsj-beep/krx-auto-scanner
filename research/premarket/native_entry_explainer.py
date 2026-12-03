#!/usr/bin/env python3
"""Explain archived NEXTGEN entry constraints without proposing a new plan."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
from zipfile import ZipFile

from attention_context import indexed, join_native
from attention_persistence import SCHEMA_PERSISTENCE
from pivot_timing_audit import audit_band, safe_integer
from research_replay import native_status, preserve_native
from scanner import CODE, digest_check, valid_day

SCHEMA='NEXTGEN_NATIVE_ENTRY_EXPLAINER_V1'
NATIVE='ARCHIVED_NEXTGEN'
TECHNICAL={
    'TOO_FAR_ABOVE':'ARCHIVED_OVEREXTENSION',
    'OUTSIDE_EXISTING_2PCT_NEAR_ENTRY_GATE':'ARCHIVED_NEAR_ENTRY_GATE_NOT_MET',
    'SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER':'ARCHIVED_SUPPORT_CLOSED_BELOW',
    'PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER':'ARCHIVED_PLAN_INVALIDATED',
    'NO_CONFIRMED_R1':'ARCHIVED_R1_UNCONFIRMED',
    'RESISTANCE_AT_OR_BELOW_ENTRY':'ARCHIVED_RESISTANCE_LIMITS_ENTRY',
    'EMPTY_EXECUTABLE_INTERSECTION':'ARCHIVED_NO_EXECUTABLE_BAND',
    'RECOVERY_PENDING':'ARCHIVED_RECOVERY_PENDING',
}


def kst(value):
    result=datetime.fromisoformat(value)
    if result.utcoffset()!=timedelta(hours=9):
        raise ValueError('KST_TIMESTAMP_REQUIRED')
    return result


def band_relation(close, lo, hi, stop):
    if close<=stop:
        return 'AT_OR_BELOW_ARCHIVED_STOP',lo-close
    if close<lo:
        return 'SNAPSHOT_CLOSE_BELOW_BAND',lo-close
    if close>hi:
        return 'SNAPSHOT_CLOSE_ABOVE_BAND_NO_CHASE',close-hi
    return 'SNAPSHOT_CLOSE_IN_BAND_NOT_FILL',0


def explain(row, duplicate, check_time):
    tags=[]
    if duplicate:
        tags.append('ARCHIVED_20_SESSION_DUPLICATE_BLOCK')
    if row['record_source']!=NATIVE:
        return {'tags':tags+['OBSERVATION_WITHOUT_NATIVE_ADMISSION'],'plan_detail':None}
    decision=row.get('archived_native_decision') or {}
    p=row.get('archived_native_price_fields') or {}
    evidence=row.get('archived_structure_timing') or {}
    verdict=decision.get('financial_verdict')
    if verdict!='PASS':
        tags.append('ARCHIVED_FINANCE_NOT_PASS_OR_UNVERIFIED')
    if decision.get('top5') is not True:
        tags.append('NOT_ARCHIVED_TOP5')
    tags.extend(label for reason,label in TECHNICAL.items() if reason in decision.get('reasons',()))
    if p.get('geometry_validated') is not True:
        return {'tags':tags+['NO_VERIFIED_NATIVE_ENTRY_BAND'],'plan_detail':None}
    expires=kst(p['entry_valid_until'])
    if check_time is not None and check_time>expires:
        tags.append('ARCHIVED_PLAN_EXPIRED_AT_REQUESTED_TIME')
    band=audit_band(p.get('entry_low'),p.get('entry_high'),p.get('stop_ref'))
    expected='VERIFIED_ARCHIVED_PLAN' if band['whole_native_band_within_cap'] else 'ARCHIVED_BAND_NOT_WITHIN_5_PCT_NO_CANDIDATE'
    if band!=evidence.get('risk_audit') or evidence.get('evidence')!=expected:
        raise ValueError('ARCHIVED_GEOMETRY_OR_RISK_AUDIT_MISMATCH')
    if not band['whole_native_band_within_cap']:
        tags.append('ARCHIVED_WHOLE_BAND_EXCEEDS_5PCT')
    close=safe_integer(row['close'])
    relation,gap=band_relation(close,band['entry_low'],band['entry_high'],band['fixed_stop'])
    tags.append(relation)
    # No prices or distances for rows not approved by the original archive.
    # Historical distance to the native band is never a live execution instruction.
    detail=None
    if (verdict=='PASS' and decision.get('top5') is True and not duplicate and
            band['whole_native_band_within_cap'] and len(tags)==1):
        detail={'distance_to_existing_band_pct_of_snapshot_close':round(100*gap/close,4),
                'planned_risk_pct_at_existing_upper':band['risk_pct_at_original_upper'],
                'realized_loss_cap_guaranteed':False}
    return {'tags':tags,'plan_detail':detail}


def run(native, native_sha, sidecar, sidecar_sha, plan_review_at=None):
    digest_check(native,native_sha)
    digest_check(sidecar,sidecar_sha)
    aside=json.loads(sidecar.read_text(encoding='utf-8'))
    asof=aside.get('asof')
    if (not isinstance(asof,str) or not valid_day(asof) or aside.get('native_sha256')!=native_sha or
            aside.get('persistence_context_schema')!=SCHEMA_PERSISTENCE or
            any(aside.get(k) is not False for k in ('order_enabled','delivery_enabled','selection_modified')) or
            aside.get('native_entry_explainer_schema') is not None):
        raise ValueError('NEEDS_PINNED_READ_ONLY_NATIVE_REPLAY')
    check_time=kst(plan_review_at) if plan_review_at is not None else None
    if check_time is not None and check_time.strftime('%Y%m%d')<asof:
        raise ValueError('EXPIRY_CHECK_CANNOT_PRECEDE_ARCHIVED_SESSION')
    status,count=native_status(native,asof)
    with ZipFile(native) as z:
        pool=json.loads(z.read('qualified_chart_pool.json'))
        decisions=json.loads(z.read('candidate_decisions.json'))
        dup=json.loads(z.read('duplicate_signal_audit.json'))
    if (pool.get('schema')!='C3_NEXTGEN_OPERATING_V2' or
            decisions.get('schema')!='C3_CANDIDATE_DECISIONS_V1' or
            decisions.get('operational_status')!=status):
        raise ValueError('NATIVE_DECISION_SCHEMA_OR_STATUS_MISMATCH')
    codes=dup.get('blocked_codes')
    if dup.get('sessions')!=20 or not isinstance(codes,list) or any(
            not isinstance(c,str) or not CODE.fullmatch(c) for c in codes) or len(set(codes))!=len(codes):
        raise ValueError('INVALID_NATIVE_DUPLICATE_EVIDENCE')
    rows=indexed(aside['rows'])
    source={code:(r['market'],r['close'],r['attention_context']) for code,r in rows.items()
            if r['record_source']==NATIVE}
    expected=indexed(join_native(asof,source,pool,decisions))
    if set(source)!=set(expected) or any(
            k not in rows[code] or rows[code][k]!=v
            for code,r in expected.items() for k,v in r.items()):
        raise ValueError('NATIVE_REPLAY_PRICE_OR_VERDICT_CHANGED')
    joined=[]
    tags=Counter()
    for code,row in rows.items():
        info=explain(row,code in codes,check_time)
        tags.update(info['tags'])
        joined.append(row|{'native_entry_explainer':info})
    preserve_native(aside['rows'],joined,count)
    digest_check(native,native_sha)
    digest_check(sidecar,sidecar_sha)
    return aside|{'rows':joined,'native_entry_explainer_schema':SCHEMA,
                  'native_entry_explainer_summary':{'asof':asof,'archived_status':status,
                    'archived_top5':count,'archived_duplicate_blocks':len(codes),
                    'expiry_review_at_kst':plan_review_at,'counts':dict(tags)}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('native','sidecar','out'):
        parser.add_argument('--'+n,type=Path,required=True)
    for n in ('native-sha','sidecar-sha'):
        parser.add_argument('--'+n,required=True)
    parser.add_argument('--plan-review-at',help='Optional explicit KST expiry comparison; no new market data')
    a=parser.parse_args()
    report=run(a.native,a.native_sha,a.sidecar,a.sidecar_sha,a.plan_review_at)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
