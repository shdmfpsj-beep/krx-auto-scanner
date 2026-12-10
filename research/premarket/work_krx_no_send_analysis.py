"""Reuse the existing NEXTGEN engine on one verified common KRX source; no send."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

from c3_balanced_validation import embedded, recent_signals, verify_images, write, REPO
from c3_candidate_decisions import report, save
from c3_nextgen_operating import prepare
from c3_top5_financial_selection import select, attach_support_evidence, financial_review_candidates, REVIEW_SCOPE

def read(path): return json.loads(path.read_bytes())

def run(asof, panel, out):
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
    prefix=f'''import urllib.request, json, hashlib
from pathlib import Path
import c3_source_archive
def denied(*a,**k): raise AssertionError('NETWORK_FORBIDDEN_DURING_TECHNICAL_ANALYSIS')
urllib.request.urlopen=denied
def restored(asof,root):
    if asof!={asof!r}: raise ValueError('LOCKED_DATE_MISMATCH')
    panel=Path({str(panel)!r})
    doc=json.loads((panel/'shared_panel.json').read_text())
    days=c3_source_archive.expected_sessions(asof)
    data={{}}
    for day in days:
        for ep in c3_source_archive.ENDPOINTS.values():
            stem=panel/'krx_source'/(ep+'_'+day)
            raw=Path(str(stem)+'.json').read_bytes()
            meta=json.loads(Path(str(stem)+'.meta.json').read_bytes())
            if meta['sha256']!=hashlib.sha256(raw).hexdigest() or meta['asof']!=day or meta['endpoint']!=ep:
                raise ValueError('PANEL_MEMBER_PIN_MISMATCH')
            rows=json.loads(raw)['OutBlock_1']
            if len(rows)!=meta['rows']: raise ValueError('PANEL_ROW_COUNT')
            data[day,ep]=rows
    verification=c3_source_archive.validate_payloads(data,days)
    return data,{{**doc['source'],'verification':verification}}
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
    # Only the existing OpenDART bridge gets the DART key. No Telegram/GH/KRX secrets.
    fenv={**env,'DART_API_KEY':os.environ.get('DART_API_KEY','')}
    subprocess.run([sys.executable,str(REPO/'scripts/c3_top5_dart_bridge.py'),
         '--model','balanced','--receipt',str(out/'financial_input.json'),'--out',str(out/'issuer.json'),
         '--cache',str(out/'financial_cache')],env=fenv,check=True,timeout=1500)
    fin=read(out/'issuer.json')
    if fin.get('asof')!=asof or fin.get('aggregate_policy')!='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2' or fin.get('trade_approved') is not False:
        raise ValueError('FINANCE_WRONG_DATE_OR_POLICY')
    geometry=attach_support_evidence(geometry,pool)
    selection=select(geometry,fin)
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
         seconds=round(monotonic()-t,3),status='NO_SEND_RESEARCH_COMPLETE' if not decision['summary']['error'] else 'FINANCE_ERROR_NO_SEND')
    write(out/'proof.json',summary);print(json.dumps(summary,ensure_ascii=False))
    if decision['summary']['error']: raise ValueError('FINANCE_ERROR_NO_SEND')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--asof',required=True);p.add_argument('--panel',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.asof,a.panel,a.out)
