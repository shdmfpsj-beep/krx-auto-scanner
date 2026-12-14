"""Read-only Actions checkpoint catalog, selective KRX fetch, shared raw panel.
This is a distinct no-send source, not a native production delivery receipt.
"""
import json
import os
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from time import monotonic
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from c3_operating_recovery import GitHub
from c3_source_archive import ENDPOINTS, LiveKRX, expected_sessions, verified_zip, write, exclusive_bytes, validate_payloads
from nextgen_checkpoint_catalog import from_github, trusted_run, trusty_artifact, read_origin
from nextgen_resume_source import collect_resumed, approved_capture_start
from recover_official_panel import inspect, continuity

BRANCH='work/krx-incremental-stability-20261211'
WORKFLOW='.github/workflows/work_krx_incremental_validation.yml'
INITIAL=((48184276951,16229652843,'b4410f191297e8130b14cf5ddc2b39f2d9802d5c0db21696b28daed9f69a3be4'),
         (48427670963,16346718648,'992fc0ff149e85a6086d18721bf65dd32da0c3c335ba87aaa72da2d185afd383'))
KST=ZoneInfo('Asia/Seoul')
# Anchor survives unrelated offline audit pushes; expires naturally.
ANCHOR_RUN=48733916118
ANCHOR_ARTIFACT=16496083532
ANCHOR_DIGEST='sha256:af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50'

DEC11_RUN=48969931306
DEC11_ARTIFACT=16614986547
DEC11_DIGEST='sha256:4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7'

def run_matches(r, cutoff, current_id):
    try:
        return (r['path']==WORKFLOW and r['head_branch']==BRANCH
                and r['repository']['full_name']==r['head_repository']['full_name']=='shdmfpsj-beep/krx-auto-scanner'
                and r['event'] in ('push','workflow_dispatch')
                and (r['status']=='completed' or r['id']==current_id)
                and datetime.fromisoformat(r['created_at'])<=cutoff)
    except (KeyError,TypeError,ValueError):
        return False

def work_pins(client, asof, cutoff, materialize, current_id, attempt):
    # Search the single validation workflow, not arbitrary branch artifacts.
    current=client.call(f'actions/runs/{current_id}')
    if not run_matches(current,cutoff,current_id): raise ValueError('CURRENT_WORKFLOW_NOT_TRUSTED')
    workflow_id=current['workflow_id']
    if type(workflow_id) is not int or workflow_id<=0: raise ValueError('WORKFLOW_ID_INVALID')
    listing=client.call(f'actions/workflows/{workflow_id}/runs?branch='+BRANCH+'&per_page=20')
    rows=listing.get('workflow_runs')
    if not isinstance(rows,list):
        raise ValueError('WORK_RUN_CATALOG_MISSING')
    # Audit-only pushes must not evict the latest established source checkpoint.
    # Scan up to 20 recent runs; the verified initial anchor also gives a
    # bounded recovery route when the first successful checkpoint ages out.
    rows=rows[:20]
    if asof=='20261214' and not any(r.get('id')==DEC11_RUN for r in rows):
        rows.append(client.call(f'actions/runs/{DEC11_RUN}'))
    if not any(r.get('id')==ANCHOR_RUN for r in rows) and '20261210' in expected_sessions(asof)[-6:]:
        rows.append(client.call(f'actions/runs/{ANCHOR_RUN}'))
    result=[]
    expected={(d,e) for d in expected_sessions(asof) for e in ENDPOINTS.values()}
    covered={}
    for r in rows:
        if not run_matches(r,cutoff,current_id): continue
        listing=client.call(f"actions/runs/{r['id']}/artifacts?per_page=100")
        arts=listing['artifacts']
        if listing.get('total_count',len(arts))!=len(arts): raise ValueError('CHECKPOINT_ARTIFACT_PAGE_INCOMPLETE')
        for item in arts:
            name=item.get('name','')
            prefix=f"c3-work-krx-checkpoint-{r['id']}-"
            if not name.startswith(prefix) or not name[len(prefix):].isdigit(): continue
            if r['id']==current_id and int(name[len(prefix):])>=attempt: continue
            if item.get('expired') is not False: continue
            w=item.get('workflow_run') or {}
            if w.get('id')!=r['id'] or w.get('head_sha')!=r['head_sha'] or w.get('head_branch')!=BRANCH:
                raise ValueError('WORK_ARTIFACT_RUN_MISMATCH')
            if not datetime.fromisoformat(item['created_at'])<=cutoff<datetime.fromisoformat(item['expires_at']):
                continue
            if item['id']==DEC11_ARTIFACT and (r['id']!=DEC11_RUN or item['digest']!=DEC11_DIGEST):
                raise ValueError('DEC11_ARTIFACT_DIGEST_MISMATCH')
            if item['id']==ANCHOR_ARTIFACT and item['digest']!=ANCHOR_DIGEST:
                raise ValueError('ANCHOR_ARTIFACT_DIGEST_MISMATCH')
            path=materialize(item)
            pin=item['digest'].removeprefix('sha256:')
            from zipfile import ZipFile
            with ZipFile(path) as z: receipt=json.loads(z.read('receipt.json'))
            origin=receipt['asof']
            if origin>asof or origin not in expected_sessions(asof)[-6:]: continue
            rec, slots=inspect(path,pin,'krx_live_attempt/',origin,work_checkpoint=True)
            if int(rec['run_id'])!=r['id'] or int(rec['run_attempt'])!=int(name[len(prefix):]):
                raise ValueError('CHECKPOINT_RECEIPT_RUN_MISMATCH')
            kind='work_complete' if rec['status']=='COMPLETE' else 'work_partial'
            usable={k:v[3] for k,v in slots.items() if k in expected}
            if any(k in covered and covered[k]!=v for k,v in usable.items()):
                raise ValueError('CHECKPOINT_OVERLAP_CONFLICT')
            if usable.keys()<=covered.keys():
                continue
            covered.update(usable)
            result.append((kind,origin,pin,str(item['id']),str(path)))
        # A full target panel is enough; otherwise older partial runs may
        # still contain one target market, so do not stop at 118 slots.
        if expected<=covered.keys():
            break
    return result

