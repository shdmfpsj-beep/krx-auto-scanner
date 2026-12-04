"""Short-lived raw turnover observations, not backdated NEXTGEN candidates."""

from attention_context import LIQUIDITY_RESEARCH_FLOOR
from scanner import comparable

RETENTION_SESSIONS=3
RETAINABLE_FLAGS={'OBSERVED_ATTENTION_PICKUP','OBSERVED_LEADER_SHARE_PICKUP'}


def observation_is_usable(point):
    return (point.get('data')=='OBSERVED'
            and point.get('flag')!='PRICE_ALREADY_EXPANDED'
            and point.get('prior20_median_daily_turnover_krw',0)>=LIQUIDITY_RESEARCH_FLOOR)


def retained_observation(days, bars, code, market, observations):
    """Return the most recent prior event whose price containment still holds.

    All points are as-of each day's close on the same market, with no later
    data used to establish the event. A past observation is not native admission.
    """
    window=days[-(RETENTION_SESSIONS+1):]
    for i in range(len(window)-2,-1,-1):
        span=window[i:]
        series=[bars.get((day,code)) for day in span]
        if None in series or any(not comparable(a,b) for a,b in zip(series,series[1:])):
            continue
        aligned=[observations.get(day,{}).get(code) for day in span]
        if any(not p or p[:2]!=(market,b.c) or not observation_is_usable(p[2])
               for p,b in zip(aligned,series)):
            continue
        point=aligned[0][2]
        if point.get('flag') not in RETAINABLE_FLAGS:
            continue
        anchor=series[0]
        if any(b.l<anchor.l or b.c<=anchor.l or b.h*1000>anchor.c*1035
               for b in series[1:]):
            continue
        return {'turnover_observed_asof':span[0], 'price_checked_through':span[-1],
                'age_sessions':len(span)-1, 'observed_flag':point['flag'],
                'observed_turnover_share_multiple':point['market_share_5d_vs_prior20_multiple']}
    return None


def sequential_route(observation, strength, staged, movement):
    if (not observation or not strength or
            (staged and staged['stage'] in ('ADVANCE_ALREADY_EXTENDED','COMPRESSED_SETUP_LOST'))):
        return None
    if strength['positive_and_top_quartile']:
        return 'RETAINED_TURNOVER_THEN_ESTABLISHED_PRICE'
    if movement and movement['transition_pass']:
        return 'RETAINED_TURNOVER_THEN_EMERGING_RANK'
    return None
