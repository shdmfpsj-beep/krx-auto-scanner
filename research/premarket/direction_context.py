#!/usr/bin/env python3
"""Offline context: distinguish rising turnover attention from relative price strength."""
import argparse
from collections import Counter
import json
from pathlib import Path

from attention_context import SCHEMA, indexed
from scanner import load_archives

SCHEMA_DIRECTION = 'NEXTGEN_OBSERVED_DIRECTION_CONTEXT_V1'
ATTENTION = {'OBSERVED_ATTENTION_PICKUP','OBSERVED_LEADER_SHARE_PICKUP'}


def benchmark_window(df, calendar, asof, min_market=100):
    if asof not in calendar or calendar.index(asof)<5:
        raise ValueError('NEEDS_6_CONSECUTIVE_MARKET_SESSIONS')
    i=calendar.index(asof)
    dates=calendar[i-5:i+1]
    x=df[df.day.isin(dates)].sort_values(['market','code','day']).copy()
    if x.duplicated(['day','code']).any():
        raise ValueError('DUPLICATE_PRICE_OBSERVATION')
    g=x.groupby(['market','code'],sort=False)
    prev=g.c.shift()
    # At the first bar there is no earlier in-window step to check.
    mismatch=prev.notna() & (((100*(x.c/prev-1)-x.change).abs()>.08)
                              | x.shares.ne(g.shares.shift()))
    comparison_issue=mismatch.groupby([x.market,x.code]).transform('any')
    x['return5']=(x.c/g.c.shift(5)-1)*100
    valid=x[(x.day==asof)&g.day.transform('count').eq(6)&~comparison_issue].copy()
    observations={}
    markets={}
    for market,section in valid.groupby('market',sort=True):
        count=len(section)
        if count<min_market:
            continue
        med=section.return5.median()
        ranks=section.return5.rank(method='average',pct=True)*100
        markets[market]={'observed_comparable_count':count,'median_return_5d_pct':round(float(med),4),
            'positive_5d_share_pct':round(100*float(section.return5.gt(0).mean()),2),
            'benchmark_type':'OBSERVED_EQUAL_WEIGHT_CROSS_SECTION_NOT_INDEX'}
        for r,p in zip(section.itertuples(index=False),ranks):
            relative=float(r.return5-med)
            ret=float(r.return5)
            observations[r.code]={'market':market,'close':int(r.c),
                'return_5d_pct':round(ret,4),'relative_to_median_5d_pp':round(relative,4),
                'return_percentile':round(float(p),2),
                'positive_and_top_quartile':ret>0 and relative>0 and p>=75,
                'negative_or_below_market_median':ret<0 or relative<0}
    return markets,observations


def interpret(attention, obs):
    if obs is None or attention.get('data')!='OBSERVED':
        return 'INSUFFICIENT_POINT_IN_TIME_EVIDENCE'
    flag=attention.get('flag')
    if flag=='PRICE_ALREADY_EXPANDED':
        return 'PRICE_ALREADY_EXPANDED_NO_EARLY_LABEL'
    if flag not in ATTENTION:
        return ('PRICE_STRENGTH_WITHOUT_ATTENTION_PICKUP'
                if obs['positive_and_top_quartile'] else 'NO_COMBINED_INDICATION')
    if obs['positive_and_top_quartile']:
        return 'ATTENTION_AND_PRICE_STRENGTH_ALIGNED'
    if obs['negative_or_below_market_median']:
        return 'ATTENTION_WITH_COUNTEREVIDENCE'
    return 'ATTENTION_WITHOUT_PRICE_CONFIRMATION'


def price_inputs(records):
    return sorted(r['sha256'] for r in records)


def enrich(aside, provenance, markets, metrics):
    if (aside.get('schema')!=SCHEMA or aside.get('structure_audit_schema')!='NEXTGEN_PIVOT_TIMING_AUDIT_V1'
            or any(aside.get(k) is not False for k in ('delivery_enabled','order_enabled','selection_modified'))):
        raise ValueError('NEEDS_READ_ONLY_INTEGRATED_RESEARCH_DATA')
    if aside.get('direction_context_schema') is not None:
        raise ValueError('DIRECTION_ALREADY_PRESENT')
    if price_inputs(aside['inputs'])!=price_inputs(provenance):
        raise ValueError('OBSERVATION_SOURCE_DIGEST_MISMATCH')
    rows=[]
    counts=Counter()
    for code,row in indexed(aside['rows']).items():
        obs=metrics.get(code)
        if obs is not None and (obs['market']!=row['market'] or obs['close']!=row['close']):
            raise ValueError('DIRECTION_SIDECAR_IDENTITY_MISMATCH')
        label=interpret(row.get('attention_context') or {},obs)
        counts[row['record_source']+' / '+label]+=1
        rows.append(row|{'direction_context':{
            'label':label,'observed_relative_price':obs,
            'market_background':markets.get(row['market']),
            'scope':'DESCRIPTIVE_NOT_SCORE_OR_ADMISSION',
            'sector_relative_strength':'NOT_VERIFIED',
            'investor_net_flow':'NOT_INFERRED',
        }})
    return aside|{'direction_context_schema':SCHEMA_DIRECTION,
                  'direction_context_counts':dict(counts),'market_background':markets,'rows':rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,action='append',required=True)
    p.add_argument('--sidecar',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    aside=json.loads(a.sidecar.read_text())
    df,calendar,_,provenance=load_archives([(Path(path),d) for path,d in a.archive])
    market,metrics=benchmark_window(df,calendar,aside['asof'])
    result=enrich(aside,provenance,market,metrics)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')

if __name__=='__main__':
    main()
