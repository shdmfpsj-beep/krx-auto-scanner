"""Research integration boundary for the unchanged NEXTGEN calculations."""
from datetime import date, datetime, time, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from c3_source_archive import ENDPOINTS, exclusive_bytes, expected_sessions, validate_payloads, write
from official_raw_resume import RawResumeCache
from recover_official_panel import inspect
from restore_krx_checkpoints import SCOPE

PREFIX = {'complete': 'krx_source/', 'partial': 'krx_live_attempt/',
          'work_complete': 'krx_live_attempt/', 'work_partial': 'krx_live_attempt/'}
UTC = ZoneInfo('UTC')
KST = ZoneInfo('Asia/Seoul')


def approved_capture_start(asof):
    import exchange_calendars as xc
    if not isinstance(asof, str) or not re.fullmatch(r'\d{8}', asof):
        raise ValueError('INVALID_CAPTURE_DATE')
    day = date.fromisoformat(asof)
    krx = xc.get_calendar('XKRX', start=str(day-timedelta(days=10)), end=str(day+timedelta(days=14)))
    if not krx.is_session(day.isoformat()):
        raise ValueError('CAPTURE_TARGET_NOT_TRADING_SESSION')
    # Capture policy is next calendar day, not next entry/trading session.
    return datetime.combine(day + timedelta(days=1), time(8), KST)


def collect_resumed(asof, root, archives, now, live=None):
    """Use authenticated Actions slots first; invoke existing LiveKRX only for misses.

    No caller supplies unverified cache provenance. The live fallback is optional
    and injected explicitly; historical research omits it. No delivery hook.
    """
    if now.utcoffset() is None:
        raise ValueError('ASOF_CUTOFF_TIMEZONE_REQUIRED')
    root = Path(root)
    earliest = approved_capture_start(asof)
    if now < earliest:
        raise ValueError('WAIT_FOR_NEXT_CALENDAR_DAY_0800_KST')
    days = expected_sessions(asof)
    expected = {(d, ep) for d in days for ep in ENDPOINTS.values()}
    slots, proofs, ids = {}, {}, set()
    for kind, origin_day, pin, artifact, path in archives:
        if (kind not in PREFIX or not re.fullmatch(r'[1-9]\d*', artifact)
                or artifact in ids or origin_day > asof):
            raise ValueError('INVALID_OR_DUPLICATE_CAPTURE_ORIGIN')
        ids.add(artifact)
        if kind.startswith('work_'):
            _, recovered = inspect(Path(path), pin, PREFIX[kind], origin_day, work_checkpoint=True)
        else:
            _, recovered = inspect(Path(path), pin, PREFIX[kind], origin_day)
        if kind in ('complete','work_complete') and set(recovered) != {
            (d, e) for d in expected_sessions(origin_day) for e in ENDPOINTS.values()
        }:
            raise ValueError('ARCHIVE_MARKED_COMPLETE_BUT_MISSING')
        for k, entry in recovered.items():
            if k not in expected:
                continue
            if entry[4] > now or (k[0]==asof and entry[4] < earliest) or (k in slots and slots[k][3] != entry[3]):
                raise ValueError('OVERLAP_CONFLICT_OR_FUTURE_CAPTURE')
            slots.setdefault(k, entry)
            proofs.setdefault(k, []).append(artifact)

    cache = RawResumeCache(root/'resume_cache', SCOPE)
    for day in days:
        for market, ep in ENDPOINTS.items():
            key = (day, ep)
            old = cache.get(day, market, slots[key][3] if key in slots else None)
            if old is not None and key not in slots:
                # Old states must re-enter as validated partial artifacts.
                raise ValueError('UNPINNED_HISTORICAL_SLOT_REFUSED')
    received = root/'krx_live_attempt'
    payloads, reused, requested = {}, 0, 0
    diag = dict(asof=asof, trade_approved=False, telegram_sends=0)
    try:
        for (day,ep),(raw,meta,rows,digest,_) in slots.items():
            name=ep+'_'+day
            exclusive_bytes(received/(name+'.json'),raw)
            exclusive_bytes(received/(name+'.meta.json'),meta)
        unavailable=[]
        for day in reversed(days):
            for market, ep in ENDPOINTS.items():
                key = (day, ep)
                name = ep+'_'+day
                if key in slots:
                    raw, meta, rows, digest, _ = slots[key]
                    reused += 1
                else:
                    if live is None or Path(live.capture).resolve() != received.resolve():
                        raise ValueError('OFFICIAL_SOURCE_PENDING_'+day+'_'+market)
                    requested += 1
                    try:
                        rows = live.fetch(day, ep)
                    except (TimeoutError,ConnectionError,ValueError) as err:
                        if day!=asof or (isinstance(err,ValueError) and not str(err).startswith(('KRX_TRANSPORT_', 'SOURCE_MARKET_MISSING_', 'KRX_HTTP_503','KRX_HTTP_504'))):
                            raise
                        unavailable.append((market,err))
                        continue
                    raw = (received/(name+'.json')).read_bytes()
                    meta = (received/(name+'.meta.json')).read_bytes()
                    obj = json.loads(meta); digest = sha256(raw).hexdigest()
                    observed = datetime.fromisoformat(obj['observed_at_utc'])
                    if observed.utcoffset() is None or not now <= observed <= datetime.now(UTC):
                        raise ValueError('FRESH_CAPTURE_TIMESTAMP_INVALID')
                    if (obj['sha256'],obj['asof'],obj['endpoint'],obj['rows'],obj['http_status']) != (
                         digest,day,ep,len(rows),200) or json.loads(raw)['OutBlock_1'] != rows:
                        raise ValueError('FRESH_KRX_METADATA_MISMATCH')
                cache.put(day, market, raw, digest)
                # Preserve original raw JSON *and original timestamp*.
                if key in slots:
                    exclusive_bytes(received/(name+'.json'), raw)
                    exclusive_bytes(received/(name+'.meta.json'), meta)
                payloads[key] = rows
        if unavailable:
            diag['failed_markets']=[market for market,_ in unavailable]
            raise unavailable[0][1]
        verification = validate_payloads(payloads, days)
        for p in sorted(received.glob('*.json')):
            exclusive_bytes(root/'krx_source'/p.name,p.read_bytes())
        diag.update(state='RESEARCH_SOURCE_READY',verification=verification)
    finally:
        captured = {k for k in expected if (received/(k[1]+'_'+k[0]+'.json')).is_file()
                    and (received/(k[1]+'_'+k[0]+'.meta.json')).is_file()}
        diag.update(reused=reused, requested=requested, pending_slots=len(expected-captured),
                    authenticated_slots_before_fetch=len(slots), preserved_slots=len(captured))
        diag.setdefault('state','SOURCE_DATA_PENDING_OR_ERROR_NO_SEND')
        write(root/'resume_source_diagnostics.json',diag)
    provenance = dict(source='RESEARCH_VERIFIED_INCREMENTAL_KRX_RAW',asof=asof,
        archive_ids=sorted(ids),reused=reused,requested=requested,verification=verification,
        delivery_authorized=False)
    write(root/'krx_source_manifest.json',dict(schema='C3_RESEARCH_RESUMED_RAW_SOURCE_V1',
        session_dates=days,**provenance))
    return payloads, provenance
