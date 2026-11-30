"""Existing XKRX reference calendar, cross-checked by the actual KRX collector."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo('Asia/Seoul')

def session_plan(clock, manual_asof='', calendar=None):
    import exchange_calendars as xc
    if clock.utcoffset() is None:
        raise ValueError('SESSION_CLOCK_TIMEZONE_REQUIRED')
    local = clock.astimezone(KST)
    manual = str(manual_asof or '').strip()
    day = datetime.strptime(manual, '%Y%m%d').date() if manual else None
    if day and (day > local.date() or day.strftime('%Y%m%d') != manual):
        raise ValueError('MANUAL_ASOF_NOT_COMPLETED')
    first = min(local.date(), day) if day else local.date()
    cal = calendar or xc.get_calendar('XKRX', start=str(first-timedelta(days=400)),
                                      end=str(local.date()+timedelta(days=40)))
    # A completed session and availability of its API response are different
    # facts. The raw collector independently requires the exact date, both
    # markets and all 60 sessions; it can never substitute an earlier date.
    latest = cal.date_to_session(str(local.date()), direction='previous')
    if cal.session_close(latest).to_pydatetime() > clock:
        latest = cal.previous_session(latest)
    if day and not cal.is_session(str(day)):
        raise ValueError('MANUAL_ASOF_NOT_KRX_SESSION')
    if day and day > latest.date():
        raise ValueError('MANUAL_ASOF_NOT_COMPLETED')
    target = cal.date_to_session(str(day), direction='previous') if day else latest
    entry_session = cal.next_session(target)
    valid_until = cal.session_close(entry_session).tz_convert('Asia/Seoul').isoformat()
    return dict(asof=target.strftime('%Y%m%d'),
                source_session_close=cal.session_close(target).tz_convert('Asia/Seoul').isoformat(),
                entry_session=entry_session.strftime('%Y%m%d'),
                entry_valid_until=valid_until,
                source_availability='REQUIRES_EXACT_SESSION_KRX_VALIDATION',
                calendar_name='XKRX_REFERENCE_WITH_ACTUAL_KRX_DATE_CHECK',
                calendar_version=xc.__version__, calendar_is_official_attestation=False)
