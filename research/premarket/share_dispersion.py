"""Repeated cross-sectional displacement of observed turnover, not investor flow."""

from attention_context import LIQUIDITY_RESEARCH_FLOOR


def displacement(frame, calendar, asof, min_cohort=80):
    """Screen idiosyncratic share shifts against equally liquid historic peers.

    Use only exact past sessions; rank on a fixed cohort of comparable bars.
    Require two of three independently unusual sessions, not one large print.
    """
    if asof not in calendar or calendar.index(asof)<22:
        raise ValueError('NEEDS_23_SESSIONS_FOR_SHARE_DISPLACEMENT')
    end=calendar.index(asof)+1
    days=calendar[end-23:end]
    x=frame.loc[frame.day.isin(days)].sort_values(['market','code','day']).copy()
    if x.duplicated(['day','code']).any() or (x.turn<=0).any():
        raise ValueError('BAD_DISPLACEMENT_PANEL')
    if set(x.market)!={'KOSPI','KOSDAQ'} or len(x.groupby(['market','day']))!=46:
        raise ValueError('INCOMPLETE_DISPLACEMENT_MARKET')
    x['share']=x.turn/x.groupby(['market','day']).turn.transform('sum')
    g=x.groupby(['market','code'],sort=False)
    prev=g.c.shift()
    bad=prev.notna() & ((((100*(x.c/prev-1))-x.change).abs()>=.08)
                        |x.shares.ne(g.shares.shift()))
    good=g.day.transform('count').eq(23) & ~bad.groupby([x.market,x.code]).transform('any')
    history=x.loc[good & x.day.isin(days[:20])]
    baseline=history.groupby(['market','code']).agg(prior_share=('share','median'),
                                                        prior_turn=('turn','median'))
    latest=x.loc[good & x.day.isin(days[-3:])].join(baseline,on=['market','code'])
    latest=latest.loc[latest.prior_turn>=LIQUIDITY_RESEARCH_FLOOR].copy()
    latest['cohort']=latest.prior_turn.ge(10_000_000_000)
    if latest.empty:
        return {}
    latest['share_ratio']=latest.share/latest.prior_share
    groups=latest.groupby(['market','day','cohort']).share_ratio
    latest['peer_percentile']=groups.rank(method='average',pct=True)
    latest['unusual']=(groups.transform('size')>=min_cohort)&(latest.share_ratio>=1.25)&(
                       latest.peer_percentile>=.9)
    result={}
    for (market,code),s in latest.groupby(['market','code'],sort=False):
        if s.day.tolist()!=days[-3:]:
            continue
        qualified=s.unusual.tolist()
        if not qualified[-1] or sum(qualified)<2:
            continue
        last=s.iloc[-1]
        result[code]=(market,int(last.c),{'unusual_share_sessions':s.loc[s.unusual,'day'].tolist(),
                      'today_turnover_share_multiple':round(float(last.share_ratio),4),
                      'today_liquidity_peer_percentile':round(float(last.peer_percentile)*100,2),
                      'peer_liquidity_floor_krw':10_000_000_000 if last.cohort else LIQUIDITY_RESEARCH_FLOOR,
                      'indicator':'OBSERVED_TURNOVER_NOT_INVESTOR_FLOW'})
    return result
