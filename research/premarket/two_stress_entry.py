"""Prior selloff resilience and independent non-gap geometry, research only."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median

from scanner import comparable, load_archives


def geometry(b, turns, stress):
    # stress is defined only from prior market-wide closes, never the outcome.
    if len(b) != 25 or len(turns) != 25 or len(stress) != 2:
        return 'INSUFFICIENT_CONTEXT', None
    a, z = stress
    if not 14 <= a < z <= 22:
        return 'INVALID_STRESS_SEQUENCE', None
    if not all(b) or not all(comparable(x, y) for x, y in zip(b, b[1:])):
        return 'INCOMPARABLE_HISTORY', None
    baseline = median(turns[:14])
    if baseline < 2e9 or any(turns[i] < baseline or b[i].c < b[i-1].c for i in (a,z)):
        return 'NO_ACTIVE_RESILIENCE', None
    if b[z].l < b[a].l:
        return 'NO_HIGHER_SECOND_FLOOR', None
    # Do not count a symbol that had already advanced between the two shocks.
    if max(x.c for x in b[a:z+1])*100 > b[a-1].c*103:
        return 'ALREADY_EXTENDED_BETWEEN_STRESS_DAYS',None
    floor = b[a].l
    if any(x.l < floor for x in b[a+1:]):
        return 'STRUCTURE_FAILED', None
    gate = max(x.h for x in b[a:-1])
    t = b[-1]
    if not (0<t.change<=3 and floor<t.o<=gate<=t.c):
        return 'WATCH_NO_NON_GAP_RELEASE', None
    if 20*(t.c-floor)>t.c:
        return 'WATCH_BAND_TOO_WIDE', None
    overhead = sorted({b[i].h for i in range(2,a-2) if b[i].h>t.c and
                       all(b[i].h>b[j].h for j in (i-2,i-1,i+1,i+2))})
    if not overhead:
        return 'WATCH_RESISTANCE_UNOBSERVED', None
    return 'TECHNICAL_ONLY', {'low':gate,'high':t.c,'stop':floor,
                              'r1':overhead[0], 'r2':overhead[1] if len(overhead)>1 else None}


def next_session_range_status(plan, bar):
    """Report OHLC overlap, not a fill. A gap below the stop is not a buy."""
    if bar is None:
        return 'NO_COMPARABLE_NEXT_SESSION'
    if bar.o <= plan['stop']:
        return 'OPENED_AT_OR_BELOW_STOP'
    if bar.h < plan['low'] or bar.l > plan['high']:
        return 'BAND_NOT_TOUCHED'
    if bar.l <= plan['stop']:
        return 'BAND_AND_STOP_TOUCHED_SEQUENCE_UNCLEAR'
    return 'BAND_TOUCHED_NOT_A_FILL'


def run(source):
    df, days, bars, _ = load_archives([source])
    df['observed_liquid'] = df.turn.ge(2_000_000_000)
    # Use cross-section median as a breadth proxy, not an official index.
    breadth = df[df.observed_liquid].groupby(['market','day']).change.agg(['median','size']).to_dict('index')
    traded={(m,d,k):int(v) for m,d,k,v in df[['market','day','code','turn']].itertuples(index=False,name=None)}
    date_state = {}
    checked = Counter()
    plan_routes = []
    for i,d in enumerate(days):
        if not d.startswith('202611') or i<24:
            continue
        hist=days[i-24:i+1]
        for m in ('KOSPI','KOSDAQ'):
            shocks = [j for j in range(14,23) if (x:=breadth.get((m,hist[j]),{})).get('size',0)>=100
                      and x['median']<=-1]
            if len(shocks)<2:
                continue
            a,z=shocks[-2:]
            date_state.setdefault(d,[]).append(m)
            for k in df[(df.day==d)&(df.market==m)].code:
                q = [traded.get((m,h,k),0) for h in hist]
                if not all(q):
                    continue
                b = [bars.get((h,k)) for h in hist]
                status, plan = geometry(b,q,(a,z))
                checked[status]+=1
                if plan:
                    # Isolated retrospective check, cannot alter eligibility or range.
                    n=days[i+1] if i+1<len(days) else None
                    raw=bars.get((n,k)) if traded.get((m,n,k),0)>0 else None
                    nxt=raw if comparable(b[-1],raw) else None
                    plan_routes.append((d,next_session_range_status(plan,nxt),plan['r1']*100>=plan['high']*110))
    return {'asof_month':'202611','market_dates_with_two_shocks':date_state,'states':dict(checked),
            'technical_plan_dates':sorted({d for d,_,_ in plan_routes}),
            'next_session_quote_status':dict(Counter(status for _,status,_ in plan_routes)),
            'at_least_10pct_to_r1_at_band_top':sum(room for _,_,room in plan_routes), 'finances_checked':False}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',nargs=2,required=True)
    args=parser.parse_args()
    print(json.dumps(run((Path(args.archive[0]),args.archive[1])),sort_keys=True))
