"""Research-only leading turnover → break → first support test, without future bars."""
from math import isfinite
from statistics import median

from scanner import comparable, valid_day

ROUTE='DATED_TURNOVER_LEAD_FIRST_BREAKOUT_RETEST'
WINDOW=19

def real(value):
    return type(value) in (float,int) and isfinite(value)

def inspect(days,bars,code,turn,market_total,relative,atr):
    asof=days[-1] if days else None
    days=days[-WINDOW:]
    if (len(days)!=WINDOW or list(days)!=sorted(set(days)) or not all(valid_day(d) for d in days)):
        return 'INCOMPLETE_DATE_WINDOW',None
    if not relative or not real(relative.get('relative_to_median_5d_pp')) or relative['relative_to_median_5d_pp']<=0:
        return 'NO_POSITIVE_RS5',None
    if not real(atr) or atr<=0:
        return 'ATR_UNVERIFIED',None
    seq=[bars.get((d,code)) for d in days]
    if any(b is None or any(type(v) is not int or v<=0 for v in (b.o,b.h,b.l,b.c,b.shares))
           or not b.l<=min(b.o,b.c)<=max(b.o,b.c)<=b.h or not real(b.change) for b in seq):
        return 'INCOMPLETE_OR_INVALID_BARS',None
    if not all(comparable(a,b) for a,b in zip(seq,seq[1:])):
        return 'CORPORATE_ACTION_OR_PRICE_SERIES_DISCONTINUITY',None
    values=[turn.get(d) for d in days]; totals=[market_total.get(d) for d in days]
    if any(type(v) is not int or type(m) is not int or not 0<v<=m for v,m in zip(values,totals)):
        return 'UNVERIFIED_MARKET_SHARE_DENOMINATOR',None
    # Oldest eligible breakout first: a later crossing may not erase a failed
    # first retest of the same compression. At least one older retest bar and
    # a distinct confirmation close are mandatory.
    last='NO_DATED_LEAD_AND_COMPRESSION'
    for j in range(WINDOW-5,WINDOW-2):
        base=seq[j-6:j]; pre=seq[:j-6]; breakout=seq[j]; now=seq[-1]
        pivot=max(b.h for b in base)
        floor=min(b.l for b in base)
        if (not 0<floor<pivot or 100*(pivot-floor)>7*pivot or
                median(b.h-b.l for b in base)>=median(b.h-b.l for b in pre)
                or min(b.l for b in base[-2:])<=min(b.l for b in base[:2])):
            continue
        v=values[j-3:j]; m=totals[j-3:j]
        if not v[0]<v[1]<v[2] or not all(v[i]*m[i-1]>v[i-1]*m[i] for i in (1,2)):
            continue
        last='NO_BOUNDED_BREAKOUT'
        if not pivot<breakout.c or breakout.o>pivot*1.01 or 100*breakout.c>103*pivot:
            continue
        for k in range(j+1,WINDOW-1):
            test=seq[k]
            # First actual contact with the former ceiling, with no material
            # close back below it and no support that was already broken.
            if 100*test.l>101*pivot:
                continue
            if not floor<test.l<pivot or not test.c>=pivot:
                return 'FIRST_RETEST_FAILED_TO_HOLD',None
            if any(b.l<=test.l or b.c<pivot for b in seq[k+1:]):
                return 'FIRST_RETEST_LOST_AFTER_CONTACT',None
            prev=seq[-2]
            if not now.c>max(pivot,prev.c) or now.c<=now.o:
                return 'FIRST_RETEST_STILL_WAITING_FOR_RECLAIM',None
            # Boundaries are observed price levels, not adjusted to pass risk.
            lo,hi,stop=pivot,test.h,test.l
            if not 0<stop<lo<=hi or 20*(hi-stop)>hi:
                return 'FIXED_RETEST_BAND_OVER_5_PERCENT_OR_INVALID',None
            gap=max(now.c-hi,0)
            if gap and (100*gap>2*hi or 3*gap>2*atr):
                return 'RECLAIM_TOO_FAR_ABOVE_FIXED_BAND',None
            overhead=min((b.h for b in pre if b.h>pivot),default=0)
            if overhead<=max(now.c,hi):
                return 'NO_UNCLEARED_OBSERVED_RESISTANCE',None
            return 'TECHNICAL_ONLY_PENDING_INDEPENDENT_GATES',dict(
                route=ROUTE,asof=asof,turnover_lead_on=days[j-1],breakout_on=days[j],
                first_retest_on=days[k],reclaim_on=asof,entry_low=lo,entry_high=hi,
                structural_stop=stop,resistance_reference=overhead,
                planned_risk_pct_at_upper=round(100*(hi-stop)/hi,4),
                r1_headroom_pct=round(100*(overhead-hi)/hi,4),
                entry_state='A_GEOMETRY_NO_FILL' if not gap else 'B_GEOMETRY_RETRACE_OR_PASS',
                trade_approved=False,finance='REVIEW_REQUIRED',expires_next_session=True)
        return 'NO_CONFIRMED_FIRST_CONTACT',None
    return last,None

def scan_research(frame,days,bars,analyses,baseline,duplicates):
    """Run after the NEXTGEN scan, with the same unchanged admission filters."""
    from collections import Counter
    from combined_discovery import admission_block, INVALID_PLAN
    from direction_context import benchmark_window
    _, relatives=benchmark_window(frame,days,days[-1])
    fields=['day','market','code','turn']
    recent=frame[frame.day.isin(days[-WINDOW:])]
    turnover={(d,m,k):int(v) for d,m,k,v in recent[fields].itertuples(index=False,name=None)}
    totals={m:g.groupby('day').turn.sum().to_dict() for m,g in recent.groupby('market')}
    funnel=Counter()
    candidates=[]
    for r in analyses:
        code,market=r['code'],r['market']
        gate=admission_block(r,code in baseline,code in duplicates)
        if gate is not None:
            funnel[gate]+=1
            continue
        plan=r.get('representative_plan') or {}
        if plan.get('valid') is True or INVALID_PLAN.intersection((r.get('reasons') or [])+(plan.get('reasons') or [])):
            funnel['PRESERVE_EXISTING_OR_INVALIDATED_PLAN']+=1
            continue
        metrics=r.get('metrics') or {}
        if metrics.get('close')!=getattr(bars.get((days[-1],code)), 'c', None):
            funnel['UNVERIFIED_CLOSE_MATCH']+=1
            continue
        t={d:turnover.get((d,market,code)) for d in days[-WINDOW:]}
        state,signal=inspect(days,bars,code,t,totals.get(market,{}),relatives.get(code),metrics.get('atr14'))
        funnel[state]+=1
        if signal:
            candidates.append({'code':code,'name':r['name'],'market':market,**signal})
    return {'funnel':dict(sorted(funnel.items())), 'candidates':sorted(candidates,key=lambda r:r['code']),
            'trade_approved':False, 'stage_population':len(analyses)}
