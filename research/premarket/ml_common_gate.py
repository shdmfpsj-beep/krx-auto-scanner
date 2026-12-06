"""Compare immutable ML/RS ranks on one common archived native approval pool."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from pivot_timing_audit import audit_band
from research_replay import native_status
from scanner import CODE, digest_check, valid_day


def index(rows):
    out={}
    for r in rows:
        code=r.get('code')
        if not isinstance(code,str) or not CODE.fullmatch(code) or code in out:
            raise ValueError('INVALID_NATIVE_SYMBOL_KEYS')
        out[code]=r
    return out


def eligible(day, decisions, pool, duplicates):
    if (decisions.get('asof')!=day or pool.get('asof')!=day or
            decisions.get('schema')!='C3_CANDIDATE_DECISIONS_V1' or
            pool.get('schema')!='C3_NEXTGEN_OPERATING_V2' or duplicates.get('sessions')!=20):
        raise ValueError('INVALID_NATIVE_EVIDENCE')
    ds, ps = index(decisions['candidates']), index(pool['candidates'])
    block=duplicates['blocked_codes']
    if not isinstance(block,list) or not all(isinstance(x,str) and CODE.fullmatch(x) for x in block):
        raise ValueError('INVALID_DUPLICATE_EVIDENCE')
    keep=set()
    for code,r in ds.items():
        if (code in block or r.get('approval_scope')!='REQUIRED' or
                r.get('financial_verdict')!='PASS' or
                r.get('technical_status') not in ('ENTRY_READY','NEAR_ENTRY') or
                r.get('financial_excludes_issuer') is not False or
                r.get('financial_blocks_execution') is not False):
            continue
        p=ps.get(code,{})
        keys=('entry_low','entry_high','stop_ref')
        if (p.get('geometry_validated') is not True or p.get('entry_status')!=r['technical_status'] or
                any(k not in p or p.get(k)!=r.get(k) for k in keys)):
            raise ValueError('NATIVE_GEOMETRY_NOT_RECONCILED')
        if audit_band(*(p[k] for k in keys))['whole_native_band_within_cap']:
            keep.add(code)
    return keep


def comparison(frozen, pool, top_k=5):
    if (frozen.get('use')!='PRIVATE_RESEARCH_ONLY' or frozen.get('labels_included') is not False
            or frozen.get('trade_approved') is not False or type(top_k) is not int or top_k<1):
        raise ValueError('NOT_A_RESEARCH_FREEZE')
    a,b=frozen['model_order'],frozen['rs_order']
    if (not isinstance(a,list) or not isinstance(b,list) or len(a)!=len(set(a))
            or len(b)!=len(set(b)) or set(a)!=set(b)):
        raise ValueError('UNEQUAL_SCORE_UNIVERSES')
    ra,rb=([c for c in rank if c in pool][:top_k] for rank in (a,b))
    return {'archived_policy_eligible':len(pool),'eligible_and_scored':len(set(a)&pool),
            'rf_ranked_count':len(ra),'rs_ranked_count':len(rb),'same_order':ra==rb,
            'status':'INSUFFICIENT_COMMON_POOL_FOR_RANK_COMPARISON' if len(set(a)&pool)<2 else
            'COMMON_POOL_ORDER_ONLY_NO_OUTCOME_CLAIM','date_matched':True,
            'regular_only_certified_by_audit':False,'no_new_approval':True}


def audit(path,sha,frozen,fingerprint):
    day=frozen.get('asof')
    if (not isinstance(day,str) or not valid_day(day) or frozen.get('archive_sha256')!=sha or
            hashlib.sha256(json.dumps(frozen,sort_keys=True).encode()).hexdigest()!=fingerprint):
        raise ValueError('RANK_AND_ARCHIVE_NOT_PINNED')
    digest_check(path,sha)
    status,count=native_status(path,day)
    with ZipFile(path) as z:
        dec,pool,dup=[json.loads(z.read(n)) for n in ('candidate_decisions.json',
                      'qualified_chart_pool.json','duplicate_signal_audit.json')]
    if dec.get('operational_status')!=status or sum(r.get('top5') is True for r in dec['candidates'])!=count:
        raise ValueError('NATIVE_COUNT_NOT_RECONCILED')
    return {'asof':day,'original_top5':count,**comparison(frozen,eligible(day,dec,pool,dup))}


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--archive',nargs=2,required=True)
    a.add_argument('--freeze',nargs=2,required=True)
    q=a.parse_args(); path,sha=q.archive; rank,fingerprint=q.freeze
    print(json.dumps(audit(Path(path),sha,json.loads(Path(rank).read_text()),fingerprint),sort_keys=True))
