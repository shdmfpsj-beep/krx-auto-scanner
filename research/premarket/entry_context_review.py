#!/usr/bin/env python3
"""Default-off, standalone NEXTGEN presentation contract review. Standard library only."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re

SCHEMA='NEXTGEN_ENTRY_CONTEXT_REVIEW_ONLY_V1'
SOURCES=(
    ('qualified_chart_pool.json','C3_NEXTGEN_OPERATING_V2'),
    ('financial_selection_research.json','C3_TOP5_FINANCE_FIRST_CONDITIONAL_SIGNAL_V3'),
    ('candidate_decisions.json','C3_CANDIDATE_DECISIONS_V1'),
    ('all_candidate_report/manifest.json','C3_ALL_CANDIDATES_V2'),
)
ALLOWED_OUTPUT=re.compile(r'research-entry-context-[a-z0-9][a-z0-9-]{0,52}\.json')
CODE=re.compile(r'[0-9]{6}')
LEVELS=('entry_low','entry_high','stop_ref')
PRIVATE_DIRS={'output','.github','all_candidate_report','production','watch5','review_unverified'}


def index(rows):
    out={}
    for r in rows:
        code=r.get('code')
        if not isinstance(code,str) or not CODE.fullmatch(code) or code in out:
            raise ValueError('DUPLICATE_OR_INVALID_CANDIDATE_CODE')
        out[code]=r
    return out


def price(value):
    if type(value) not in (int,float) or not (0<value<10**13) or int(value)!=value:
        raise ValueError('NON_POSITIVE_OR_NON_INTEGRAL_ARCHIVED_PRICE')
    return int(value)


def band_relation(close, lo, hi, stop):
    if close<=stop:
        return 'AT_OR_BELOW_ARCHIVED_STOP',lo-close
    if close<lo:
        return 'SNAPSHOT_CLOSE_BELOW_BAND',lo-close
    if close>hi:
        return 'SNAPSHOT_CLOSE_ABOVE_BAND_NO_CHASE',close-hi
    return 'SNAPSHOT_CLOSE_IN_BAND_NOT_FILL',0


def check_plan(pool, selected, decision, rendered, asof, expiry):
    if (decision.get('financial_verdict')!='PASS' or rendered.get('financial_verdict')!='PASS' or
            pool.get('geometry_validated') is not True or rendered.get('geometry_validated') is not True):
        raise ValueError('APPROVED_FINANCE_OR_GEOMETRY_MISMATCH')
    if rendered.get('status') not in ('ENTRY_READY','NEAR_ENTRY') or any(s!=rendered['status'] for s in (
            pool.get('entry_status'),selected.get('technical_status'),decision.get('status'))):
        raise ValueError('ARCHIVED_ENTRY_STATUS_MISMATCH')
    if any(v!=pool.get('name') for v in (selected.get('name'),decision.get('name'),rendered.get('name'))):
        raise ValueError('ARCHIVED_CANDIDATE_NAME_MISMATCH')
    if not isinstance(expiry,str) or any(
            r.get('entry_valid_until')!=expiry for r in (pool,selected,rendered)):
        raise ValueError('ARCHIVED_VALIDITY_MISMATCH')
    expires=datetime.fromisoformat(expiry)
    if expires.utcoffset()!=timedelta(hours=9) or expires.strftime('%Y%m%d')<=asof:
        raise ValueError('ARCHIVED_VALIDITY_NOT_NEXT_OR_LATER_KST')
    lo,hi,stop=(price(pool.get(k)) for k in LEVELS)
    if not stop<lo<=hi or 100*(hi-stop)>5*hi:
        raise ValueError('ARCHIVED_FIXED_STOP_BAND_EXCEEDS_CAP')
    if any(tuple(price(r.get(k)) for k in LEVELS)!=(lo,hi,stop) for r in (selected,decision,rendered)):
        raise ValueError('ARCHIVED_BAND_CHANGED')
    plan=pool.get('original_plan') or {}
    keys=('initial_entry_low','initial_entry_high','initial_structural_stop')
    if (not pool.get('plan_id') or pool['plan_id']!=selected.get('plan_id') or
            pool['plan_id']!=rendered.get('plan_id') or plan!=selected.get('original_plan') or
            plan.get('code')!=pool['code'] or plan.get('first_selected_date')!=asof or
            tuple(price(plan.get(k)) for k in keys)!=(lo,hi,stop)):
        raise ValueError('ORIGINAL_PLAN_EVIDENCE_MISMATCH')
    close=price(pool.get('close'))
    bars=pool.get('bars') or []
    if len(bars)!=60 or bars[-1].get('date')!=asof or any(price(x)!=close for x in (
            bars[-1].get('close'),selected.get('asof_close'),rendered.get('asof_close'))):
        raise ValueError('ARCHIVED_SNAPSHOT_CLOSE_CHANGED')
    tag,gap=band_relation(close,lo,hi,stop)
    return {'observation':tag,'gap_pct_of_snapshot_close':round(100*gap/close,4),
            'planned_risk_pct_at_archived_upper':round(100*(hi-stop)/hi,4),
            'intraday_fill_confirmed':False,'realized_loss_limit_guaranteed':False}


def annotate(pool,selection,decisions,manifest):
    inputs=(pool,selection,decisions,manifest)
    asof=pool.get('asof')
    if not isinstance(asof,str) or datetime.strptime(asof,'%Y%m%d').strftime('%Y%m%d')!=asof:
        raise ValueError('INVALID_ARCHIVED_SNAPSHOT_DATE')
    if any(d.get('schema')!=s or d.get('asof')!=asof for d,(_,s) in zip(inputs,SOURCES)):
        raise ValueError('INPUT_SCHEMA_OR_ASOF_MISMATCH')
    status=selection.get('operational_status')
    if status!=decisions.get('operational_status') or status not in ('CASH_NO_ELIGIBLE','TOP5_READY'):
        raise ValueError('NO_APPROVED_SOURCE_STATUS')
    native,chosen,verdicts,cards=(index(d[k]) for d,k in (
        (pool,'candidates'),(selection,'selected'),(decisions,'candidates'),(manifest,'candidates')))
    if native.keys()!=cards.keys() or native.keys()!=verdicts.keys():
        raise ValueError('ARCHIVED_CANDIDATE_SET_MISMATCH')
    if (list(chosen)!=manifest.get('selected_codes') or len(chosen)>5 or
            bool(chosen)!=(status=='TOP5_READY') or not chosen.keys()<=native.keys() or
            any({k for k,r in g.items() if r.get('top5') is True}!=set(chosen) for g in (verdicts,cards))):
        raise ValueError('ARCHIVED_TOP5_MEMBERSHIP_MISMATCH')
    expiry=pool.get('entry_valid_until')
    if manifest.get('entry_valid_until')!=expiry:
        raise ValueError('MANIFEST_VALIDITY_MISMATCH')
    out={code:check_plan(native[code],chosen[code],verdicts[code],cards[code],asof,expiry)
         for code in chosen}
    return {'schema':SCHEMA,'asof':asof,'source_operational_status':status,
            'trade_approved':False,'selection_modified':False,'delivery_enabled':False,
            'explanation_by_existing_code':out}


def run(*,enabled=False,root=None,out=None):
    if not enabled:
        return {'schema':SCHEMA,'state':'DISABLED_NO_IO'}
    if root is None or out is None or not ALLOWED_OUTPUT.fullmatch(out.name):
        raise ValueError('ISOLATED_RESEARCH_OUTPUT_REQUIRED')
    parent=out.parent.resolve(strict=True)
    root=root.resolve(strict=True)
    if parent==root or root in parent.parents or any(k.lower() in PRIVATE_DIRS for k in parent.parts):
        raise ValueError('OUTPUT_MUST_BE_OUTSIDE_SOURCE_AND_OPERATIONS')
    out=parent/out.name
    if out.exists() or out.is_symlink():
        raise FileExistsError('WILL_NOT_OVERWRITE_RESEARCH_OUTPUT')
    paths=[root/p for p,_ in SOURCES]
    raw=[p.read_bytes() for p in paths]
    result=annotate(*(json.loads(b) for b in raw))
    if any(p.read_bytes()!=b for p,b in zip(paths,raw)):
        raise ValueError('SOURCE_CHANGED_DURING_REVIEW')
    payload=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    with out.open('x',encoding='utf-8') as f:
        f.write(payload)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--enable-review',action='store_true')
    p.add_argument('--root',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    print(json.dumps(run(enabled=a.enable_review,root=a.root,out=a.out),ensure_ascii=False))


if __name__=='__main__':
    main()
