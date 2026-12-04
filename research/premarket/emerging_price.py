"""Point-in-time market-relative rank transition and first support recovery."""
from scanner import comparable


def rank_transitions(frame,calendar,asof,*,min_cohort=100):
    """Compare two 3-session returns on exactly the same 7-session cohort."""
    if asof not in calendar or calendar.index(asof)<6:
        raise ValueError('NEEDS_SEVEN_MARKET_SESSIONS')
    end=calendar.index(asof)+1
    dates=calendar[end-7:end]
    x=frame.loc[frame.day.isin(dates)].sort_values(['market','code','day']).copy()
    if x.duplicated(['day','code']).any():
        raise ValueError('NON_UNIQUE_RANK_INPUT')
    g=x.groupby(['market','code'],sort=False)
    prior=g.c.shift()
    mismatched=prior.notna() & (
        ((100*(x.c/prior-1)-x.change).abs()>=.08) | x.shares.ne(g.shares.shift()))
    discontinuous=mismatched.groupby([x.market,x.code]).transform('any')
    midpoint=g.c.shift(3)
    x['before']=100*(midpoint/g.c.shift(6)-1)
    x['recent']=100*(x.c/midpoint-1)
    current=x.loc[(x.day==asof)&g.day.transform('count').eq(7)&~discontinuous]
    result={}
    for market,group in current.groupby('market'):
        if len(group)<min_cohort:
            continue
        older=group.before.rank(method='average',pct=True)*100
        recent=group.recent.rank(method='average',pct=True)*100
        med=group.recent.median()
        for row,old,new in zip(group.itertuples(index=False),older,recent):
            excess=row.recent-med
            qualifies=old<=50 and 60<=new<85 and new-old>=20 and 0<row.recent<=6 and excess>=1
            result[row.code]=(market,int(row.c),{
                'transition_pass':bool(qualifies),'prior_rank_pct':round(float(old),2),
                'recent_rank_pct':round(float(new),2),'rank_change_pp':round(float(new-old),2),
                'recent_relative_3d_pp':round(float(excess),4)})
    return result


def first_recovery(days,bars,code,geometry):
    """Require a recent retest then the first consecutive-close recovery."""
    if len(days)<4:
        return None
    span=days[-4:]
    series=[bars.get((d,code)) for d in span]
    if None in series or any(not comparable(a,b) for a,b in zip(series,series[1:])):
        return None
    a,b,c,d=series
    lo,hi,stop=(geometry[k] for k in ('entry_low','entry_high','structural_stop'))
    if (span[-2]<geometry['setup_first_usable_on'] or
            not (b.c<c.c<d.c and b.c<=a.c and d.c>=lo)):
        return None
    if any(q.c<=stop for q in (b,c,d)):
        return None
    retests=[day for day,q in zip(span[1:3],(b,c)) if day>=geometry['setup_first_usable_on'] and stop<q.l<=hi and q.h>=lo]
    if not retests:
        return None
    return {'support_retested_asof':retests[-1],'first_two_close_recovery_asof':span[-1]}
