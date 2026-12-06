"""Read-only historical audit; keep selection, prices and fills separate."""
from statistics import median
from scanner import comparable


def asof(bars, qty, turn, market_turn, median_5day_return):
    if len(bars)<60 or any(len(a)!=len(bars) for a in (qty,turn,market_turn)) or not all(bars):
        raise ValueError('MISSING_CUTOFF_HISTORY')
    def continuous(n): return all(comparable(a,b) for a,b in zip(bars[-n:],bars[1-n:]))
    p=bars[-1]
    shares=[v/m for v,m in zip(turn,market_turn)]
    c5=(p.c/bars[-6].c-1)*100
    def width(p): return max(x.h for x in p)-min(x.l for x in p)
    down=[turn[i] for i in range(len(bars)-5,len(bars)) if bars[i].c<bars[i-1].c]
    earlier=[turn[i] for i in range(len(bars)-20,len(bars)-5) if bars[i].c<bars[i-1].c]
    return {'close':p.c,'ma':{w:round(sum(i.c for i in bars[-w:])/w,2) if continuous(w) else None for w in (5,20,60)},
       'volume':qty[-1], 'volume_x_prior20':round(qty[-1]/median(qty[-21:-1]),3) if all(qty[-21:]) else None,
       'turnover':turn[-1], 'turnover_x_prior20':round(turn[-1]/median(turn[-21:-1]),3),
       'market_share_pct':round(100*shares[-1],5),
       'prior20_median_share_pct':round(100*median(shares[-21:-1]),5),
       'five_session_return_pct':round(c5,3) if continuous(6) else None,
       'relative_to_same_market_median_pp':round(c5-median_5day_return,3) if continuous(6) and median_5day_return is not None else None,
       'recent_5_range_to_previous_15_range':round(width(bars[-5:])/width(bars[-20:-5]),3) if continuous(20) and width(bars[-20:-5]) else None,
       'down_day_median_turnover_ratio_5_vs_prior15':round(median(down)/median(earlier),3) if continuous(21) and down and earlier else None}


def path(base, future):
    # Calendar needs to be pre-validated by the source adapter; do not sort
    # input implicitly or skip blank/corporate-action sessions.
    dates=[d for d,_ in future]
    if dates!=sorted(set(dates)):
        raise ValueError('MISORDERED_FUTURE_CALENDAR')
    checked=[base]
    for d,b in future:
        if not comparable(checked[-1],b):
            break
        checked.append(b)
    return {n:({'status':'INSUFFICIENT_VERIFIED_HORIZON'} if n>=len(checked) else
        {'date':future[n-1][0],'close':checked[n].c,
         'change_pct_from_asof_close':round((checked[n].c/base.c-1)*100,3)})
        for n in (1,3,5,10,20)}


def quote_reach(low,high,stop,bar):
    if not 0<stop<low<=high:
        raise ValueError('INVALID_BAND')
    if not bar:
        return 'NO_VERIFIED_PRICE'
    if bar.o<=stop:
        return 'OPEN_AT_OR_BELOW_STOP'
    if bar.l>high or bar.h<low:
        return 'PASS_NO_BAND_TOUCH'
    if bar.c<=stop or bar.l<=stop:
        return 'BAND_AND_STOP_TOUCHED_NOT_A_FILL'
    return 'IN_RANGE_AT_OPEN_NOT_A_FILL' if low<=bar.o<=high else 'BAND_TOUCHED_NOT_A_FILL'


def publication_reach(low, high, stop, bar, session_open, valid_until, available_at=None):
    """Separate OHLC price reach from availability; never infer fills.

    Pass verified timezone-aware regular-session cutoffs and the actual
    user-channel send time when present, not the signal as-of date or job start.
    Without intraday data a late publication cannot be put before a daily low.
    """
    stamps=[session_open,valid_until]+([available_at] if available_at is not None else [])
    if any(x.utcoffset() is None for x in stamps) or session_open>=valid_until:
        raise ValueError('INVALID_SESSION_TIMES')
    reach=quote_reach(low,high,stop,bar)
    overlaps=bool(bar and bar.h>=low and bar.l<=high)
    boundary_only=bool(overlaps and (bar.h==low or bar.l==high))
    if available_at is None:
        timing='PUBLICATION_UNVERIFIED'
    elif available_at>=valid_until:
        timing='PUBLISHED_AT_OR_AFTER_EXPIRY'
    elif not overlaps:
        timing='NO_DAY_OVERLAP' if bar else 'NO_VERIFIED_PRICE'
    elif available_at>session_open:
        timing='OVERLAP_TIME_VS_PUBLICATION_UNVERIFIED'
    else:
        timing='AVAILABLE_BEFORE_OR_AT_OPEN'
    return {'price_reach':reach,'boundary_only':boundary_only,'publication_timing':timing,
            'fill_established':False}
