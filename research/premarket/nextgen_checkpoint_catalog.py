"""Bounded, read-only candidate selection for NEXTGEN archived KRX responses."""
from datetime import date, datetime, timedelta
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from zoneinfo import ZoneInfo
import json
import re

from c3_source_archive import ARTIFACT, ENDPOINTS, LIMIT, REPOSITORY, expected_sessions
from recover_official_panel import inspect

WORKFLOW = '.github/workflows/c3_top5_daily_telegram.yml'
WORKFLOW_ID = 420918398
KST = ZoneInfo('Asia/Seoul')
PIN = re.compile(r'sha256:[a-f0-9]{64}')
COMMIT = re.compile(r'[a-f0-9]{40}')
MAX_LOOKUPS = 6


def event_time(text):
    stamp=datetime.fromisoformat(text)
    if stamp.utcoffset() is None:
        raise ValueError('TIMEZONE_REQUIRED')
    return stamp


def trusted_run(r, cutoff):
    try:
        return (r['path']==WORKFLOW and r['workflow_id']==WORKFLOW_ID
            and r['repository']['full_name']==r['head_repository']['full_name']==REPOSITORY
            and r['status']=='completed' and r['head_branch']=='main'
            and r['event'] in ('workflow_dispatch','schedule') and COMMIT.fullmatch(r['head_sha'])
            and type(r['id']) is int and r['id']>0
            and event_time(r['created_at'])<=event_time(r['updated_at'])<=cutoff)
    except (KeyError,TypeError,ValueError):
        return False


def trusty_artifact(r, item, cutoff):
    try:
        w=item['workflow_run']
        return (item['name']==ARTIFACT and item['expired'] is False and PIN.fullmatch(item['digest'])
            and type(item['id']) is int and item['id']>0
            and type(item['size_in_bytes']) is int and 0<item['size_in_bytes']<=LIMIT
            and w['id']==r['id'] and w['head_sha']==r['head_sha'] and w['head_branch']=='main'
            and event_time(r['created_at'])<=event_time(item['created_at'])<=cutoff<event_time(item['expires_at']))
    except (KeyError,TypeError,ValueError):
        return False


def read_origin(path,pin):
    if path.stat().st_size>LIMIT:
        raise ValueError('ARCHIVE_TOO_LARGE')
    with path.open('rb') as f:
        if file_digest(f,'sha256').hexdigest()!=pin:
            raise ValueError('ARCHIVE_SHA_MISMATCH')
        f.seek(0)
        with ZipFile(f) as z:
            matches=[m for m in z.infolist() if m.filename=='receipt.json']
            if len(matches)!=1 or matches[0].file_size>1_000_000:
                raise ValueError('UNEXPECTED_RECEIPT_SHAPE')
            r=json.loads(z.read(matches[0]))
    asof=r.get('asof')
    if not isinstance(asof,str) or not re.fullmatch(r'\d{8}',asof):
        raise ValueError('EXPECTED_ORIGIN_SESSION')
    date.fromisoformat(asof)
    return ('partial' if r.get('stage')=='DATA_COLLECTION' else 'complete',asof)


def resolve(asof, cutoff, runs, artifacts_for, materialize):
    """Return strict primary-source pins, not coverage, eligibility or authorization.

    artifacts_for & materialize are caller-owned read-only GitHub operations.
    materialize receives only a whitelisted item checked against its native run;
    it may return a pre-existing sealed ZIP, avoiding duplicate downloads.
    """
    if cutoff.utcoffset() is None:
        raise ValueError('TIMEZONE_REQUIRED')
    window=expected_sessions(asof)
    expected={(d,e) for d in window for e in ENDPOINTS.values()}
    origin_window=set(window[-6:])
    cutoff_day=cutoff.astimezone(KST).date()
    recent=[r for r in runs if trusted_run(r,cutoff)
            and event_time(r['created_at']).astimezone(KST).date()>=cutoff_day-timedelta(days=9)]
    ordered=sorted(recent,key=lambda r:(event_time(r['created_at']),r['id']),reverse=True)
    accepted=[]; seen={}; checks=[]
    for run in ordered[:MAX_LOOKUPS]:
        listing=artifacts_for(run['id']); items=listing['artifacts']
        if listing.get('total_count',len(items))!=len(items):
            raise ValueError('NATIVE_ARTIFACT_PAGE_INCOMPLETE')
        usable=[a for a in items if trusty_artifact(run,a,cutoff)]
        if len(usable)>1:
            raise ValueError('AMBIGUOUS_ORIGINAL_ARTIFACT')
        if not usable:
            continue
        item=usable[0]; aid=str(item['id']); pin=item['digest'][7:]
        path=Path(materialize(item))
        if path.stat().st_size != item['size_in_bytes']:
            raise ValueError('ORIGINAL_ARCHIVE_LENGTH_MISMATCH')
        try:
            kind, origin=read_origin(path,pin)
            if origin not in origin_window:
                checks.append((aid,'NOT_RECENT_ORIGIN_SESSION'))
                continue
            _, slots=inspect(path,pin,'krx_source/' if kind=='complete' else 'krx_live_attempt/',origin)
        except (BadZipFile,KeyError,UnicodeError) as exc:
            # A corrupted genuine object should not become an invented cache hit.
            raise ValueError('NATIVE_ARCHIVE_NOT_READABLE') from exc
        if kind=='complete' and set(slots)!={(d,e) for d in expected_sessions(origin) for e in ENDPOINTS.values()}:
            raise ValueError('COMPLETE_ARCHIVE_MISSING_MARKET')
        selected={k:v for k,v in slots.items() if k in expected}
        for key, entry in selected.items():
            if entry[4]>cutoff or (key in seen and seen[key]!=entry[3]):
                raise ValueError('OVERLAP_CONFLICT_OR_FUTURE_CAPTURE')
        if set(selected)<=seen.keys():
            checks.append((aid,'NO_ADDITIONAL_DATED_SLOTS'))
            continue
        seen.update({k:v[3] for k,v in selected.items()})
        accepted.append((kind,origin,pin,aid,str(path)))
        if seen.keys()==expected:
            break
    return accepted, dict(asof=asof,source_state='RESEARCH_ONLY',verified_slots=len(seen),
        missing=[dict(date=d,market=m) for d,e in sorted(expected-seen.keys()) for m,ep in ENDPOINTS.items() if e==ep],
        accepted_artifact_ids=[a[3] for a in accepted],skipped_metadata_or_archives=checks,delivery_authorized=False)


def from_github(asof, cutoff, client, materialize):
    """Read existing run and artifact metadata with the existing GitHub client."""
    listing=client.call(
        'actions/workflows/'+str(WORKFLOW_ID)+'/runs?branch=main&status=completed&per_page=20')
    runs=listing.get('workflow_runs')
    if not isinstance(runs,list) or len(runs)>20:
        raise ValueError('NATIVE_RUN_METADATA_UNAVAILABLE')

    def artifact_listing(run_id):
        result=client.call('actions/runs/'+str(run_id)+'/artifacts?per_page=100')
        if not isinstance(result.get('artifacts'),list):
            raise ValueError('NATIVE_ARTIFACT_METADATA_UNAVAILABLE')
        return result

    return resolve(asof,cutoff,runs,artifact_listing,materialize)
