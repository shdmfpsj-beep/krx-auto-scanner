"""Price-only discovery coverage on explicit data snapshots. No returns after as-of."""

import argparse
from collections import Counter
import json
from pathlib import Path

from attention_context import metrics_for_date
from combined_discovery import component
from direction_context import benchmark_window
from emerging_price import rank_transitions
from retained_turnover import RETENTION_SESSIONS, observation_is_usable, retained_observation, sequential_route
from scanner import load_archives
from share_dispersion import displacement
from staged_attention import observe


def route_labels(a, strength, state, movement, retention, peer):
    """Independent presence of each discovery route before all native admissions."""
    same=component(a,strength,state,movement)
    retained=sequential_route(retention,strength,state,movement)
    dispersed=observation_is_usable(a) and sequential_route(peer,strength,state,movement)
    return tuple(k for k,v in [('SAME_SESSION',same),('PRIOR_TURNOVER',retained),
                 ('LIQUID_PEER_PERSISTENCE',dispersed)] if v)


def snapshot(frame, calendar, bars, asof):
    idx=calendar.index(asof)
    days=calendar[idx-RETENTION_SESSIONS:idx+1]
    history={d:metrics_for_date(frame,calendar,d) for d in days}
    _,strength=benchmark_window(frame,calendar,asof)
    staged,_=observe(frame,calendar,asof)
    ranks=rank_transitions(frame,calendar,asof)
    peers=displacement(frame,calendar,asof)
    all_counts={m:Counter() for m in ('KOSPI','KOSDAQ')}
    for code,(m,close,a) in history[asof].items():
        if a.get('data')!='OBSERVED':
            continue
        points=[x.get(code) for x in (staged,ranks,peers)]
        if any(p is not None and p[:2]!=(m,close) for p in points):
            raise ValueError('DISCOVERY_OBSERVATION_IDENTITY_MISMATCH')
        stage,rank,peer=[p[2] if p is not None else None for p in points]
        earlier=retained_observation(days,bars,code,m,history)
        labels=route_labels(a,strength.get(code),stage,rank,earlier,peer)
        all_counts[m]['COMPARABLE_OBSERVED_NAMES']+=1
        all_counts[m][' + '.join(labels) if labels else 'NO_RESEARCH_SIGNAL']+=1
    return {'asof':asof,'market_counts':{m:dict(c) for m,c in all_counts.items()}}


def run(specs, dates):
    if not 1<=len(dates)<=6 or len(dates)!=len(set(dates)):
        raise ValueError('SELECT_ONE_TO_SIX_DISTINCT_TECHNICAL_SNAPSHOTS')
    frame,calendar,bars,provenance=load_archives(specs)
    if any(d not in calendar or calendar.index(d)<40 for d in dates):
        raise ValueError('MISSING_OR_INSUFFICIENT_ASOF_HISTORY')
    return {'role':'PRICE_ONLY_ROUTE_COVERAGE_NOT_NATIVE_CANDIDATES_OR_PERFORMANCE',
            'selection_status':'NOT_EVALUATED_NO_NATIVE_SCOPE_OR_FINANCIAL_ADJUDICATION',
            'price_sources':provenance, 'snapshots':[snapshot(frame,calendar,bars,d) for d in dates]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',nargs=2,required=True)
    p.add_argument('--asof',action='append',required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    result=run([(Path(f),h) for f,h in a.archive],a.asof)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
