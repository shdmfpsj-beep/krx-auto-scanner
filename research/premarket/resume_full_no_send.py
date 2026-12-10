"""Run restored KRX bytes through the pinned NEXTGEN calculation in one isolated chain."""
import argparse
from datetime import datetime as _c3_frozen_datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from zipfile import ZipFile

from c3_balanced_validation import embedded, recent_signals, verify_images, write
from c3_candidate_decisions import report, save
from c3_nextgen_operating import prepare
from c3_top5_financial_selection import select, attach_support_evidence, financial_review_candidates

ASOF = '20261209'
ARCHIVE_CUTOFF = '2026-12-10T09:00:00+09:00'
FIN_MEMBER_SHA = 'cbb361d7bf35900386c9d08ca9448b031d51b271acaad8b6cd3c723dd44da6e8'
FIN_ARCHIVE_SHA = 'd120de42e5f856ea8605b38bdab0b647ae8822d243e63c0f821f26ba795bbed7'
PREV_SHA = 'b4410f191297e8130b14cf5ddc2b39f2d9802d5c0db21696b28daed9f69a3be4'
PARTIAL_SHA = '992fc0ff149e85a6086d18721bf65dd32da0c3c335ba87aaa72da2d185afd383'


def read(path):
    return json.loads(path.read_bytes())


def finance_evidence(path):
    if sha256(path.read_bytes()).hexdigest() != FIN_ARCHIVE_SHA:
        raise ValueError('ISSUER_ARTIFACT_DIGEST_MISMATCH')
    with ZipFile(path) as z:
        if z.namelist() != ['issuer_evidence.json'] or z.getinfo('issuer_evidence.json').file_size > 4_000_000:
            raise ValueError('ISSUER_ARTIFACT_SCHEMA_INVALID')
        raw = z.read('issuer_evidence.json')
    if sha256(raw).hexdigest() != FIN_MEMBER_SHA:
        raise ValueError('ISSUER_EVIDENCE_DIGEST_MISMATCH')
    a = json.loads(raw)
    if (a.get('asof') != ASOF or a.get('aggregate_policy') != 'INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2'
            or a.get('trade_approved') is not False):
        raise ValueError('ISSUER_EVIDENCE_WRONG_DATE_OR_POLICY')
    return a


