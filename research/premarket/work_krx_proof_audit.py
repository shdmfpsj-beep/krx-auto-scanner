"""Audit archived research results; never query KRX or DART or send Telegram."""
import argparse
import collections
import hashlib
import io
import json
import os
from pathlib import Path
from zipfile import ZipFile

PROOF_ID=16496059751
RUN_ID=48733916118
PIN='26ad93271b8ebd961a27f29b979ee31b86eee079ff46e178aa186ec21ee8b90d'


def research_selection(selection, financial):
    """Do not interpret an unverified empty research cohort as normal CASH.

    Preserve the exact native output separately. This is only the reporting
    boundary, not a change to the pinned production selection algorithm.
    """
    if selection.get('trade_approved') is not False or financial.get('trade_approved') is not False:
        raise ValueError('RESEARCH_AUTHORIZATION_MISMATCH')
    if selection.get('asof') != financial.get('asof'):
        raise ValueError('RESEARCH_DATE_MISMATCH')
    original = selection.get('operational_status')
    result = {**selection, 'native_operational_status':original}
    if (original=='CASH_NO_ELIGIBLE' and not selection.get('selected')
            and financial.get('financial_data_complete') is not True):
        result.update(operational_status='HOLD_FINANCIAL_UNVERIFIED',decision='REVIEW_REQUIRED',
            status='REVIEW_REQUIRED',selection_approval_complete=False,
            research_hold_reason='EMPTY_POOL_WITH_UNVERIFIED_FINANCIAL_EVIDENCE')
    return result


def audit(binary):
    if hashlib.sha256(binary).hexdigest()!=PIN:raise ValueError('PROOF_SHA256_MISMATCH')
    with ZipFile(io.BytesIO(binary)) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError('DUPLICATE_ZIP_MEMBER')
        def read(name):return json.loads(z.read(name))
        p=read('analysis/proof.json'); fin=read('analysis/issuer.json')
        native=read('analysis/selection.json'); geom=read('analysis/geometry.json')
        pool=read('analysis/pool.json'); inp=read('analysis/financial_input.json')
        trans=read('checkpoint/transport.json'); pre=read('checkpoint/preflight.json')
        manifest=read('analysis/all_candidate_report/manifest.json')
        if {d['asof'] for d in (p,fin,native,geom,pool,inp,trans,pre,manifest)}!={'20261210'}:
            raise ValueError('ARCHIVE_DATE_MISMATCH')
        if p['telegram_sends']!=0 or p['trade_approved'] is not False or trans['actual_http_attempts']!=0 or pre['verified_slots']!=120:
            raise ValueError('ARCHIVE_ISOLATION_OR_SOURCE_MISMATCH')
        rows=fin['researched']+fin['excluded']
        codes=[r['ticker'] for r in rows]
        if len(codes)!=len(set(codes)) or set(codes)!={r['code'] for r in inp['candidates']}:
            raise ValueError('ARCHIVE_FINANCE_COVERAGE_MISMATCH')
        pool_codes={r['code'] for r in pool['candidates']}
        geom_codes={r['code'] for r in geom['candidates']}
        excluded=sorted(pool_codes-geom_codes)
        if len(excluded)!=p['duplicate_removed'] or not geom_codes.issubset(pool_codes) or set(codes)!=geom_codes:
            raise ValueError('ARCHIVE_CANDIDATE_SET_MISMATCH')
        if manifest['trade_approved'] is not False or set(r['code'] for r in manifest['candidates'])!=pool_codes:
            raise ValueError('ARCHIVE_PNG_COVERAGE_MISMATCH')
        for r in manifest['candidates']:
            raw=z.read('analysis/all_candidate_report/'+r['image'])
            if hashlib.sha256(raw).hexdigest()!=r['image_sha256']:
                raise ValueError('ARCHIVE_PNG_SHA256_MISMATCH')
        safe=research_selection(native,fin)
        review=[r for r in rows if r['financial_verdict']=='REVIEW_REQUIRED']
        reasons=collections.Counter(x for r in review for x in r.get('risk_assessment',{}).get('mandatory_missing',[]))
        required=set(native.get('approval_required_codes',[]))
        return dict(asof=p['asof'],source_run=RUN_ID,source_artifact=PROOF_ID,source_sha256=PIN,
            raw_market_symbols=p['raw_market_symbols'],cohort=len(codes),png_verified=len(pool_codes),
            original_krx_requests=trans['actual_http_attempts'],new_krx_requests=0,new_dart_requests=0,
            review_count=len(review),review_reasons=dict(reasons),duplicate_blocked_codes=excluded,
            actionable_review_codes=sorted(required & {r['ticker'] for r in review}),
            native_status=native['operational_status'],research_status=safe['operational_status'],
            native_selection_approval_complete=native.get('selection_approval_complete'),
            research_selection_approval_complete=safe.get('selection_approval_complete'),
            trade_approved=False,telegram_sends=0,production_applied=False)


def main():
    p=argparse.ArgumentParser();p.add_argument('--zip',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.zip: binary=a.zip.read_bytes()
    else:
        from c3_operating_recovery import GitHub
        from c3_source_archive import verified_zip
        client=GitHub(os.environ['GH_TOKEN'])
        art=client.call(f'actions/artifacts/{PROOF_ID}')
        if art.get('digest')!='sha256:'+PIN or art.get('workflow_run',{}).get('id')!=RUN_ID:
            raise ValueError('PROOF_CATALOG_MISMATCH')
        binary=verified_zip(client,art)
    result=audit(binary)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
