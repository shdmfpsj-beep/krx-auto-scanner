"""Research-only capture intent. Never dispatch, fetch, approve, or send anything."""
import argparse
from datetime import date, datetime, time
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
WINDOWS = {
    "regular": (time(15, 25), time(15, 33, 15), time(15, 40)),
    "after": (time(20, 5), time(20, 5), time(22)),
}

def session(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{8}|\d{4}-\d{2}-\d{2}", value):
        raise ValueError("EXPECTED_EXPLICIT_MARKET_DATE")
    parsed = date.fromisoformat(value)
    if parsed.weekday() >= 5:
        raise ValueError("EXPECTED_WEEKDAY_MARKET_DATE")
    return parsed

def timestamp(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("TIMEZONE_MISSING")
    return t.astimezone(KST)

def plan_capture(expected_session, phase, now):
    """Use the authorized date, never the actual runner's calendar date.

    Only an explicit trading date from the caller's calendar is accepted.
    The returned wait is a bounded recommendation, not a sleep or dispatch.
    """
    day = session(expected_session)
    warm, start, end = (datetime.combine(day, t, KST) for t in WINDOWS[phase])
    actual = timestamp(now)
    wait = 0
    if actual < warm:
        state = "TOO_EARLY_FOR_PLANNED_SESSION"
    elif actual >= end:
        state = "MISSED_PLANNED_WINDOW"
    elif actual < start:
        state = "BOUNDED_WAIT"
        wait = (start - actual).total_seconds()
    else:
        state = "CAPTURE_WINDOW_OPEN"
    return {"intended_session": day.isoformat(), "phase": phase, "status": state,
            "wait_seconds": wait, "trade_approved": False}

def assess_observation(expected_session, phase, payload):
    """Triage an existing artifact without assigning selection/trade status."""
    day = session(expected_session)
    result = {"intended_session": day.isoformat(), "phase": phase,
              "source_session_verified": False, "trade_approved": False}
    def stop(status, rows=0):
        return result | {"status": status, "observed_rows": rows}
    if not isinstance(payload, dict):
        return stop("NO_CAPTURE")
    try:
        actual = session(payload.get("asof"))
    except (ValueError, TypeError):
        return stop("CAPTURE_DATE_UNVERIFIED")
    if actual != day:
        return stop("CAPTURE_DATE_MISMATCH")
    if phase == "official_eod":
        rows = payload.get("official_market_rows")
        if (payload.get("schema") != "C3_K100_KRX_OPENAPI_COLLECTION_V65"
                or payload.get("official_dataset_usable") is not True
                or payload.get("krx_eod_authenticated") is not True
                or type(rows) is not int or rows <= 0):
            return stop("NO_USABLE_OFFICIAL_DAILY_ROWS")
        return stop("OFFICIAL_DAILY_ROWS_RECHECK_SCOPE_AND_NATIVE", rows)
    if payload.get("phase") != phase:
        return stop("CAPTURE_LAYER_MISMATCH")
    if payload.get("error"):
        return stop("SOURCE_UNAVAILABLE")
    try:
        begin = timestamp(payload.get("captured_at_kst"))
        end = timestamp(payload.get("capture_completed_at_kst"))
    except (ValueError, TypeError):
        return stop("UNVERIFIED_CAPTURE_TIMES")
    if end < begin or any(plan_capture(expected_session, phase, t.isoformat())["status"]
                          != "CAPTURE_WINDOW_OPEN" for t in (begin, end)):
        return stop("MISSED_PLANNED_WINDOW")
    rows = payload.get("stocks")
    if not isinstance(rows, dict) or not rows:
        return stop("NO_CAPTURE_ROWS")
    if phase == "after":
        return stop("AFTERMARKET_DIAGNOSTIC_ONLY", len(rows))
    return stop("REGULAR_WINDOW_OBSERVATION_NOT_SESSION_CERTIFICATION", len(rows))

def artifact(path, digest, member):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError("ARTIFACT_DIGEST_MISMATCH")
    with ZipFile(path) as z:
        matches = [entry for entry in z.infolist() if entry.filename == member]
        if len(matches) != 1 or matches[0].file_size > 12_000_000:
            raise ValueError("MISSING_DUPLICATE_OR_OVERSIZE_ARTIFACT_MEMBER")
        return json.loads(z.read(matches[0]))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session", required=True)
    p.add_argument("--phase", required=True, choices=(*WINDOWS, "official_eod"))
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--at")
    g.add_argument("--artifact", nargs=3, metavar=("ZIP", "SHA256", "MEMBER"))
    a = p.parse_args()
    if a.at:
        if a.phase not in WINDOWS:
            p.error("--at is only for session observations")
        result = plan_capture(a.session, a.phase, a.at)
    else:
        result = assess_observation(a.session, a.phase,
                                    artifact(Path(a.artifact[0]), *a.artifact[1:]))
    print(json.dumps(result, allow_nan=False, sort_keys=True))

if __name__ == "__main__":
    main()
