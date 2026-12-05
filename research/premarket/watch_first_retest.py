"""Follow a dated WATCH for at most five closes; no carryover buy instructions."""
from pivot_timing_audit import audit_band
from scanner import comparable


def early_interest(days, turnover, market):
    """Observed two-step KRW and same-market share rise, not an entry signal."""
    x=days[-3:]
    if len(x)<3 or any(not turnover.get(d) or not market.get(d) for d in x):
        return None
    if any(turnover[d]<=0 or market[d]<=0 for d in x):
        return None
    v=[turnover[d] for d in x]; m=[market[d] for d in x]
    return v[0]<v[1]<v[2] and all(v[i]*m[i-1]>v[i-1]*m[i] for i in (1,2))


def track(watch_date, original_upper, old_stop, closes):
    """Each input is (date, Bar, date-specific joint confirmation or None)."""
    if not 0<old_stop<original_upper or not closes or closes[0][0]!=watch_date:
        raise ValueError('INVALID_WATCH_ANCHOR')
    dates=[d for d,_,_ in closes]
    if dates!=sorted(set(dates)):
        raise ValueError('NON_CHRONOLOGICAL_BARS')
    previous=closes[0][1]
    peak=pullback=None
    confirm_date=None
    state='AWAIT_FIRST_CONFIRMATION_ABOVE_ORIGINAL_BAND'
    for d,bar,joint in closes[1:6]:
        if not comparable(previous,bar):
            return 'PRICE_SERIES_INCOMPARABLE',None
        if bar.l<=old_stop:
            return 'ORIGINAL_SUPPORT_LOST',None
        if peak is None:
            if joint is True and bar.c>original_upper:
                peak=bar.h; confirm_date=d
                state='CONFIRMED_OUTSIDE_OLD_BAND_WAIT_FIRST_PULLBACK'
        elif pullback is None:
            if bar.c<previous.c and bar.h<=peak:
                if bar.l<=original_upper:
                    return 'RETEST_OF_OLD_ZONE_NOT_NEW_SUPPORT',None
                pullback=(d,bar.l,bar.h)
                state='WAIT_FIRST_HIGHER_LOW_RECLAIM'
            else:
                peak=max(peak,bar.h)
        else:
            pd,stop,trigger=pullback
            if bar.l<=stop:
                return 'FIRST_HIGHER_LOW_FAILED',None
            if bar.c>trigger:
                # New dated low, no risk-based shifting of the stop or band.
                if joint is not True:
                    return 'RECLAIM_WITHOUT_CURRENT_CONFIRMATION',None
                if not stop<bar.o<=bar.c<peak:
                    return 'GAP_OR_NO_HEADROOM_BELOW_PRIOR_PEAK',None
                plan=audit_band(bar.o,bar.c,stop)
                if not plan['whole_native_band_within_cap']:
                    return 'NEW_BAND_EXCEEDS_5_PERCENT',None
                # An expired observed entry is a historical event, not a current plan.
                if d!=dates[-1]:
                    return 'FORMER_ENTRY_EXPIRED',None
                return 'TECHNICAL_ONLY_PENDING_ALL_EXISTING_GATES', {
                    'watch_on':watch_date,'confirmed_above_on':confirm_date,
                    'new_support_formed_on':pd,'confirmed_asof':d,
                    'entry_low':bar.o,'entry_high':bar.c,'structural_stop':stop,
                    'resistance_reference':peak,'planned_risk_pct_at_upper':plan['risk_pct_at_original_upper'],
                    'entry_validity':'NEXT_REGULAR_SESSION_ONLY','trade_approved':False}
        previous=bar
    if len(closes)>=6:
        return 'WATCH_EXPIRED_NO_NEW_ENTRY',None
    return state,None
