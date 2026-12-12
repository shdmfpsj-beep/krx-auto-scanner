"""Reuse the existing NEXTGEN engine on one verified common KRX source; no send."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from work_krx_financial_resume import collect
from work_krx_public_evidence import export
from work_krx_result_card import build as build_result_card
from work_krx_mobile_png import build as build_mobile_png
from work_krx_proof_audit import research_selection

from c3_balanced_validation import embedded, recent_signals, verify_images, write, REPO
from c3_candidate_decisions import report, save
from c3_nextgen_operating import prepare
from c3_top5_financial_selection import select, attach_support_evidence, financial_review_candidates, REVIEW_SCOPE

def read(path): return json.loads(path.read_bytes())

def run(asof, panel, out, checkpoint):
    t=monotonic()
    panel=panel.resolve();out=out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    source=read(panel/'shared_panel.json')
    if source['asof']!=asof or source['trade_approved'] is not False:
        raise ValueError('WRONG_PANEL_DATE_OR_AUTHORIZATION')
    env={k:os.environ[k] for k in ('PATH','LANG','PYTHONPATH') if k in os.environ}
    env['PYTHONPATH']=os.pathsep.join(str(Path(x).resolve()) for x in env.get('PYTHONPATH','').split(os.pathsep) if x)
    env.update(GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF_NAME='work-krx-no-send',
        GITHUB_RUN_ID='WORK_NO_SEND',C3_MANUAL_ASOF=asof,C3_MANUAL_LIVE_DELIVERY='false',
        C3_TEST_SEND_TELEGRAM='false',C3_FINANCIAL_MODEL='balanced',
        C3_APPROVAL_POLICY='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2',
        C3_FONT_DIR='/usr/share/fonts/truetype/nanum')
    # The previously collected raw panel is immutable, checked again at the calculation boundary.
    prefix=f'''import urllib.request
import c3_source_archive
from work_krx_checkpoint import restore_analysis_panel
def denied(*a,**k): raise AssertionError('NETWORK_FORBIDDEN_DURING_TECHNICAL_ANALYSIS')
urllib.request.urlopen=denied
def restored(asof,root):
    if asof!={asof!r}: raise ValueError('LOCKED_DATE_MISMATCH')
    return restore_analysis_panel(asof,{str(panel)!r},root)
c3_source_archive.collect_source=restored
'''
    work=out/'execution';work.mkdir()
    p=subprocess.run([sys.executable,'-c',prefix+embedded('Collect KRX sessions and render one classic image per stock')],
        cwd=work,env=env,capture_output=True,text=True,timeout=240)
    (out/'technical.log').write_text(p.stdout+p.stderr)
    if p.returncode: raise ValueError('PINNED_TECHNICAL_STEP_FAILED')
    src=work/'output/c3_top5'
    mode=read(REPO/'release_checks/nextgen/operating_mode.json')
    if mode['engine']!='NEXTGEN': raise ValueError('NEXTGEN_MODE_REQUIRED')
    tech=prepare(src,mode['engine'])
    receipt, raw, pool=[read(src/(k+'.json')) for k in ('receipt','entry_geometry_audit','qualified_chart_pool')]
    if {d['asof'] for d in (receipt,raw,pool)}!={asof} or receipt.get('telegram_photos_sent')!=0:
        raise ValueError('TECHNICAL_DATE_OR_ISOLATION')
    sessions=[s['date'] for s in source['source']['verification']['coverage']]
    receipts=REPO/'receipts/c3_top5_daily'; ledger=REPO/'reports/c3_paper/paper_ledger.json'
    if not receipts.is_dir() or not ledger.is_file(): raise ValueError('SIGNAL_HISTORY_REQUIRED')
    blocked=recent_signals(asof,sessions,receipts,ledger)
    geometry={**raw,'candidates':[c for c in raw['candidates'] if c['code'] not in blocked]}
    cohort=financial_review_candidates(geometry)
    write(out/'financial_input.json',dict(asof=asof,request_scope=REVIEW_SCOPE,
          candidates=[dict(code=c['code'],name=c.get('name','')) for c in cohort]))
    geometry=attach_support_evidence(geometry,pool)
    for name,value in [('pool',pool),('geometry',geometry),('receipt',receipt)]:
        write(out/(name+'.json'),value)
    # Publish technical evidence and review-only PNG before any external financial request.
    preview=dict(asof=asof,model='BALANCED_QUALITY_TIMING_V1',trade_approved=False,
        status='REVIEW_REQUIRED',researched=[],excluded=[])
    write(out/'technical_finance_pending.json',preview)
    write(out/'technical_selection.json',dict(asof=asof,selected=[],trade_approved=False,
         financial_verdicts={c['code']:'REVIEW_REQUIRED' for c in pool['candidates']}))
    subprocess.run([sys.executable,str(REPO/'scripts/c3_all_candidate_report.py'),
        '--pool',str(out/'pool.json'),'--selection',str(out/'technical_selection.json'),
        '--financial',str(out/'technical_finance_pending.json'),
        '--out',str(out/'technical_preview'/'all_candidate_report')],env=env,check=True,timeout=180)
    preview_root=out/'technical_preview'
    verify_images(preview_root,read(preview_root/'all_candidate_report'/'manifest.json'))
    if os.environ.get('WORK_TECHNICAL_ONLY')=='1':
        # Selection stays with ULTIMATE. Keep the historical NEXTGEN path available for comparisons.
        write(out/'issuer.json',dict(preview,status='TECHNICAL_ONLY'))
        return
    # Only the unchanged pinned DART bridge gets the DART key. No Telegram/GH/KRX secrets.
    fenv={**env,'DART_API_KEY':os.environ.get('DART_API_KEY','')}
    fin=collect(read(out/'financial_input.json'),out/'finance_work',checkpoint.resolve(),fenv,
        REPO/'scripts/c3_top5_dart_bridge.py')
    write(out/'issuer.json',fin)
    public_evidence=export(fin,out/'finance_work'/'local_public_snapshot_cache',out/'public_statement_evidence.json',datetime.now(timezone.utc),
        preserved=out/'finance_work'/'public_statement_records')
    if fin.get('asof')!=asof or fin.get('aggregate_policy')!='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2' or fin.get('trade_approved') is not False:
        raise ValueError('FINANCE_WRONG_DATE_OR_POLICY')
    native_selection=select(geometry,fin)
    write(out/'selection_native.json',native_selection)
    selection=research_selection(native_selection,fin)
    if selection.get('trade_approved') is not False: raise ValueError('SELECTION_NOT_ISOLATED')
    for name,value in [('pool',pool),('selection',selection),('geometry',geometry)]:
        write(out/(name+'.json'),value)
    decision=report(receipt,geometry,selection,fin);save(out,decision)
    subprocess.run([sys.executable,str(REPO/'scripts/c3_all_candidate_report.py'),
       '--pool',str(out/'pool.json'),'--selection',str(out/'selection.json'),'--financial',str(out/'issuer.json'),
       '--out',str(out/'all_candidate_report')],env=env,check=True,timeout=180)
    manifest=read(out/'all_candidate_report'/'manifest.json');verify_images(out,manifest)
    if manifest.get('trade_approved') is not False: raise ValueError('PNG_NOT_RESEARCH_ONLY')
    summary=dict(asof=asof,raw_market_symbols=tech['raw_market_symbols'],technical_count=len(raw['candidates']),
         duplicate_removed=len(raw['candidates'])-len(geometry['candidates']),decision=decision['summary'],
         png_verified=len(manifest['candidates']),trade_approved=False,telegram_sends=0,orders_enabled=False,
         production_applied=False,regular_session_certified=False,corporate_actions_certified=False,
         finance_status=fin.get('status'),financial_data_complete=fin.get('financial_data_complete'),
         public_statement_count=public_evidence['original_statement_count'],
         public_statement_expected=2*(len(fin['researched'])+len(fin['excluded'])),
         official_listing_restriction_certified=False,
         seconds=round(monotonic()-t,3),operational_status=decision['operational_status'],
         status=('FINANCE_ERROR_NO_SEND' if decision['operational_status']=='ERROR' or fin.get('status')=='ERROR'
                 else 'NO_SEND_RESEARCH_COMPLETE' if fin.get('financial_data_complete') else 'NO_SEND_RESEARCH_REVIEW_REQUIRED'))
    write(out/'proof.json',summary)
    (out/'result_card.html').write_text(build_result_card(out),encoding='utf-8')
    build_mobile_png(out,out/'mobile_png')
    print(json.dumps(summary,ensure_ascii=False))
    if summary['status']=='FINANCE_ERROR_NO_SEND': raise ValueError('FINANCE_ERROR_NO_SEND')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asof',required=True);p.add_argument('--panel',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--checkpoint',type=Path,required=True)
    a=p.parse_args();run(a.asof,a.panel,a.out,a.checkpoint)
