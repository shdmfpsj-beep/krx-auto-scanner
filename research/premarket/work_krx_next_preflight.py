"""Offline rollover proof from the date-locked official checkpoint; no provider calls."""
import argparse
from hashlib import sha256
from pathlib import Path
from c3_source_archive import expected_sessions, ENDPOINTS, validate_payloads, write, verified_zip
from c3_operating_recovery import GitHub
from work_krx_checkpoint import ANCHOR_RUN, ANCHOR_ARTIFACT, ANCHOR_DIGEST, run_matches, BRANCH
from nextgen_resume_source import approved_capture_start
from recover_official_panel import inspect
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
import os

def preflight(path,pin,prefix,origin,target,work=True):
    r,slots=inspect(Path(path),pin,prefix,origin,work_checkpoint=work)
    old=expected_sessions(origin); new=expected_sessions(target)
    if old[1:]!=new[:-1] or new[-1]!=target:
        raise ValueError('EXPECTED_SINGLE_SESSION_ROLLOVER')
    expected={(d,e) for d in old for e in ENDPOINTS.values()}
    if set(slots)!=expected: raise ValueError('ANCHOR_NOT_COMPLETE')
    validate_payloads({k:v[2] for k,v in slots.items()},old)
    next_slots={(d,e) for d in new for e in ENDPOINTS.values()}
    missing=sorted(next_slots-set(slots))
    if set(missing)!={(target,e) for e in ENDPOINTS.values()}:
        raise ValueError('ROLLOVER_INVALID')
    return dict(origin=origin,target=target,anchor_sha256=pin,verified_slots=len(expected),
                reusable_slots=len(next_slots&set(slots)),dropped_slots=len(set(slots)-next_slots),
                missing=missing,approved_capture_start=approved_capture_start(target).isoformat(),
                actual_krx_requests=0,actual_dart_requests=0,telegram_sends=0,trade_approved=False,
                status='OFFLINE_PREFLIGHT_ONLY_NOT_NEW_MARKET_DATA')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    client=GitHub(os.environ['GH_TOKEN']);now=datetime.now(timezone.utc)
    run=client.call(f'actions/runs/{ANCHOR_RUN}')
    if not run_matches(run,now,-1): raise ValueError('ANCHOR_RUN_UNTRUSTED')
    items=client.call(f'actions/runs/{ANCHOR_RUN}/artifacts?per_page=100')['artifacts']
    matches=[x for x in items if x['id']==ANCHOR_ARTIFACT]
    if len(matches)!=1: raise ValueError('ANCHOR_UNAVAILABLE')
    item=matches[0];w=item['workflow_run']
    if item['digest']!=ANCHOR_DIGEST or w['head_sha']!=run['head_sha'] or w['id']!=ANCHOR_RUN or w['head_branch']!=BRANCH:
        raise ValueError('ANCHOR_IDENTITY_MISMATCH')
    blob=verified_zip(client,item)
    with TemporaryDirectory() as td:
        path=Path(td)/'anchor.zip';path.write_bytes(blob)
        result=preflight(path,ANCHOR_DIGEST[7:],'krx_live_attempt/','20261210','20261211')
        write(a.out,result)
        print(result)
