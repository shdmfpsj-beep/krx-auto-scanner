"""Collect one exact real session and exercise unchanged operating NG, NO SEND.

This diagnostic cannot dispatch workflows or create delivery reservations.
Original raw bytes and partial financial observations survive any failure.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import zipfile
from c3_source_archive import collect_source, archive_payloads, write
from c3_nextgen_release import run as rehearse
from c3_nextgen_shadow import hashes, REPO
from c3_top5_session_policy import session_plan


def run(asof,out,seed=None,seed_sha=None):
    out=Path(out).resolve()
    if out.exists():raise ValueError('VALIDATION_NEW_OUTPUT_REQUIRED')
    out.mkdir(parents=True)
    before=hashes([REPO/'receipts',REPO/'reports/c3_paper/paper_ledger.json'])
    result=dict(asof=asof,status='RUNNING',stage='SOURCE',first_error=None,
        operating_main_execution=False,telegram_photos_sent=0,telegram_requests=0,
        reservations_created=0,source_validated=False,technical_started=False,
        financial_started=False,images_started=False)
    write(out/'validation_result.json',result)
    try:
        plan=session_plan(datetime.now(timezone.utc),asof)
        raw=out/'raw';payloads,provenance=collect_source(asof,raw)
        # Construct a raw-only container, never an archived selection result.
        receipt=dict(asof=asof,entry_valid_until=plan['entry_valid_until'],
            source_integrity=provenance['verification'],source_provenance=provenance)
        archive=out/'verified_current_raw.zip'
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            z.writestr('receipt.json',json.dumps(receipt,ensure_ascii=False))
            for path in sorted((raw/'krx_source').glob('*.json')):
                z.write(path,'krx_source/'+path.name)
        sha=hashlib.sha256(archive.read_bytes()).hexdigest()
        archive_payloads(archive.read_bytes(),sha,asof)
        result.update(source_validated=True,source=provenance['source'],
            source_archive_sha256=sha,source_run_id=os.environ.get('GITHUB_RUN_ID'),
            source_session_count=60,source_verification=provenance['verification'],
            technical_started=True,stage='ANALYSIS')
        write(out/'validation_result.json',result)
        computed=rehearse(archive,sha,asof,out/'analysis',live_financial=True,
            financial_evidence=seed,financial_sha=seed_sha)
        result.update(analysis_status=computed['status'],first_error=computed.get('first_error'),
            financial_started=computed.get('stage') in ('FINANCIAL','IMAGES','DRY_RUN','COMPLETE'),
            images_started=computed.get('stage') in ('IMAGES','DRY_RUN','COMPLETE'),
            operational_status=computed.get('operational_status'),
            whole_market_symbols=computed.get('whole_market_symbols'),
            valid_data_symbols=computed.get('valid_data_symbols'),
            financial_requested=computed.get('financial_requested'),
            financial_decisions=computed.get('financial_decisions'),
            image_count=computed.get('image_count'),
            status='COMPLETED' if computed['status']=='COMPLETED' else 'FAILED',
            stage=computed.get('stage'))
    except Exception as error:
        diagnostic=out/'raw/source_collection_diagnostics.json'
        first=json.loads(diagnostic.read_text()).get('first_error') if diagnostic.is_file() else None
        result.update(status='SOURCE_DATA_ERROR' if not result['source_validated'] else 'ERROR',
            first_error=first or type(error).__name__+': '+str(error)[:300])
    result['operating_records_unchanged']=before==hashes([REPO/'receipts',REPO/'reports/c3_paper/paper_ledger.json'])
    if not result['operating_records_unchanged']:
        result.update(status='ERROR',first_error=result['first_error'] or 'PROTECTED_RECORDS_CHANGED')
    write(out/'validation_result.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asof',required=True);p.add_argument('--out',required=True)
    p.add_argument('--financial-seed');p.add_argument('--financial-seed-sha256')
    a=p.parse_args();r=run(a.asof,a.out,a.financial_seed,a.financial_seed_sha256)
    print(json.dumps(r,ensure_ascii=False));raise SystemExit(r['status']!='COMPLETED')
