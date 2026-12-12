"""WORK capture date policy shared across collection and replay, independent of DOTS imports."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
import re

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
