"""Proposed READ-ONLY opt-in consumer for a completed Work source artifact.
Not an authorization, and not a replacement for approval/selection.
"""
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from zoneinfo import ZoneInfo
from c3_source_archive import ENDPOINTS, expected_sessions, verified_zip, exclusive_bytes, validate_payloads
from c3_operating_recovery import GitHub
from recover_official_panel import inspect

WORKFLOW_ID=448989394
BRANCH='work/krx-incremental-stability-20261211'
PATH='.github/workflows/work_krx_incremental_validation.yml'
REPO='shdmfpsj-beep/krx-auto-scanner'

def shared_preview(asof, root, now, token, *, client=None, download=verified_zip):
    if now.utcoffset() is None or not token and client is None:
        raise ValueError('SHARED_PREVIEW_CUTOFF_OR_TOKEN_REQUIRED')
    client=client or GitHub(token)
    days=expected_sessions(asof)
    expected={(d,e) for d in days for e in ENDPOINTS.values()}
    runs=client.call(f'actions/workflows/{WORKFLOW_ID}/runs?branch={BRANCH}&status=completed&per_page=20')['workflow_runs']
    with TemporaryDirectory(prefix='c3-shared-preview-') as td:
        for r in runs[:6]:
            if (r.get('path')!=PATH or r.get('workflow_id')!=WORKFLOW_ID or r.get('head_branch')!=BRANCH
                or r.get('status')!='completed' or r.get('repository',{}).get('full_name')!=REPO
                or r.get('head_repository',{}).get('full_name')!=REPO
                or r.get('event') not in ('push','workflow_dispatch') or datetime.fromisoformat(r['created_at'])>now):
                continue
            listing=client.call(f"actions/runs/{r['id']}/artifacts?per_page=100")
            arts=listing['artifacts']
            if listing.get('total_count',len(arts))!=len(arts): raise ValueError('SHARED_ARTIFACT_PAGE_INCOMPLETE')
            for item in sorted(arts,key=lambda a:a['id'],reverse=True):
                prefix=f"c3-work-krx-checkpoint-{r['id']}-"
                name=item.get('name','')
                if not name.startswith(prefix) or not name[len(prefix):].isdigit() or item.get('expired') is not False: continue
                w=item['workflow_run']
                if (w['id']!=r['id'] or w['head_sha']!=r['head_sha'] or w['head_branch']!=BRANCH
                    or not datetime.fromisoformat(item['created_at'])<=now<datetime.fromisoformat(item['expires_at'])):
                    raise ValueError('SHARED_ARTIFACT_PROVENANCE')
                data=download(client,item)
                if len(data)!=item['size_in_bytes']:raise ValueError('SHARED_ARTIFACT_SIZE')
                p=Path(td)/f"{item['id']}.zip";p.write_bytes(data)
                with ZipFile(p) as z: rec=json.loads(z.read('receipt.json'))
                if rec['asof']!=asof or rec['status']!='COMPLETE':continue
                receipt,slots=inspect(p,item['digest'].removeprefix('sha256:'),'krx_live_attempt/',asof,work_checkpoint=True)
                if int(receipt['run_id'])!=r['id'] or int(receipt['run_attempt'])!=int(name[len(prefix):]):
                    raise ValueError('SHARED_RECEIPT_RUN_MISMATCH')
                if set(slots)!=expected or any(v[4]>now for v in slots.values()):
                    raise ValueError('SHARED_SOURCE_NOT_COMPLETE_OR_FUTURE')
                payloads={k:v[2] for k,v in slots.items()}
                integrity=validate_payloads(payloads,days)
                for (d,e),(raw,meta,*_) in slots.items():
                    exclusive_bytes(Path(root)/'krx_source'/f'{e}_{d}.json',raw)
                    exclusive_bytes(Path(root)/'krx_source'/f'{e}_{d}.meta.json',meta)
                return payloads,dict(source='WORK_SHARED_RAW_PREVIEW_ONLY',asof=asof,verification=integrity,
                          source_run_id=r['id'],artifact_id=item['id'],delivery_authorized=False)
    raise ValueError('EXACT_DATE_SHARED_PANEL_NOT_READY_NO_SEND')
