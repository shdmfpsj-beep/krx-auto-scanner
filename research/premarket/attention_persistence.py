#!/usr/bin/env python3
"""Distinguish persistent market-share attention from a one-day turnover shock."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from attention_context import SCHEMA, indexed
from direction_context import SCHEMA_DIRECTION, price_inputs
from scanner import load_archives
from pivot_timing_audit import audit_band

SCHEMA_PERSISTENCE='NEXTGEN_ATTENTION_PERSISTENCE_CONTEXT_V1'
DAYS=28
ELEVATED=1.2


def five_day_descriptor(shares):
    if len(shares)!=25 or min(shares)<=0:
        raise ValueError('NEEDS_25_POSITIVE_SHARES')
    baseline=median(shares[:20])
    recent=shares[20:]
    multiples=tuple(v/baseline for v in recent)
    elevated=sum(r>=ELEVATED for r in multiples)
    median_ratio=median(multiples)
    largest_contribution=max(recent)/sum(recent)
    # Keep a dominant one-day observation distinct from a persistent acceleration.
    if max(multiples)>=2 and largest_contribution>=.5:
        shape='ONE_DAY_DOMINANT_SHOCK'
    elif elevated>=3 and median_ratio>=ELEVATED:
        shape='SUSTAINED_PICKUP'
    else:
        shape='NO_SUSTAINED_PICKUP'
    return {'shape':shape,'elevated_days_of_5':elevated,
            'median_share_multiple':round(median_ratio,4),
            'largest_day_of_recent_share_pct':round(100*largest_contribution,2),
            'last_day_share_multiple':round(multiples[-1],4)}


def characterize(shares):
    if len(shares)!=DAYS:
        raise ValueError('NEEDS_28_CONSECUTIVE_SESSIONS')
    last=five_day_descriptor(shares[-25:])
    earlier=[five_day_descriptor(shares[i:i+25])['shape'] for i in range(3)]
    if last['shape']=='SUSTAINED_PICKUP':
        label=('SUSTAINED_PICKUP_OBSERVED_IN_PRIOR_WINDOWS' if 'SUSTAINED_PICKUP' in earlier else
               'FIRST_SUSTAINED_PICKUP_IN_4_WINDOWS')
    else:
        label=last['shape']
    return last|{'label':label,'earlier_window_shapes':earlier,'scope':'DESCRIPTIVE_NOT_SCORE_OR_ADMISSION'}


def current_context(frame,calendar,asof):
    if asof not in calendar or calendar.index(asof)<DAYS-1:
        raise ValueError('ASOF_WITHOUT_28_SESSIONS')
    i=calendar.index(asof)
    days=calendar[i-DAYS+1:i+1]
    df=frame[frame.day.isin(days)].copy()
    if df.duplicated(['day','code']).any() or (df.turn<=0).any():
        raise ValueError('UNIQUE_POSITIVE_TURNOVER_REQUIRED')
    if len(df.groupby(['market','day']))!=2*DAYS:
        raise ValueError('PAIRED_MARKET_SESSIONS_REQUIRED')
    df['share']=df.turn/df.groupby(['market','day']).turn.transform('sum')
    df=df.sort_values(['market','code','day'])
    grouped=df.groupby(['market','code'],sort=False)
    before=grouped.c.shift()
    issue=before.notna() & (((100*(df.c/before-1)-df.change).abs()>.08)|df.shares.ne(grouped.shares.shift()))
    df['issue']=issue.groupby([df.market,df.code]).transform('any')
    matched={}
    for (market,code),g in df.groupby(['market','code'],sort=False):
        if g.day.iloc[-1]!=asof:
            continue
        scope=(characterize(g.share.tolist()) if len(g)==DAYS and not g.issue.iloc[-1]
               else {'label':'INSUFFICIENT_CONTIGUOUS_COMPARABLE_HISTORY','scope':'DESCRIPTIVE_NOT_SCORE_OR_ADMISSION'})
        matched[code]=(market,int(g.c.iloc[-1]),scope)
    return matched


def structure_guard(row):
    timing=row.get('archived_structure_timing') or {}
    risk=timing.get('risk_audit')
    if row.get('record_source')!='ARCHIVED_NEXTGEN' or not risk:
        return 'NO_VERIFIED_NATIVE_PRICE_BAND'
    native=row.get('archived_native_price_fields') or {}
    checked=audit_band(native.get('entry_low'),native.get('entry_high'),native.get('stop_ref'))
    if checked!=risk:
        raise ValueError('PERSISTENCE_NATIVE_STRUCTURE_MISMATCH')
    if checked['whole_native_band_within_cap'] is not True or timing.get('evidence')!='VERIFIED_ARCHIVED_PLAN':
        return 'NO_VERIFIED_NATIVE_PRICE_BAND'
    return 'VERIFIED_NATIVE_BAND_UNCHANGED_NOT_ADMISSION'


def enrich(aside,provenance,states):
    if (aside.get('schema')!=SCHEMA or aside.get('direction_context_schema')!=SCHEMA_DIRECTION
            or any(aside.get(k) is not False for k in ('delivery_enabled','order_enabled','selection_modified'))):
        raise ValueError('NEEDS_READ_ONLY_DIRECTION_SIDECAR')
    if aside.get('persistence_context_schema') is not None:
        raise ValueError('PERSISTENCE_ALREADY_PRESENT')
    if price_inputs(aside['inputs'])!=price_inputs(provenance):
        raise ValueError('PERSISTENCE_PRICE_SOURCE_MISMATCH')
    appended=[]
    counts=Counter()
    for code,row in indexed(aside['rows']).items():
        if code not in states or states[code][:2]!=(row['market'],row['close']):
            raise ValueError('PERSISTENCE_SIDECAR_IDENTITY_MISMATCH')
        evidence=states[code][2]
        counts[row['record_source']+' / '+evidence['label']]+=1
        appended.append(row|{'attention_persistence_context':evidence|{'price_structure_reference':structure_guard(row)}})
    return aside|{'persistence_context_schema':SCHEMA_PERSISTENCE,
                  'persistence_context_counts':dict(counts),'rows':appended}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,action='append',required=True)
    p.add_argument('--sidecar',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    aside=json.loads(a.sidecar.read_text())
    df,calendar,_,sources=load_archives([(Path(file),sha) for file,sha in a.archive])
    result=enrich(aside,sources,current_context(df,calendar,aside['asof']))
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    main()