def initial_pins(client, cutoff, materialize):
    result=[]
    for run_id, aid, pin in INITIAL:
        r=client.call(f'actions/runs/{run_id}')
        if not trusted_run(r,cutoff): raise ValueError('INITIAL_NATIVE_RUN_NOT_TRUSTED')
        rows=client.call(f'actions/runs/{run_id}/artifacts?per_page=100')['artifacts']
        matches=[x for x in rows if x['id']==aid]
        if len(matches)!=1 or not trusty_artifact(r,matches[0],cutoff) or matches[0]['digest']!='sha256:'+pin:
            raise ValueError('INITIAL_NATIVE_ARTIFACT_NOT_AVAILABLE')
        path=materialize(matches[0])
        kind, origin=read_origin(path,pin)
        result.append((kind,origin,pin,str(aid),str(path)))
    return result

def restore_analysis_panel(asof, panel, root):
    """Reproduce the native collector contract, including immutable raw files."""
    panel, root = Path(panel), Path(root)
    doc=json.loads((panel/'shared_panel.json').read_bytes())
    if (doc.get('schema')!='C3_WORK_SHARED_RAW_PANEL_V1' or doc.get('asof')!=asof
            or doc.get('trade_approved') is not False or doc['source'].get('delivery_authorized') is not False):
        raise ValueError('ANALYSIS_PANEL_DATE_OR_AUTHORIZATION')
    days=expected_sessions(asof)
    data,files={},{}
    for day in days:
        for ep in ENDPOINTS.values():
            name=ep+'_'+day
            raw=(panel/'krx_source'/(name+'.json')).read_bytes()
            meta_raw=(panel/'krx_source'/(name+'.meta.json')).read_bytes()
            meta=json.loads(meta_raw)
            if (meta.get('sha256')!=sha256(raw).hexdigest() or meta.get('asof')!=day
                or meta.get('endpoint')!=ep or meta.get('file')!=name+'.json'
                or meta.get('source_url')!='https://data-dbg.krx.co.kr/svc/apis/sto/'+ep+'?basDd='+day
                or meta.get('http_status')!=200):
                raise ValueError('PANEL_MEMBER_PIN_MISMATCH')
            rows=json.loads(raw)['OutBlock_1']
            if len(rows)!=meta.get('rows') or datetime.fromisoformat(meta['observed_at_utc']).utcoffset() is None:
                raise ValueError('PANEL_ROW_COUNT_OR_TIMESTAMP')
            data[day,ep]=rows
            files[name+'.json']=raw
            files[name+'.meta.json']=meta_raw
    verification=validate_payloads(data,days)
    provenance={**doc['source'],'verification':verification}
    for name,binary in files.items():
        exclusive_bytes(root/'krx_source'/name,binary)
    write(root/'krx_source_manifest.json',dict(schema='C3_VERIFIED_RAW_SOURCE_V1',
         **provenance,session_dates=days,files=[dict(file=n,sha256=sha256(b).hexdigest()) for n,b in sorted(files.items())]))
    return data,provenance


def snapshot_receipt(asof,root,complete):
    write(root/'receipt.json',dict(schema='C3_WORK_KRX_CHECKPOINT_V1',asof=asof,
        status='COMPLETE' if complete else 'PARTIAL',run_id=os.environ.get('GITHUB_RUN_ID','0'),
        run_attempt=os.environ.get('GITHUB_RUN_ATTEMPT','1'),delivery_authorized=False,
        regular_session_certified=False,corporate_actions_certified=False))

