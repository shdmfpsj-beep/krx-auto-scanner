"""Actual archived-market release rehearsal through operating adapters, NO SEND."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from c3_source_archive import archive_payloads
from c3_nextgen_shadow import normalize_payloads, legacy_rescan, replay_financial, write_csv, hashes
from c3_nextgen_operating import prepare, attach_and_verify, SCHEMA, build
from c3_balanced_validation import recent_signals
from c3_top5_financial_selection import (financial_review_candidates, REVIEW_SCOPE,
    INDEPENDENT_POLICY, select, validate_selection_approval)
from c3_candidate_decisions import report, save
from c3_watch5_delivery import run as deliver

REPO=Path(__file__).resolve().parents[1]


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def financial_replay_input(archive,sha,out):
    """Extract only hash-pinned official observations, never prior selections."""
    binary=Path(archive).read_bytes()
    if hashlib.sha256(binary).hexdigest()!=sha:raise ValueError('NG_FINANCIAL_ARTIFACT_SHA_MISMATCH')
    prefix='ng_release/legacy/output/c3_top5/financial_cache/'
    target=out/'verified_recorded_financial_input.zip'
    with zipfile.ZipFile(archive) as source,zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as dest:
        if len(source.namelist())!=len(set(source.namelist())) or sum(x.file_size for x in source.infolist())>800_000_000:
            raise ValueError('NG_FINANCIAL_ARTIFACT_UNSAFE')
        for name in source.namelist():
            if not name.startswith(prefix) or name.endswith('/'):continue
            tail=name[len(prefix):]
            if Path(tail).is_absolute() or '..' in Path(tail).parts:raise ValueError('NG_FINANCIAL_ARTIFACT_UNSAFE')
            if tail=='listed_corp_codes.json' or tail.startswith(('documents/','observations/')):
                dest.writestr('financial_cache/'+tail,source.read(name))
    return target


def seed_financial_cache(archive,sha,target):
    """Resume verified receipt-keyed cache; company/filing lists stay fresh."""
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!=sha:
        raise ValueError('NG_FINANCIAL_ARTIFACT_SHA_MISMATCH')
    prefix='ng_release/legacy/output/c3_top5/financial_cache/'
    count=0
    with zipfile.ZipFile(archive) as source:
        if len(source.namelist())!=len(set(source.namelist())):raise ValueError('NG_FINANCIAL_ARTIFACT_UNSAFE')
        for item in source.infolist():
            if not item.filename.startswith(prefix) or item.is_dir():continue
            tail=Path(item.filename[len(prefix):])
            if tail.is_absolute() or '..' in tail.parts or item.file_size>40_000_000:
                raise ValueError('NG_FINANCIAL_ARTIFACT_UNSAFE')
            path=target/tail;data=source.read(item)
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and path.read_bytes()!=data:raise ValueError('NG_FINANCIAL_CACHE_OVERWRITE_FORBIDDEN')
            if not path.exists():path.write_bytes(data)
            count+=1
    return count


def run(archive,sha,asof,out,live_financial=False,font_dir=None,financial_evidence=None,financial_sha=None):
    archive=Path(archive).resolve()
    out=Path(out).resolve()
    from c3_nextgen_adapter import require_isolated_output
    require_isolated_output(out,archive)
    if out.exists():raise ValueError('NG_NEW_ISOLATED_REHEARSAL_OUTPUT_REQUIRED')
    out.mkdir(parents=True)
    protected=[REPO/'receipts',REPO/'reports/c3_paper/paper_ledger.json']
    before=hashes(protected);source_before=hashlib.sha256(Path(archive).read_bytes()).hexdigest()
    result=dict(asof=asof,status='RUNNING',stage='SOURCE',telegram_photos_sent=0,first_error=None,
        financial_mode='LIVE_OFFICIAL_API_DISCLOSURE_DATES_FILTERED' if live_financial else 'VERIFIED_RECORDED_OFFICIAL_RESPONSES_NEW_SCOPE' if financial_evidence else 'ARCHIVED_RESPONSES_ONLY',
        original_artifact_sha256=sha,original_run_id=46210899970,original_artifact_id=15289633852,
        actual_profitability_verified=False)
    write(out/'execution_result.json',result)
    try:
        payloads,raw_files,verification=archive_payloads(Path(archive).read_bytes(),sha,asof)
        days=sorted({d for d,e in payloads});series,invalid,latest,_=normalize_payloads(payloads,days)
        provenance=dict(source='VERIFIED_SAME_SESSION_ARCHIVE',asof=asof,sha256=sha,verification=verification)
        root,(receipt,old_geometry,old_pool)=legacy_rescan(Path(archive),sha,asof,provenance,out,font_dir)
        (root/'krx_source').mkdir(exist_ok=True)
        for name,binary in raw_files.items():
            target=root/'krx_source'/name
            if target.exists() and target.read_bytes()!=binary:raise ValueError('NG_ORIGINAL_RAW_OVERWRITE_FORBIDDEN')
            if not target.exists():target.write_bytes(binary)
        result['stage']='TECHNICAL'
        summary=prepare(root,'NEXTGEN')
        # A source container identifies provenance; it must not rank hypotheses.
        # Compare every real series under a second identity, without API calls.
        _,alternate,_=build(series,sha,receipt['entry_valid_until'])
        def price_view(a):
            p=a.get('representative_plan')
            return dict(metrics=a['metrics'],structure=a['structure']['latest'],
                formal=a['formal_scope_candidate'],watch=a['structure_watch_candidate'],
                plan={k:p[k] for k in ('pattern','hypothesis','support','geometry','targets','state','reasons','valid')}
                if p else None)
        primary={}
        with (root/'nextgen_full_market.jsonl').open() as f:
            for line in f:
                a=json.loads(line);primary[a['code']]=price_view(a)
        differences=[a['code'] for a in alternate if primary.get(a['code'])!=price_view(a)]
        identity_proof=dict(status='PASS' if not differences else 'FAIL',symbols_checked=len(alternate),
            differences=differences,raw_prices_unchanged=True,network_calls=0)
        write(out/'source_identity_invariance.json',identity_proof)
        if differences:raise ValueError('NG_SOURCE_IDENTIFIER_CHANGED_PRICE_SELECTION')
        result['source_identity_price_invariant']=True
        pool=json.loads((root/'qualified_chart_pool.json').read_text())
        geometry=json.loads((root/'entry_geometry_audit.json').read_text())
        blocked=recent_signals(asof,days,REPO/'receipts/c3_top5_daily',REPO/'reports/c3_paper/paper_ledger.json')
        geometry['candidates']=[r for r in geometry['candidates'] if r['code'] not in blocked]
        write(root/'entry_geometry_audit.json',geometry)
        write(root/'duplicate_signal_audit.json',dict(blocked_codes=sorted(blocked),sessions=20))
        eligible=financial_review_candidates(geometry)
        write(root/'financial_pool_input.json',dict(asof=asof,request_scope=REVIEW_SCOPE,
            candidates=[dict(code=r['code'],name=r['name']) for r in eligible]))
        result['stage']='FINANCIAL'
        env=dict(os.environ);env.update(PYTHONPATH=str(REPO/'scripts')+os.pathsep+env.get('PYTHONPATH',''),
            C3_APPROVAL_POLICY=INDEPENDENT_POLICY,C3_FINANCIAL_MODEL='balanced',
            C3_MANUAL_LIVE_DELIVERY='false',GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF_NAME='nextgen-release-preview')
        for key in list(env):
            if 'TELEGRAM' in key or key in ('GH_TOKEN','GITHUB_TOKEN'):env.pop(key,None)
        if font_dir:env['C3_FONT_DIR']=str(font_dir)
        if live_financial:
            if financial_evidence:
                result['financial_seed_files']=seed_financial_cache(financial_evidence,financial_sha,root/'financial_cache')
                result['financial_seed_artifact_sha256']=financial_sha
            c=subprocess.run([sys.executable,str(REPO/'scripts/c3_top5_dart_bridge.py'),
                '--receipt',str(root/'financial_pool_input.json'),'--out',str(root/'financial_pool_gate.json'),
                '--model','balanced','--cache',str(root/'financial_cache')],env=env,capture_output=True,text=True,timeout=900)
            (out/'financial_collection.log').write_text(c.stdout+c.stderr)
            if c.returncode:raise ValueError('NG_LIVE_FINANCIAL_COLLECTION_FAILED')
            financial=json.loads((root/'financial_pool_gate.json').read_text())
        else:
            evidence_archive=financial_replay_input(financial_evidence,financial_sha,out) if financial_evidence else archive
            financial,_=replay_financial(evidence_archive,geometry,pool,out,asof)
            if financial_evidence:result['financial_evidence_artifact_sha256']=financial_sha
            write(root/'financial_pool_gate.json',financial)
        selection=select(attach_and_verify(geometry,pool),financial)
        write(root/'financial_selection_research.json',selection)
        result['operational_status']=selection['operational_status']
        result['financial_decisions']=selection['financial_decision_counts']
        result['financial_requested']=len(eligible)
        if not validate_selection_approval(selection,geometry,financial,pool):
            raise ValueError('NG_SELECTION_APPROVAL_NOT_COMPLETE_'+selection['operational_status'])
        save(root,report(receipt,geometry,selection,financial))
        result['stage']='IMAGES'
        c=subprocess.run([sys.executable,str(REPO/'scripts/c3_all_candidate_report.py'),
            '--pool',str(root/'qualified_chart_pool.json'),'--selection',str(root/'financial_selection_research.json'),
            '--financial',str(root/'financial_pool_gate.json'),'--out',str(root/'all_candidate_report')],
            env=env,capture_output=True,text=True,timeout=180)
        (out/'render.log').write_text(c.stdout+c.stderr)
        if c.returncode:raise ValueError('NG_RELEASE_PNG_RENDER_FAILED')
        write(root/'delivery_result.json',dict(asof=asof,status='DRY_RUN' if selection['selected'] else 'CASH',photos=[],telegram_photos_sent=0))
        write(root/'execution_outcome.json',dict(asof=asof,program_status='COMPLETED',operational_status=selection['operational_status']))
        result['stage']='DRY_RUN'
        watch=deliver(root,env=env,opener=lambda *a,**k:(_ for _ in ()).throw(AssertionError('NG_SEND_FORBIDDEN')))
        review=deliver(root,env=env,review=True,opener=lambda *a,**k:(_ for _ in ()).throw(AssertionError('NG_SEND_FORBIDDEN')))
        if watch['status'] not in ('EMPTY','DRY_RUN') or review['status'] not in ('EMPTY','DRY_RUN'):
            raise ValueError('NG_CHANNEL_DRY_RUN_FAILED_'+str(watch.get('error',watch.get('reason','')))+'_'+str(review.get('error',review.get('reason',''))))
        summary.update(top5=selection['selected'],watch5=[r['code'] for r in watch['selected']],
            references=[r['code'] for r in review['selected']],financial_decisions=selection['financial_decision_counts'])
        write(out/'release_summary.json',summary)
        oldcodes={r['code']:r for r in old_geometry['candidates']};newcodes={r['code']:r for r in geometry['candidates']}
        comparison=[]
        for market,code,name in latest:
            old=oldcodes.get(code,{});new=newcodes.get(code,{})
            comparison.append(dict(code=code,name=name,market=market,old_candidate=bool(old),new_candidate=bool(new),
                old_state=old.get('entry_status'),new_state=new.get('entry_status'),financial_verdict=selection['financial_verdicts'].get(code),
                **{prefix+k:r.get(k) for prefix,r in [('old_',old),('new_',new)]
                   for k in ('entry_low','entry_high','stop_ref','risk_pct','r1_ref','r2_ref')},
                hypothesis=new.get('hypothesis'),reasons=new.get('diagnostic_reasons')))
        write_csv(out/'full_market_comparison.csv',comparison)
        manifest=json.loads((root/'all_candidate_report/manifest.json').read_text())
        result.update(status='COMPLETED',stage='COMPLETE',summary=summary,
            image_count=len(manifest['candidates']),watch_status=watch['status'],review_status=review['status'],
            whole_market_symbols=len(latest),valid_data_symbols=len(series),selection_source_recomputed=True,
            operating_records_unchanged=before==hashes(protected),
            source_archive_unchanged=source_before==hashlib.sha256(Path(archive).read_bytes()).hexdigest())
    except Exception as e:
        result.update(status='FAILED',first_error=type(e).__name__+': '+str(e)[:500])
    write(out/'execution_result.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--sha256',required=True)
    p.add_argument('--asof',required=True);p.add_argument('--out',required=True);p.add_argument('--live-financial',action='store_true');p.add_argument('--font-dir')
    p.add_argument('--financial-evidence-zip');p.add_argument('--financial-evidence-sha256')
    a=p.parse_args();r=run(a.archive,a.sha256,a.asof,a.out,a.live_financial,a.font_dir,a.financial_evidence_zip,a.financial_evidence_sha256)
    print(json.dumps({k:v for k,v in r.items() if k!='summary'},ensure_ascii=False));raise SystemExit(r['status']!='COMPLETED')
