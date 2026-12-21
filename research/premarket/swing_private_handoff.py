"""Private, non-delivering handoff for the existing SWING engine.

No acquisition, credential changes, ranking changes, public artifacts or sends.
Inputs come from the already authorized producer. Missing official evidence is
PENDING, never CASH. Storage is injected; a read-back must match every write.
"""
import hashlib
import io
import json
import re
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

MARKETS = {'KOSPI': 'stk_bydd_trd', 'KOSDAQ': 'ksq_bydd_trd'}
KST = ZoneInfo('Asia/Seoul')
MAX_BYTES = 100_000_000


def require(flag, label):
    if not flag:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def date(value):
    require(isinstance(value, str) and re.fullmatch(r'\d{8}', value), 'DATE_FORMAT')
    return datetime.strptime(value, '%Y%m%d').replace(tzinfo=KST)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                       separators=(',', ':')) + '\n').encode()


def safe_zip(payload):
    require(len(payload) <= MAX_BYTES, 'ZIP_TOO_LARGE')
    z = zipfile.ZipFile(io.BytesIO(payload))
    names = z.namelist()
    require(len(names) == len(set(names)) and all(not Path(n).is_absolute()
            and '..' not in Path(n).parts and '\\' not in n for n in names),
            'ZIP_UNSAFE_PATH')
    require(sum(i.file_size for i in z.infolist()) <= 400_000_000, 'ZIP_EXPANDED_SIZE')
    require(z.testzip() is None, 'ZIP_CORRUPT')
    return z


