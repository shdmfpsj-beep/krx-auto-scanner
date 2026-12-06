"""Independent early price repair after a compressed base, research only."""
from statistics import median
from scanner import comparable

ROUTE='COMPRESSED_REPAIR_WITH_RELATIVE_TURNOVER'


def setup(days,bars,code,turn,market_total,relative):
    """No native 20d trend gate. All inputs end at the signal session."""
    return explain(days,bars,code,turn,market_total,relative)[1]


def explain(days,bars,code,turn,market_total,relative):
    """Return the first blocker and the same evidence used by setup, if any."""

    dates=days[-25:]
    if len(dates)!=25:
        return 'INSUFFICIENT_WINDOW',None
    if not relative or relative.get('relative_to_median_5d_pp',0)<=0:
        return 'NO_POSITIVE_MARKET_RELATIVE_5D',None
    series=[bars.get((d,code)) for d in dates]
    if None in series or not all(comparable(a,b) for a,b in zip(series,series[1:])):
        return 'INCOMPARABLE_BARS',None
    pre,base,now=series[:-5],series[-5:-1],series[-1]
    # Measurable prior decline, then a local narrowing and rising last low.
    old_peak=max(x.c for x in pre)
    if 100*base[0].c>95*old_peak or base[-1].l<=base[0].l:
        return 'NO_PRIOR_DECLINE_OR_RISING_BASE_LOW',None
    tr=lambda seq:[max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(seq,seq[1:])]
    if median(tr([pre[-1]]+base))>=median(tr(pre[-11:])):
        return 'NO_TRUE_RANGE_COMPRESSION',None
    floor=min(x.l for x in base)
    ceiling=max(x.h for x in base)
    if not (floor<ceiling<now.c and now.o<=ceiling and now.c>now.o and now.l>floor
            and 1000*now.c<=1025*ceiling):
        return 'NO_NONCHASE_BREAKOUT',None
    values=[turn.get(d) for d in dates]
    totals=[market_total.get(d) for d in dates]
    if any(v is None or v<=0 for v in values+totals):
        return 'MISSING_TURNOVER',None
    if median(values[:-5])<2_000_000_000:
        return 'INSUFFICIENT_PRIOR_LIQUIDITY',None
    prior_share=median(a/b for a,b in zip(values[-5:-1],totals[-5:-1]))
    share=(values[-1]/totals[-1])/prior_share
    if values[-1]<=median(values[-5:-1]) or share<=1:
        return 'NO_CONCURRENT_PAID_VALUE_AND_SHARE_INCREASE',None
    return 'SIGNAL_AT_CUTOFF',{'base_first':dates[-5],'breakout_asof':dates[-1],'support_low':floor,
            'old_ceiling':ceiling,'current_close':now.c,
            'turnover_share_multiple':round(share,4),'absolute_KRW_turnover_higher_than_base':True}