def collect_panel(asof, root, *, client, key, now, offline=False, download=verified_zip):
    if now.utcoffset() is None:
        raise ValueError('ASOF_CUTOFF_TIMEZONE_REQUIRED')
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    if now<approved_capture_start(asof) and not offline:
        write(root/'gate.json',dict(asof=asof,state='WAIT_FOR_NEXT_CALENDAR_DAY_0800_KST',
             checked_at=now.isoformat(),krx_requests=0,delivery_authorized=False))
        raise ValueError('WAIT_FOR_NEXT_CALENDAR_DAY_0800_KST')
    started=monotonic()
    with TemporaryDirectory(prefix='c3-work-pins-') as tmp:
        downloaded={}
        def materialize(item):
            ident=item['id']
            if ident not in downloaded:
                raw=download(client,item)
                if len(raw)!=item['size_in_bytes'] or 'sha256:'+sha256(raw).hexdigest()!=item['digest']:
                    raise ValueError('ARTIFACT_SIZE_OR_DIGEST_MISMATCH')
                p=Path(tmp)/f'{ident}.zip'; p.write_bytes(raw); downloaded[ident]=p
            return downloaded[ident]
        pins=work_pins(client,asof,now,materialize,int(os.environ.get('GITHUB_RUN_ID','0')),
                       int(os.environ.get('GITHUB_RUN_ATTEMPT','1')))
        days=expected_sessions(asof)
        expected={(d,e) for d in days for e in ENDPOINTS.values()}
        found={}
        def scan(archive_pins):
            for kind,origin,pin,ident,path_z in archive_pins:
                _, slots=inspect(Path(path_z),pin,'krx_source/' if kind=='complete' else 'krx_live_attempt/',
                                  origin,work_checkpoint=kind.startswith('work_'))
                for slot,entry in slots.items():
                    if slot not in expected: continue
                    if entry[4]>now or (slot in found and found[slot]!=entry[3]):
                        raise ValueError('CHECKPOINT_OVERLAP_CONFLICT_OR_FUTURE')
                    found[slot]=entry[3]
        scan(pins)
        if any(d!=asof for d,e in expected-set(found)):
            if asof=='20261210':
                native=initial_pins(client,now,materialize)
            else:
                native,_=from_github(asof,now,client,materialize)
            scan(native);pins+=native
        missing=sorted(expected-set(found))
        write(root/'preflight.json',dict(asof=asof,verified_slots=len(found),missing=missing,
            archive_ids=[p[3] for p in pins],krx_requests=0,delivery_authorized=False))
        if offline: return
        # Never accidentally fall back to a whole fresh history request.
        if any(d!=asof for d,e in missing):
            raise ValueError('HISTORICAL_SLOT_MISSING_RESTORE_BEFORE_NEW_FETCH')
        diagnostics=dict(requests=[])
        live=LiveKRX(key,root/'krx_live_attempt',diagnostics)
        if os.getenv('WORK_SINGLE_ATTEMPT')=='1':
            # The upstream LiveKRX calls pause only between failed attempts.
            # Use a bounded provider attempt per missing market during outages.
            def stop_retry(_):
                raise ValueError('KRX_TRANSPORT_RETRY_DEFERRED')
            live.pause=stop_retry
        complete=False
        try:
            payloads, provenance=collect_resumed(asof,root,pins,now,live)
            verify={m:continuity(payloads[days[-2],ep],payloads[asof,ep])
                    for m,ep in ENDPOINTS.items()}
            write(root/'continuity.json',verify)
            complete=True
        finally:
            snapshot_receipt(asof,root,complete)
            from work_krx_diagnostics import transport
            for request in diagnostics['requests']: request['classification']=transport(request)
            write(root/'transport.json',dict(asof=asof,
                actual_http_attempts=sum(len(x['attempts']) for x in diagnostics['requests']),
                requested_slots=len(diagnostics['requests']),requests=diagnostics['requests'],
                seconds=round(monotonic()-started,3),delivery_authorized=False))
        # Explicit shared panel metadata, no price rewriting or authorization.
        write(root/'shared_panel.json',dict(schema='C3_WORK_SHARED_RAW_PANEL_V1',asof=asof,
              source=provenance,continuity=verify,trade_approved=False,orders_enabled=False,
              regular_session_certified=False,corporate_actions_certified=False))
    return payloads, provenance

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--asof',required=True);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--offline',action='store_true');a=p.parse_args()
    collect_panel(a.asof,a.root,client=GitHub(os.environ['GH_TOKEN']),key=os.environ.get('KRX_AUTH_KEY',''),
                  now=datetime.now(KST),offline=a.offline)
