"""SWING operations recovery, no trading or delivery authority."""
import re
import time
import urllib.error

RETRYABLE_HTTP = frozenset((408, 429, 500, 502, 503, 504))

def session_names(day):
    if not re.fullmatch(r"[0-9]{8}", day):
        raise ValueError("INVALID_SESSION")
    return (f"SWING_RAW_{day}.zip", f"KRX_session_{day}.zip", f"KRX_12025_delta_{day}.zip")

def missing_sessions(days, stored):
    if list(days) != sorted(set(days)) or not days:
        raise ValueError("INVALID_SESSION_SEQUENCE")
    missing = []
    for day in days:
        flags = [n in stored for n in session_names(day)]
        if any(flags) and not all(flags):
            # Never overwrite or re-collect a stored component.
            raise ValueError("PARTIAL_SESSION_REQUIRES_RECONCILIATION_" + day)
        if not any(flags):
            missing.append(day)
    return missing

def recover_sessions(days, stored, fetch_one, checkpoint, *, limit=2):
    """Recover wholly missing dates sequentially. Save each validated triplet before continuing."""
    missing = missing_sessions(days, stored)
    if limit < 1:
        raise ValueError("INVALID_RECOVERY_LIMIT")
    result = {}
    for day in missing[:limit]:
        files = fetch_one(day)
        if set(files) != set(session_names(day)) or any(not isinstance(v, bytes) or not v for v in files.values()):
            raise ValueError("INVALID_RECOVERY_TRIPLET_" + day)
        if set(files).intersection(stored) or set(files).intersection(result):
            raise ValueError("RECOVERY_OVERWRITE_BLOCKED")
        result.update(files)
        checkpoint(dict(result))
    if len(missing) > limit:
        raise ValueError("RECOVERY_MORE_SESSIONS_PENDING")
    return result

def retry_read(read, pause=time.sleep, *, attempts=2):
    """Bounded retries of safe reads. Never use this wrapper for PATCH or send calls."""
    if attempts not in (1, 2):
        raise ValueError("INVALID_READ_ATTEMPTS")
    for attempt in range(attempts):
        try:
            return read()
        except urllib.error.HTTPError as e:
            if e.code not in RETRYABLE_HTTP or attempt+1 == attempts:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt+1 == attempts:
                raise
        pause(3)
