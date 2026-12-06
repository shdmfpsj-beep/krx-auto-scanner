"""Measure a pre-breakout observation, not a buy signal or claimed return."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from scanner import comparable, load_archives


def prebase(history, turnover, market_turnover):
    """Watch only: completed four-bar compression beneath an earlier local ceiling."""
    if (len(history)!=24 or len(turnover)!=24 or len(market_turnover)!=24
            or any(x is None for x in history)
            or not all(comparable(a,b) for a,b in zip(history,history[1:]))
            or any(t is None or t<=0 for t in turnover+market_turnover)):
        return None
    pre, base=history[:-4],history[-4:]
    if (100*base[0].c>95*max(x.c for x in pre) or base[-1].l<=base[0].l
            or median(turnover[:-4])<2_000_000_000):
        return None
    def tr(seq):
        return [max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(seq,seq[1:])]
    if median(tr([pre[-1]]+base))>=median(tr(pre[-11:])):
        return None
    cap=max(x.h for x in base[:-1])
    if not min(x.l for x in base)<base[-1].c<=cap or base[-1].h>cap:
        return None
    # Asset turnover must rise as well as market share: a contracting
    # denominator on its own cannot create a lead observation.
    rising=(turnover[-1]>median(turnover[-4:-1]) and
            turnover[-1]*market_turnover[-2]>turnover[-2]*market_turnover[-1])
    return {'ceiling':cap,'attention_lead':rising,'trade_approved':False}


def outcome(cutoff, later, ceiling):
    # Only the first later exchange session, with continuous symbol data.
    # This is an observation label, never pushed back into the feature.
    if later is None or not comparable(cutoff,later):
        return None
    return (later.o<=ceiling<later.c and later.c>later.o and
            1000*later.c<=1025*ceiling)


def study(panel, start, end):
    frame, days, bars, _=panel
    total=frame.groupby(['day','market']).turn.sum().to_dict()
    turnover={(d,m,k):int(t) for d,m,k,t in frame[['day','market','code','turn']].itertuples(index=False,name=None)}
    memberships=frame.groupby('day')[['market','code']].agg(list).to_dict('index')
    observed=Counter()
    dates=0
    for i, d in enumerate(days):
        if not start<=d<=end or i<23 or i+1>=len(days):
            continue
        dates+=1
        w=days[i-23:i+1]
        roster=memberships.get(d,{})
        for m,k in zip(roster.get('market',[]),roster.get('code',[])):
            setup=prebase([bars.get((x,k)) for x in w],
                          [turnover.get((x,m,k)) for x in w],
                          [total.get((x,m)) for x in w])
            if setup is None:
                continue
            group='confirmed_attention' if setup['attention_lead'] else 'price_base_only'
            result=outcome(bars[d,k],bars.get((days[i+1],k)) if (days[i+1],m,k) in turnover else None,
                           setup['ceiling'])
            observed[group+'_'+('censored' if result is None else 'release' if result else 'no_release')]+=1
    return {'decision_days':dates,'counts':dict(observed),'role':'RESEARCH_WATCH_ONLY',
            'trade_approved':False,'thresholds_tuned':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,required=True)
    p.add_argument('--start',required=True)
    p.add_argument('--end',required=True)
    a=p.parse_args()
    src,sha=a.archive
    print(json.dumps(study(load_archives([(Path(src),sha)]),a.start,a.end),sort_keys=True))