def packed(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, content in sorted(entries.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            z.writestr(info, content)
    return buffer.getvalue()


def checked_write(store, name, payload):
    """put_once must refuse differently populated slots; read back actual bytes."""
    require(re.fullmatch(r'[A-Za-z0-9_.-]+', name) and name not in ('.', '..'), 'NAME')
    store.put_once(name, payload)
    require(store.read(name) == payload, 'PRIVATE_READBACK_MISMATCH')
    return sha(payload)


class DirectoryStore:
    """Local private test/recovery path ONLY; not durable runner storage."""
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
    def read(self, name):
        return (self.root / name).read_bytes()
    def put_once(self, name, payload):
        path = self.root / name
        try:
            with path.open('xb') as f:
                f.write(payload)
        except FileExistsError:
            require(path.read_bytes() == payload, 'PRIVATE_OVERWRITE_FORBIDDEN')


def read_rows(z, name, day, market):
    from c3_source_archive import check_rows
    payload = z.read(name)
    rows = json.loads(payload)['OutBlock_1']
    check_rows(rows, day, market)
    return payload, rows


def read_market(payload, expected_sha, expected_dates, *, source_only=False):
    """Validate every source member and preserve its exact original bytes."""
    require(sha(payload) == expected_sha, 'MARKET_HASH')
    with safe_zip(payload) as z:
        manifest = json.loads(z.read('krx_source_manifest.json'))
        days = manifest['session_dates']
        require(days == expected_dates and len(days) == 60 and days == sorted(set(days))
                and manifest['asof'] == days[-1] and manifest['verification']['valid'] is True,
                'MARKET_SESSIONS')
        if not source_only:
            audit = json.loads(z.read('entry_geometry_audit.json'))
            outcome = json.loads(z.read('execution_outcome.json'))
            require(audit['asof'] == outcome['asof'] == days[-1]
                    and outcome['program_status'] == 'COMPLETED', 'C3_PRODUCER_NOT_COMPLETE')
        entries = {}
        hashes = {v['file']: v['sha256'] for v in manifest['files']}
        require(len(hashes) == len(manifest['files']), 'MANIFEST_DUPLICATE')
        for day in days:
            seen = set()
            for market, endpoint in MARKETS.items():
                name = f'{endpoint}_{day}.json'
                raw, rows = read_rows(z, 'krx_live_attempt/' + name, day, market)
                require(sha(raw) == hashes[name], 'MEMBER_HASH')
                codes = {r['ISU_CD'] for r in rows}
                require(not (seen & codes), 'CROSS_MARKET_DUPLICATE')
                seen |= codes
                entries[name] = raw
        return entries


def stage_source(prior, prior_sha, raw_delta, delta_sha, day, store, *, now=None):
    """59 verified existing sessions + exactly two new KRX responses.

    Returns an explicitly raw-only archive for the existing C3 producer.
    It does NOT invent a C3 execution outcome, entry plan or regular-session
    certificate. The raw delta is persisted before any downstream analysis.
    """
    from c3_source_archive import expected_sessions, validate_payloads
    now = now or datetime.now(KST)
    require(now.tzinfo is not None and now.astimezone(KST) >= date(day)+timedelta(days=1,hours=8), 'PRE_0800')
    require(sha(raw_delta) == delta_sha, 'DELTA_HASH')
    expected = expected_sessions(day)
    with safe_zip(prior) as p:
        prev = json.loads(p.read('krx_source_manifest.json'))['session_dates']
    require(prev[1:] == expected[:-1] and prev[-1] < day, 'DELTA_NOT_NEXT_SESSION')
    old = read_market(prior, prior_sha, prev)
    fresh = {}
    with safe_zip(raw_delta) as z:
        require(set(z.namelist()) == {f'{e}_{day}.json' for e in MARKETS.values()}, 'DELTA_MEMBERS')
        for market, endpoint in MARKETS.items():
            name = f'{endpoint}_{day}.json'
            raw, _ = read_rows(z, name, day, market)
            fresh[name] = raw
    checked_write(store, f'SWING_RAW_{day}.zip', raw_delta)
    files = {name: old[name] if name in old else fresh[name]
             for d in expected for e in MARKETS.values() for name in (f'{e}_{d}.json',)}
    payloads = {(d,e):json.loads(files[f'{e}_{d}.json'])['OutBlock_1']
                for d in expected for e in MARKETS.values()}
    verification = validate_payloads(payloads, expected)
    for d in expected:
        a,b = (set(r['ISU_CD'] for r in payloads[d,e]) for e in MARKETS.values())
        require(not a & b, 'CROSS_MARKET_DUPLICATE')
    manifest = dict(asof=day, session_dates=expected,
                    files=[dict(file=n, sha256=sha(b)) for n,b in files.items()],
                    verification=verification, previous_sha256=prior_sha,
                    raw_delta_sha256=delta_sha, source_only=True,
                    trade_approved=False, delivery_authorized=False)
    data = packed({'krx_source_manifest.json':json_bytes(manifest),
                   **{'krx_live_attempt/'+n:b for n,b in files.items()}})
    checked_write(store, f'SWING_SOURCE_{day}.zip', data)
    return data


def complete_daily(*, source, market, request, private_baseline, download, fetch, store, now=None):
    """Continue after the real C3 producer emits same-date audited market ZIP.

    Same-run operation: persist market; join the existing certified session and
    sector deltas; call unchanged scan/pool/weekly/preview; preserve PNG+receipt.
    Storage failure prevents advancing; independently certified inputs missing
    => caller displays DATA_PENDING. No live delivery function is called.
    Uses the actual archive bytes, not a fabricated GitHub artifact ID.
    """
    from v3_daily_join import increment
    from v3_market_scan import scan
    from swing_pool import pool, render
    from swing_cards import extend_weekly, preview
    day = request['asof']
    now = now or datetime.now(KST)
    require(now.tzinfo is not None and now.astimezone(KST)>=date(day)+timedelta(days=1,hours=8), 'PRE_0800')
    require(request['trade_approved'] is False and request['delivery_authorized'] is False, 'NO_SEND_ONLY')
    delta = request['deltas'][-1]
    dates = delta['session_dates']
    require(delta['asof']==day and dates[-1]==day, 'REQUEST_DATE')
    with safe_zip(source) as z:
        declared = json.loads(z.read('krx_source_manifest.json'))
        require(declared.get('source_only') is True, 'RAW_SOURCE_ONLY')
    actual = read_market(market, delta['market_sha256'], dates)
    raw = read_market(source, sha(source), dates, source_only=True)
    require(actual == raw, 'C3_RAW_BYTES_DIFFER')
    # A regular-session receipt may be anchored either to the private source
    # or to the actual full market producer ZIP, never a guessed ID/digest.
    require(delta['raw_sha256'] in (sha(source),sha(market)), 'CERTIFICATE_SOURCE_HASH')
    checked_write(store, f'SWING_MARKET_{day}.zip', market)
    idx, history = increment(private_baseline, request['deltas'], download, now=now)
    require(idx['asof']==day and idx['dates']==dates[-40:]
            and idx['price_set']==delta['raw_sha256'] and idx['history']==sha(history), 'DAILY_BRIDGE_SCOPE')
    name = f'V3_session_classification_{day}.json'
    blob = download(name)
    require(sha(blob)==delta['issuer_snapshot_sha256'], 'SESSION_SNAPSHOT_HASH')
    snapshot = json.loads(blob)
    require(snapshot['asof']==day and snapshot['source_sha256']==idx['price_set']
            and snapshot['trade_approved'] is False and snapshot['delivery_authorized'] is False,
            'SESSION_SNAPSHOT_SCOPE')
    require(all(snapshot.get(k) is True for k in
                ('regular_session_certified','duplicate_scope_verified','source_complete')), 'MARKET_EVIDENCE_PENDING')
    candidates = snapshot['candidate_disposition']
    require(len({r['code'] for r in candidates})==len(candidates), 'DUPLICATE_DISPOSITION')
    scored = dict(asof=day,source_sha256=idx['price_set'],rows=[
        dict(code=r['code'],bucket=r['bucket'],points={'sector':None}) for r in candidates])
    quarter = {}
    if request.get('reuse_quarter_20261218') is True:
        q = fetch(17316735542)
        require(sha(q)=='c33ebe47e22f95c2582dd8f186f3317262bb08ebc4c25de38a318bbaaa7453cc', 'QUARTER_HASH')
        with safe_zip(q) as z:
            quarter = json.loads(z.read('quarter.json'))
    counts, tech = scan(io.BytesIO(market))
    require(counts['asof']==day, 'SCAN_DATE')
    records,stats = pool(io.BytesIO(market),tech,day,history,scored,snapshot,now=now,quarter=quarter)
    require(stats['matches']==counts['raw_patterns'], 'SCAN_POOL_MATCH')
    screen = render(records,stats,day)
    require(screen.count('<article')==len(records), 'HTML_COUNT')
    extend_weekly(records,fetch,request['deltas'],private_fetch=store.read)
    with tempfile.TemporaryDirectory() as out:
        preview(records,stats,day,out)
        images = {p.name:p.read_bytes() for p in Path(out).glob('*.png')}
        top = sorted((r for r in records if r.get('technical_rank')),key=lambda r:r['technical_rank'])
        require(len(top)==stats['technical_top']<=5 and
                set(images)=={f"SWING_{day}_{i}_{r['code']}.png" for i,r in enumerate(top,1)},'PNG_COUNT')
        require(all(v.startswith(b'\x89PNG\r\n\x1a\n') for v in images.values()),'PNG_SIGNATURE')
        png_zip = packed(images)
        png_sha = checked_write(store,f'SWING_PNG_{day}.zip',png_zip)
    provenance = dict(asof=day,source_sha256=sha(source),market_sha256=sha(market),
                      technical_top=stats['technical_top'],formal_top=stats['top'],
                      png_sha256=png_sha,images={k:sha(v) for k,v in images.items()},
                      delivered=0,trade_approved=False,delivery_authorized=False,
                      status='PRIVATE_PREVIEW_READY')
    checked_write(store,f'SWING_RESULT_{day}.zip',packed({
        'receipt.json':json_bytes(provenance),
        'request.json':json_bytes(request),
        'result.json':json_bytes(dict(asof=day,counts=counts,stats=stats,rows=records)),
        'result.html':screen.encode()}))
    return provenance


class PinnedDriveStore:
    """Optional transport for separately approved, pre-created private slots.

    The runner supplies short-lived authorized token and slot configuration.
    This never creates files, changes permissions or requests credentials.
    A slot is writable only while its digest is the approved empty template.
    Serial execution/concurrency lock is required; do not run competing writers.
    """
    def __init__(self, token, slots, owner_email, writer_email):
        require(bool(token) and owner_email != writer_email, 'STORE_CONFIG')
        self.token, self.slots = token, slots
        self.owner_email, self.writer_email = owner_email, writer_email

    def _call(self, path, body=None, raw=False):
        import urllib.request
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args):
                return None
        request = urllib.request.Request('https://www.googleapis.com/'+path, data=body,
            method='PATCH' if body is not None else 'GET',
            headers={'Authorization':'Bearer '+self.token,'Content-Type':'application/zip'})
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=45) as response:
                data = response.read(MAX_BYTES+1)
        except Exception:
            # Avoid leaking credentialed URLs or account metadata to public logs.
            raise ValueError('PRIVATE_DRIVE_IO_FAILED') from None
        require(len(data)<=MAX_BYTES,'PRIVATE_DRIVE_SIZE')
        return data if raw else json.loads(data)

    def _inspect(self, name):
        slot = self.slots[name]
        fid = slot['id']
        require(re.fullmatch('[A-Za-z0-9_-]{10,200}',fid) and sha(fid.encode())==slot['id_sha256'], 'SLOT_PIN')
        path='drive/v3/files/'+fid
        info=self._call(path+'?fields=id,name,trashed,sha256Checksum,capabilities(canEdit),permissions(type,role,emailAddress)')
        require(info['id']==fid and info['name']==name and not info['trashed']
                and info['capabilities']['canEdit'], 'SLOT_IDENTITY')
        permissions=info['permissions']
        require(len(permissions)==2 and all(p['type']=='user' for p in permissions)
                and {(p['role'],p.get('emailAddress')) for p in permissions}==
                    {('owner',self.owner_email),('writer',self.writer_email)}, 'SLOT_AUDIENCE')
        require(re.fullmatch('[a-f0-9]{64}',info['sha256Checksum']), 'SLOT_CHECKSUM')
        return path,info['sha256Checksum']

    def read(self, name):
        path,expected=self._inspect(name)
        data=self._call(path+'?alt=media',raw=True)
        require(sha(data)==expected,'SLOT_READ_HASH')
        return data

    def put_once(self, name, payload):
        path,old=self._inspect(name)
        target=sha(payload)
        if old==target:
            return
        require(old==self.slots[name]['empty_sha256'],'PRIVATE_OVERWRITE_FORBIDDEN')
        self._call('upload/'+path+'?uploadType=media&fields=id',body=payload)
        require(self._inspect(name)==(path,target),'SLOT_PERSIST_HASH')


