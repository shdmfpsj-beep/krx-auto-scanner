"""Study a quiet relative pullback followed by renewed turnover attention."""

from statistics import median

from attention_context import LIQUIDITY_RESEARCH_FLOOR


def measure(relative_pct, change_pct, shares, close_position):
    """Last-close evidence only; 'share' means fraction of market turnover."""
    if min(len(relative_pct),len(change_pct),len(shares),len(close_position))!=10 or max(
            len(relative_pct),len(change_pct),len(shares),len(close_position))!=10:
        raise ValueError('NEEDS_TEN_OBSERVATIONS')
    baseline=median(shares[:6])
    weak=[i for i in range(6,9) if relative_pct[i]<0 and change_pct[i]<0]
    if (baseline<=0 or len(weak)<2 or median(shares[i] for i in weak)>.9*baseline
            or shares[-1]<1.2*baseline or not 0<change_pct[-1]<=3.5
            or relative_pct[-1]<1 or close_position[-1]<.7
            or relative_pct[-1]<.5*abs(sum(relative_pct[i] for i in weak))):
        return None
    return {'quiet_underperformance_sessions':len(weak),
            'latest_share_vs_prior_median':round(float(shares[-1]/baseline),4),
            'latest_relative_return_pp':round(float(relative_pct[-1]),4)}


def observe(frame, calendar, asof):
    i=calendar.index(asof)+1
    if i<30:
        raise ValueError('NEEDS_THIRTY_SESSIONS')
    days=calendar[i-30:i]
    x=frame.loc[frame.day.isin(days)].sort_values(['market','code','day']).copy()
    if x.duplicated(['day','code']).any() or (x.turn<=0).any() or len(
            x.groupby(['market','day']))!=60 or set(x.market)!={'KOSPI','KOSDAQ'}:
        raise ValueError('INVALID_QUIET_RECLAIM_PANEL')
    x['share']=x.turn/x.groupby(['market','day']).turn.transform('sum')
    g=x.groupby(['market','code'],sort=False)
    prior=g.c.shift()
    bad=prior.notna() & ((((100*(x.c/prior-1))-x.change).abs()>=.08) | x.shares.ne(g.shares.shift()))
    valid=x.loc[g.day.transform('count').eq(30) & ~bad.groupby([x.market,x.code]).transform('any')].copy()
    valid['relative']=valid.change-valid.groupby(['day','market']).change.transform('median')
    span=(valid.h-valid.l).where(valid.h>valid.l)
    valid['close_position']=((valid.c-valid.l)/span).fillna(0)
    signals={}
    for (market,code),rows in valid.groupby(['market','code'],sort=False):
        if rows.day.tolist()!=days or rows.turn.iloc[:20].median()<LIQUIDITY_RESEARCH_FLOOR:
            continue
        recent=rows.iloc[-10:]
        metrics=measure(recent.relative.tolist(),recent.change.tolist(),
                        recent.share.tolist(),recent.close_position.tolist())
        if metrics:
            signals[code]=(market,int(recent.c.iloc[-1]),metrics)
    return signals
