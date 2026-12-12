"""Re-execute the latest no-send analysis on the exact archived 20261210 source.
Archived issuer observations are reused, never queried or promoted to clearance.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from io import BytesIO

from c3_operating_recovery import GitHub
from c3_source_archive import expected_sessions, ENDPOINTS, verified_zip, write
from work_krx_checkpoint import ANCHOR_RUN, ANCHOR_ARTIFACT, ANCHOR_DIGEST, run_matches, BRANCH
from work_krx_proof_audit import PROOF_ID, RUN_ID, PIN, audit, research_selection
from recover_official_panel import inspect
import work_krx_no_send_analysis as analysis

ASOF='20261210'

def replay(raw, proof, out, market_risk=False):
    original=audit(proof)
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        archive=tmp/'raw.zip'
        archive.write_bytes(raw)
        receipt,slots=inspect(archive,ANCHOR_DIGEST[7:],'krx_live_attempt/',ASOF,work_checkpoint=True)
        expected={(d,e) for d in expected_sessions(ASOF) for e in ENDPOINTS.values()}
        if set(slots)!=expected or receipt.get('status')!='COMPLETE':
            raise ValueError('CLOSED_REPLAY_SOURCE_INCOMPLETE')
        panel=tmp/'panel'
        (panel/'krx_source').mkdir(parents=True)
        with ZipFile(archive) as z, ZipFile(BytesIO(proof)) as p:
            shared=z.read('shared_panel.json')
            if shared!=p.read('checkpoint/shared_panel.json'):
                raise ValueError('SOURCE_AND_ISSUER_PROOF_PANEL_MISMATCH')
            (panel/'shared_panel.json').write_bytes(shared)
            for (date,ep),(b,m,*_) in slots.items():
                (panel/'krx_source'/f'{ep}_{date}.json').write_bytes(b)
                (panel/'krx_source'/f'{ep}_{date}.meta.json').write_bytes(m)
            old_input=json.loads(p.read('analysis/financial_input.json'))
            fin=json.loads(p.read('analysis/issuer.json'))
            previous=json.loads(p.read('analysis/selection.json'))
            old_pool=json.loads(p.read('analysis/pool.json'))
        if market_risk:
            from work_krx_minrisk import market_observations
            codes=[r['ticker'] for r in fin['researched']+fin['excluded']]
            write(out/'market_observation.json',market_observations(raw,codes,ASOF))
        calls=[]
        def recorded(inp,root,checkpoint,env,bridge):
            if inp!=old_input or env.get('DART_API_KEY'):
                raise ValueError('OFFLINE_FINANCIAL_COHORT_OR_SECRET_MISMATCH')
            calls.append(1)
            return fin
        # Do not make a provider request, run DART bridge or send anything.
        with patch.object(analysis,'collect',recorded), patch.dict(os.environ,{'DART_API_KEY':''}):
            analysis.run(ASOF,panel,out/'analysis',tmp/'issuer')
        r=analysis.read(out/'analysis'/'proof.json')
        actual=analysis.read(out/'analysis'/'selection.json')
        pool=analysis.read(out/'analysis'/'pool.json')
        native=analysis.read(out/'analysis'/'selection_native.json')
        safe=research_selection(previous,fin)
        evidence=analysis.read(out/'analysis'/'public_statement_evidence.json')
        if (len(calls)!=1 or r['raw_market_symbols']!=original['raw_market_symbols']
            or r['png_verified']!=original['png_verified']
            or {c['code'] for c in pool['candidates']}!={c['code'] for c in old_pool['candidates']}
            or native!=previous or actual!=safe or r['telegram_sends']!=0
            or actual['trade_approved'] is not False
            or r['operational_status']!='HOLD_FINANCIAL_UNVERIFIED'
            or any(row['annual'] is not None or row['interim'] is not None for row in evidence['rows'])):
            raise ValueError('CLOSED_REPLAY_OUTPUT_MISMATCH')
        result=dict(asof=ASOF,status='OFFLINE_LATEST_FULL_REPLAY_COMPLETE',source_run=ANCHOR_RUN,
            source_artifact=ANCHOR_ARTIFACT,source_sha256=ANCHOR_DIGEST[7:],issuer_artifact=PROOF_ID,
            issuer_sha256=PIN,raw_slots_reused=len(slots),krx_http_requests=0,dart_http_requests=0,
            issuer_observations_reused=len(fin['researched'])+len(fin['excluded']),
            raw_statement_payloads_available=False,financial_data_complete=False,
            trade_approved=False,telegram_sends=0,production_applied=False,
            analysis=r)
        write(out/'replay_summary.json',result)
        print(json.dumps(result,ensure_ascii=False))

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--market-risk',action='store_true')
    a=p.parse_args()
    client=GitHub(os.environ['GH_TOKEN']);now=datetime.now(timezone.utc)
    run=client.call(f'actions/runs/{ANCHOR_RUN}')
    if not run_matches(run,now,-1):raise ValueError('ANCHOR_RUN_UNTRUSTED')
    def get(aid,pin,runid):
        item=client.call(f'actions/artifacts/{aid}')
        w=item.get('workflow_run',{})
        if item.get('digest')!='sha256:'+pin or w.get('id')!=runid or w.get('head_sha')!=run['head_sha'] or w.get('head_branch')!=BRANCH:
            raise ValueError('ARTIFACT_IDENTITY_MISMATCH')
        return verified_zip(client,item)
    raw=get(ANCHOR_ARTIFACT,ANCHOR_DIGEST[7:],ANCHOR_RUN)
    proof=get(PROOF_ID,PIN,RUN_ID)
    replay(raw,proof,a.out,a.market_risk)
    if os.getenv('WORK_KEEP_VERIFIED_TEMP')=='1':
        root=Path(os.environ['RUNNER_TEMP'])
        (root/'work-original.zip').write_bytes(raw)
        (root/'work-prior.zip').write_bytes(proof)

if __name__=='__main__':main()