def build_private_market(source, request, download, *, now=None):
    """Run the real existing C3 technical producer on the saved private source.

    The completed outcome below is explicitly the *technical* stage only,
    not legacy C3 live execution, financial approval, or Telegram delivery.
    Duplicate/expiry fields are copied only from an independently verified,
    same-source daily evidence snapshot; no new issuer research is performed.
    """
    from c3_nextgen_shadow import normalize_payloads
    from c3_nextgen_operating import build
    day = request['asof']
    delta = request['deltas'][-1]
    days = delta['session_dates']
    require(day==delta['asof']==days[-1] and delta['raw_sha256']==sha(source)
            and request['trade_approved'] is False and request['delivery_authorized'] is False,
            'PRODUCER_SCOPE')
    files = read_market(source,sha(source),days,source_only=True)
    snap_bytes=download(f'V3_session_classification_{day}.json')
    require(sha(snap_bytes)==delta['issuer_snapshot_sha256'],'SESSION_SNAPSHOT_HASH')
    snap=json.loads(snap_bytes)
    require(snap['asof']==day and snap['source_sha256']==sha(source)
            and snap['trade_approved'] is False and snap['delivery_authorized'] is False
            and all(snap.get(k) is True for k in
                   ('regular_session_certified','duplicate_scope_verified','source_complete')),
            'MARKET_EVIDENCE_PENDING')
    history=snap['history']
    blocked=history['blocked']
    require(history['verified'] is True and history['sessions']==days[-21:-1]
            and len(blocked)==len(set(blocked)) and
            all(re.fullmatch('[0-9A-Z]{6}',c) for c in blocked), 'DUPLICATE_SCOPE')
    end=datetime.fromisoformat(snap['expiry'])
    current=now or datetime.now(KST)
    require(end.tzinfo is not None and end.astimezone(KST).strftime('%Y%m%d')>day
            and end.astimezone(KST).strftime('%H:%M:%S')=='15:30:00'
            and current<end, 'SIGNAL_EXPIRED')
    payloads={(d,e):json.loads(files[f'{e}_{d}.json'])['OutBlock_1']
              for d in days for e in MARKETS.values()}
    series,_,latest,_=normalize_payloads(payloads,days)
    require(bool(series) and len({c for _,c,_ in latest})==len(latest), 'NATIVE_SERIES')
    geometry,_,summary=build(series,sha(source),snap['expiry'],blocked)
    require(geometry['asof']==day==summary['asof']
            and geometry['entry_valid_until']==snap['expiry']
            and len({r['code'] for r in geometry['candidates']})==len(geometry['candidates']),
            'NATIVE_RESULT_SCOPE')
    with safe_zip(source) as z:
        manifest=json.loads(z.read('krx_source_manifest.json'))
    manifest.update(source_only=False, technical_producer='existing_c3_nextgen_operating.build',
                    raw_source_sha256=sha(source))
    audit=dict(asof=day,sessions=20,blocked_codes=sorted(blocked),
               origin='verified_daily_history',trade_approved=False,delivery_authorized=False)
    outcome=dict(asof=day,program_status='COMPLETED',scope='PRIVATE_TECHNICAL_STAGE_ONLY',
                 operational_status='PREVIEW_ONLY',trade_approved=False,
                 delivery_authorized=False,telegram_photos_sent=0)
    return packed({'krx_source_manifest.json':json_bytes(manifest),
                   'entry_geometry_audit.json':json_bytes(geometry),
                   'duplicate_signal_audit.json':json_bytes(audit),
                   'execution_outcome.json':json_bytes(outcome),
                   'native_technical_summary.json':json_bytes(summary),
                   **{'krx_live_attempt/'+n:b for n,b in files.items()}})


def run_new_session(*, prior, prior_sha, raw_delta, delta_sha, day,
                    build_verified_request, private_baseline, download, fetch, store, now=None):
    """Connect the already authorized source/evidence producers in the same job.

    build_verified_request(source, day) must return genuine existing evidence
    (session, classification/duplicate history, sector delta; hashes included).
    If it cannot, stop after preserving RAW and SOURCE. Never substitute stale
    evidence or call the notification sender. All previous weekly artifact IDs
    remain real IDs returned by their authorized producer.
    """
    from copy import deepcopy
    src=stage_source(prior,prior_sha,raw_delta,delta_sha,day,store,now=now)
    request=deepcopy(build_verified_request(src,day))
    require(request['asof']==day and request['deltas'][-1]['raw_sha256']==sha(src),
            'CERTIFICATE_SOURCE_HASH')
    market=build_private_market(src,request,download,now=now)
    request['deltas'][-1]['market_sha256']=sha(market)
    # Current source is private bytes. No fabricated artifact ID.
    # Existing historical delta IDs are used only by the unchanged weekly module.
    return complete_daily(source=src,market=market,request=request,private_baseline=private_baseline,
                          download=download,fetch=fetch,store=store,now=now)