def run(a):
    start = monotonic()
    out = a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    archive_rows = [
        ('complete','20261208',PREV_SHA,'16229652843',str(a.prior.resolve())),
        ('partial','20261209',PARTIAL_SHA,'16346718648',str(a.partial.resolve())),
    ]
    fin = finance_evidence(a.fin)
    env = {k:os.environ[k] for k in ('PATH','LANG','PYTHONPATH') if k in os.environ}
    # Script own path plus fully pinned main and dependencies; no action secrets.
    env['PYTHONPATH'] = os.pathsep.join([str(Path(__file__).resolve().parent)]+[
        str(Path(p).resolve()) for p in env.get('PYTHONPATH','').split(os.pathsep) if p])
    env.update(GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REF_NAME='nextgen-research',
        GITHUB_RUN_ID='C3_RESUME_RESEARCH_NO_SEND',C3_MANUAL_ASOF=ASOF,C3_MANUAL_LIVE_DELIVERY='false',
        C3_TEST_SEND_TELEGRAM='false',C3_FINANCIAL_MODEL='balanced',
        C3_APPROVAL_POLICY='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2',C3_FONT_DIR=str(a.fonts.resolve()))
    prefix = f'''import urllib.request
from datetime import datetime as _c3_frozen_datetime
import c3_source_archive, nextgen_resume_source
def denied(*a,**k):
    raise AssertionError('NETWORK_FORBIDDEN_IN_CLOSED_REPLAY')
urllib.request.urlopen=denied
def restored(asof,root):
    if asof!={ASOF!r}:raise ValueError('LOCKED_REPLAY_DATE_MISMATCH')
    return nextgen_resume_source.collect_resumed(asof,root,{archive_rows!r},_c3_frozen_datetime.fromisoformat({ARCHIVE_CUTOFF!r}))
c3_source_archive.collect_source=restored
'''
    work = out/'execution'
    work.mkdir()
    p = subprocess.run([sys.executable,'-c',prefix+embedded('Collect KRX sessions and render one classic image per stock')],
         cwd=work,env=env,capture_output=True,text=True,timeout=180)
    (out/'pinned-calculation.log').write_text(p.stdout+p.stderr)
    if p.returncode:
        raise ValueError('PINNED_TECHNICAL_STEP_FAILED')
    src = work/'output/c3_top5'
    diag = read(src/'resume_source_diagnostics.json')
    if (diag['asof'],diag['reused'],diag['requested'],diag['pending_slots'])!=(ASOF,120,0,0):
        raise ValueError('EXPECTED_EXACT_120_AUTHENTIC_HITS')
    mode = read(a.mode)
    if mode['engine']!='NEXTGEN':
        raise ValueError('NEXTGEN_ENGINE_REQUIRED')
    tech = prepare(src,mode['engine'])
    receipt, raw, pool = [read(src/(k+'.json')) for k in ('receipt','entry_geometry_audit','qualified_chart_pool')]
    if {d['asof'] for d in (receipt,raw,pool,fin)} != {ASOF} or receipt.get('telegram_photos_sent')!=0:
        raise ValueError('TECHNICAL_RESULT_NOT_EXACT_OR_NOT_ISOLATED')
    sessions = diag['verification']['coverage']
    if len(sessions)!=60:
        raise ValueError('SOURCE_WINDOW_NOT_60_SESSIONS')
    if not a.receipts.is_dir() or not a.ledger.is_file():
        raise ValueError('PINNED_HISTORY_REQUIRED')
    blocked = recent_signals(ASOF,[s['date'] for s in sessions],a.receipts,a.ledger)
    cohort = {c['code'] for c in financial_review_candidates(raw)}
    evidence = [r['ticker'] for r in fin['researched']+fin['excluded']]
    if len(evidence)!=len(set(evidence)) or cohort!=set(evidence):
        raise ValueError('EXACT_TECHNICAL_ISSUER_COHORT_CHANGED')
    geometry = {**raw,'candidates':[c for c in raw['candidates'] if c['code'] not in blocked]}
    finance = {**fin,**{k:[r for r in fin[k] if r['ticker'] in (cohort-blocked)] for k in ('researched','excluded')}}
    geometry = attach_support_evidence(geometry,pool)
    selection = select(geometry,finance)
    if selection.get('trade_approved') is not False:
        raise ValueError('ISOLATION_NOT_ENFORCED')
    for n,v in [('pool',pool),('selection',selection),('issuer',finance)]:
        write(out/(n+'.json'),v)
    decision = report(receipt,geometry,selection,finance)
    save(out,decision)
    subprocess.run([sys.executable,str(a.render.resolve()),'--pool',str(out/'pool.json'),
       '--selection',str(out/'selection.json'),'--financial',str(out/'issuer.json'),
       '--out',str(out/'all_candidate_report')],env=env,check=True,timeout=120)
    manifest = read(out/'all_candidate_report'/'manifest.json')
    verify_images(out,manifest)
    if manifest.get('trade_approved') is not False:
        raise ValueError('CHART_NOT_RESEARCH_ONLY')
    summary = dict(asof=ASOF,training=False,single_research_run=True,production_applied=False,
        delivery_authorized=False,order_enabled=False,telegram_sends=0,krx_requests=0,dart_requests=0,
        restored_payloads=diag['reused'],pending_payloads=diag['pending_slots'],raw_market_symbols=tech['raw_market_symbols'],
        technical_count=len(raw['candidates']),duplicate_removed=len(raw['candidates'])-len(geometry['candidates']),
        top5=decision['summary']['final_top5'],watch=decision['summary']['watch'],review=decision['summary']['review_required'],
        rejected=decision['summary']['rejected'],errors=decision['summary']['error'],png_verified=len(manifest['candidates']),
        financial_evidence_sha256=FIN_MEMBER_SHA,status='NO_SEND_RESEARCH_COMPLETE',
        independently_certifies_regular_session_or_rights=False, wall_seconds=round(monotonic()-start,3))
    write(out/'proof.json',summary)
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prior','partial','fin','out','receipts','ledger','fonts','mode','render'):
        p.add_argument('--'+name,type=Path,required=True)
    run(p.parse_args())
