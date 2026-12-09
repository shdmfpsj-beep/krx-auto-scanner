"""Pin an offline mobile research release to its exact report and archived market input."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from evidence_pin import verify_native_evidence
from issuer_business_context import attach_pump_business
from scanner import CODE
from swing_core_finance import indexed, read
from ultimate_reality import followup, mobile, native_input, observation_rows, quote_snapshot


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(report, asof, sha):
    if (report.get('asof') != asof or report.get('source_sha256') != sha
            or report.get('phase') != 'OFFLINE_RESEARCH_ONLY'
            or any(report.get(k) is not False for k in ('trade_approved','live_delivery'))):
        raise ValueError('WRONG_DATE_INPUT_OR_RESEARCH_POLICY')
    groups={k:report[k] for k in ('top','watch','review')}
    codes=set()
    for name,rows in groups.items():
        if not isinstance(rows,list):
            raise ValueError('BAD_RESEARCH_BUCKET')
        for r in rows:
            if (not isinstance(r.get('code'),str) or not CODE.fullmatch(r['code'])
                    or r['code'] in codes or r.get('trade_approved') is not False):
                raise ValueError('UNSAFE_OR_DUPLICATE_MOBILE_ROW')
            codes.add(r['code'])
            if name=='top':
                if r.get('tier') not in ('TOP A','TOP B') or r.get('core_state')!='CORE_PASS' or r.get('legacy_observation_only'):
                    raise ValueError('TOP_REQUIRES_TIER_AND_CORE_PROOF')
                lo,hi=r['band']; stop=r['stop']
                if (not all(type(x) is int for x in (lo,hi,stop)) or not 0<stop<lo<=hi
                        or 20*(hi-stop)>hi):
                    raise ValueError('UNSAFE_TOP_PRICE_BAND')
    if 'candidate_disposition' in report:
        traced={}
        for row in report['candidate_disposition']:
            code=row.get('code'); bucket=row.get('bucket')
            if (not isinstance(code,str) or not CODE.fullmatch(code) or code in traced
                    or bucket not in ('TOP','WATCH','REVIEW','REJECTED')
                    or row.get('trade_approved') is not False
                    or (bucket=='REJECTED' and not row.get('reasons'))):
                raise ValueError('INVALID_CANDIDATE_DISPOSITION')
            traced[code]=bucket
        if (len(traced)!=report['market_scanned'] or any(
                {c for c,v in traced.items() if v==name.upper()}!={r['code'] for r in rows}
                for name,rows in groups.items())):
            raise ValueError('CANDIDATE_DISPOSITION_TOTAL_MISMATCH')
    top=groups['top']; review=groups['review']
    d='RESEARCH_TOP' if top else 'REVIEW_DATA_PENDING' if review else 'CASH_NO_ELIGIBLE'
    if (len(top)>5 or report.get('decision')!=d
            or any(report.get('data_scope',{}).get(k) is not True for k in
                   ('regular_session_certified','corporate_actions_certified')) and top):
        raise ValueError('AMBIGUOUS_DECISION_OR_SCOPE')
    if d=='CASH_NO_ELIGIBLE' and report.get('data_scope',{}).get('price_archive')!='EXACT_OFFICIAL_DAILY':
        raise ValueError('MISSING_SOURCE_CANNOT_RELEASE_AS_CASH')
    for r in report.get('followup',{}).get('rows',[]):
        if 'fill' not in r or r['fill'] is not None or r.get('entry_executed') is not None:
            raise ValueError('FOLLOWUP_NOT_READ_ONLY')
    return {k:len(v) for k,v in groups.items()}


def verify_issuer_context(report, snapshots=None):
    key = 'issuer_product_sales_context'
    claimed = report.get(key)
    if snapshots is None:
        if key in report:
            raise ValueError('ISSUER_CONTEXT_REQUIRES_DART_SNAPSHOTS')
        return False
    # Remove the supplied overlay before rebuilding it from the pinned filing.
    base = {k: v for k, v in report.items() if k != key}
    observed = attach_pump_business(base, *snapshots).get(key)
    if observed != claimed or (observed is None and key in report):
        raise ValueError('ISSUER_CONTEXT_DOES_NOT_MATCH_DART')
    return observed is not None


def verify_followup_context(report, origin, policy, proof, spec=None):
    """Rebuild published observations, not just their HTML, from the exact next archive."""
    observed = report.get('followup')
    waiting = {'state':'AWAITING_OFFICIAL_NEXT_SESSION_AFTER_0800', 'rows':[]}
    if spec is None:
        if observed is not None and observed != waiting:
            raise ValueError('FOLLOWUP_REQUIRES_PINNED_NEXT_ARCHIVE')
        return None
    path, sha, completed_at, run, artifact = spec
    if not (re.fullmatch('[a-f0-9]{64}',sha) and sha != report.get('source_sha256')
            and all(re.fullmatch('[1-9][0-9]{5,19}',x) for x in (run, artifact))):
        raise ValueError('FOLLOWUP_SOURCE_IDENTIFIERS_INVALID')
    native = indexed(read(origin,'candidate_decisions.json')['candidates'],'code')
    asof = report['asof']
    expect = followup((path,sha,completed_at),asof,policy,
                      observation_rows(native,report['top'],report['review']),
                      quote_snapshot(origin,asof),proof)
    if json.dumps(observed,sort_keys=True,allow_nan=False) != json.dumps(expect,sort_keys=True,allow_nan=False):
        raise ValueError('FOLLOWUP_DOES_NOT_MATCH_NEXT_ARCHIVE')
    return {'session':policy['entry_session'],'source_artifact_sha256':sha,
            'source_run_id':run,'source_artifact_id':artifact,
            'source_job_completed_at':datetime.fromisoformat(completed_at).astimezone(timezone.utc).isoformat(),
            'observations':len(expect['rows']),'fills_verified':False}


def make_receipt(native, expected, asof, report_path, mobile_path, research_commit, run, artifact,
                 completed_at, pump_dart=None, follow_spec=None):
    if not re.fullmatch('[a-f0-9]{40}',research_commit) or not (
            re.fullmatch('[1-9][0-9]{5,19}',run) and re.fullmatch('[1-9][0-9]{5,19}',artifact)):
        raise ValueError('UNPINNED_RELEASE_IDENTIFIERS')
    if follow_spec is not None and (follow_spec[3] == run or follow_spec[4] == artifact):
        raise ValueError('FOLLOWUP_SOURCE_MUST_BE_DIFFERENT_JOB')
    proof=verify_native_evidence(native,expected,asof)
    raw=report_path.read_bytes()
    report=json.loads(raw)
    counts=validate(report,asof,expected)
    verified_issuer_context=verify_issuer_context(report,pump_dart)
    page=mobile_path.read_bytes()
    if page!=mobile(report).encode('utf-8'):
        raise ValueError('MOBILE_REPORT_CONTENT_MISMATCH')
    scope=report['data_scope']
    if any(scope.get(k) is not proof[k] for k in ('regular_session_certified','corporate_actions_certified')):
        raise ValueError('OVERSTATED_INPUT_SOURCE_SCOPE')
    with ZipFile(native) as z:
        prices,_,policy,_=native_input(z,asof,completed_at)
        receipt=read(z,'receipt.json')
        result=read(z,'execution_outcome.json')
        cards=result['delivery_channels']['top5']['images']
        scanned=receipt.get('valid_60_session_symbols')
        if (len(cards)!=report['native_top5'] or scanned!=report['market_scanned']
                or len(prices)!=report['market_raw_rows']):
            raise ValueError('NATIVE_COMPARISON_NOT_TIED_TO_RECEIPT')
        observed=verify_followup_context(report,z,policy,proof,follow_spec)
    return {'schema':'ULTIMATE_MOBILE_RESEARCH_RELEASE_RECEIPT_V1','session':asof,
            'research_commit':research_commit,'source_artifact_sha256':expected,
            'source_run_id':run,'source_artifact_id':artifact,
            'source_job_completed_at':datetime.fromisoformat(completed_at).astimezone(timezone.utc).isoformat(),
            'source_identifiers_role':'CALLER_SUPPLIED_IDS_AND_COMPLETION_VERIFY_IN_GITHUB',
            'report_sha256':digest(raw),'mobile_sha256':digest(page),'decision':report['decision'],
            'counts':counts,'scope':scope,'dart_product_sales_context_verified':verified_issuer_context,
            'verified_followup':observed,
            'live_delivery':False,'trade_approved':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--asof',required=True)
    p.add_argument('--native',nargs=2,required=True)
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--mobile',type=Path,required=True)
    p.add_argument('--research-commit',required=True)
    p.add_argument('--source-run',required=True)
    p.add_argument('--source-artifact',required=True)
    p.add_argument('--completed-at',required=True,help='Actual Actions top5 job completion, ISO datetime with zone')
    p.add_argument('--pump-dart',nargs=2,type=Path,metavar=('MAIN_HTML','PRODUCT_SECTION_HTML'))
    p.add_argument('--follow',nargs=5,metavar=('ZIP','SHA256','COMPLETED_AT','RUN','ARTIFACT'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    result=make_receipt(Path(a.native[0]),a.native[1],a.asof,a.report,a.mobile,
                        a.research_commit,a.source_run,a.source_artifact,a.completed_at,a.pump_dart,a.follow)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)


if __name__=='__main__':
    main()
