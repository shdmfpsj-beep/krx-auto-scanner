#!/usr/bin/env python3
"""Shadow bridge from price compression to attention pickup and follow-through."""
import argparse
from collections import Counter
import json
from pathlib import Path

from attention_context import indexed, LIQUIDITY_RESEARCH_FLOOR
from attention_persistence import SCHEMA_PERSISTENCE
from direction_context import price_inputs
from early_attention import DAYS, shape, shadow_gate
from scanner import load_archives
from statistics import median

SCHEMA='NEXTGEN_STAGED_ATTENTION_SHADOW_V1'
SETUP_LAG=3
FOLLOW_WINDOW=2
MIN_SESSIONS=DAYS+SETUP_LAG+FOLLOW_WINDOW


def sequence(days, points, closes, prior_returns_pp):
    """Return evidence known by the last session, not a backdated signal.

    `points` maps observed window end index to the early price/attention descriptor.
    `prior_returns_pp` holds stock-close return minus same-day market median.
    """
    end=len(days)-1
    if len(closes)!=len(days) or len(prior_returns_pp)!=len(days) or not days:
        raise ValueError('INVALID_SEQUENCE_ALIGNMENT')
    latest_event=None
    for event in range(end-FOLLOW_WINDOW,end+1):
        if not points.get(event,{}).get('turnover_step_only'):
            continue
        prior=[i for i in range(event-SETUP_LAG,event)
               if points.get(i,{}).get('price_contained') and
               not points[i].get('turnover_step_only')]
        if prior:
            latest_event=(prior[-1],event)
    if latest_event is None:
        current=points.get(end,{})
        if not (current.get('price_contained') or current.get('turnover_step_only')):
            return None
        label=('SIMULTANEOUS_NOT_STAGED' if current.get('observed') else
               'PRICE_SETUP_ONLY' if current.get('price_contained') else 'UNLINKED_TURNOVER_STEP')
        return {'stage':label,'known_asof':days[end],
                'setup_observed':days[end] if current.get('price_contained') else None,
                'turnover_observed':days[end] if current.get('turnover_step_only') else None,
                'followthrough_observed':None}

    setup,event=latest_event
    confirms=[]
    for j in range(event+1,end+1):
        if (closes[j]>max(closes[event:j]) and prior_returns_pp[j] is not None and
                prior_returns_pp[j]>0 and closes[j]<=closes[event]*1.035):
            confirms.append(j)
    if closes[end]>closes[setup]*1.035 or closes[end]>closes[event]*1.035:
        stage='ADVANCE_ALREADY_EXTENDED'
    elif closes[event]<min(closes[setup:event]) or closes[end]<min(closes[setup:event]):
        stage='COMPRESSED_SETUP_LOST'
    elif end==event:
        stage='EARLY_TURNOVER_AFTER_COMPRESSION'
    elif confirms and closes[end]>=closes[confirms[0]]:
        stage='PRICE_FOLLOWTHROUGH_OBSERVED'
    elif end-event==FOLLOW_WINDOW:
        stage='NO_FOLLOWTHROUGH_WITHIN_WINDOW'
    else:
        stage='WAITING_FOR_PRICE_CONFIRMATION'
    return {'stage':stage,'known_asof':days[end],'setup_observed':days[setup],
            'turnover_observed':days[event],
            'followthrough_observed':days[confirms[0]] if confirms else None}


def observe(frame, calendar, asof):
    if asof not in calendar or calendar.index(asof)<MIN_SESSIONS-1:
        raise ValueError('SHORT_STAGED_HISTORY')
    i=calendar.index(asof)+1
    days=calendar[i-MIN_SESSIONS:i]
    panel=frame.loc[frame.day.isin(days)].copy()
    if (panel.duplicated(['day','code']).any() or (panel.turn<=0).any() or
            set(panel.market)!={'KOSPI','KOSDAQ'} or len(panel.groupby(['day','market']))!=2*MIN_SESSIONS):
        raise ValueError('INVALID_STAGED_MARKET_PANEL')
    panel['share']=panel.turn/panel.groupby(['day','market']).turn.transform('sum')
    panel=panel.sort_values(['market','code','day'])
    before=panel.groupby(['market','code'],sort=False)
    previous=before.c.shift()
    day_index={d:j for j,d in enumerate(days)}
    # Market reference uses observed comparable same-market adjacent prices only.
    adjacent=panel.day.map(day_index)-before.day.shift().map(day_index)==1
    computed=100*(panel.c/previous-1)
    comparable=adjacent & panel.shares.eq(before.shares.shift()) & ((computed-panel.change).abs()<.08)
    safe=computed.where(comparable)
    panel['relative_pp']=safe-safe.groupby([panel.market,panel.day]).transform('median')
    found={}
    counts=Counter()
    for (market,code),g in panel.groupby(['market','code'],sort=False):
        if g.day.tolist()!=days or g.relative_pp.iloc[1:].isna().any():
            continue
        first=DAYS-1
        shares,closes,highs,lows,turn=[g[k].tolist() for k in ('share','c','h','l','turn')]
        points={}
        for j in range(first,len(days)):
            z=slice(j-DAYS+1,j+1)
            if median(turn[z][:20])>=LIQUIDITY_RESEARCH_FLOOR:
                points[j]=shape(shares[z],closes[z],highs[z],lows[z])
        if len(days)-1 not in points:
            continue
        counts['comparable_liquid']+=1
        signals=sequence(days,points,closes,g.relative_pp.tolist())
        if signals is not None:
            found[code]=(market,int(closes[-1]),signals)
            counts[signals['stage']]+=1
    return found,dict(counts)


def enrich(aside, provenance, found, counts):
    if (aside.get('persistence_context_schema')!=SCHEMA_PERSISTENCE or
            any(aside.get(k) is not False for k in ('order_enabled','delivery_enabled','selection_modified')) or
            aside.get('staged_attention_schema') is not None):
        raise ValueError('NEEDS_READ_ONLY_NATIVE_REPLAY')
    if price_inputs(aside['inputs'])!=price_inputs(provenance):
        raise ValueError('STAGED_PRICE_DIGEST_MISMATCH')
    rows=indexed(aside['rows'])
    out=[]
    overlap=Counter()
    for code,row in rows.items():
        matched=found.get(code)
        field=None
        if matched is not None:
            if matched[:2]!=(row['market'],row['close']) or matched[2]['known_asof']!=aside['asof']:
                raise ValueError('STAGED_SIGNAL_IDENTITY_MISMATCH')
            gate=shadow_gate(row)
            field=matched[2]|{'existing_native_gate':gate,'scope':'DESCRIPTIVE_NO_SELECTION_CHANGE'}
            overlap[(matched[2]['stage'],gate)]+=1
        out.append(row|{'staged_attention_shadow':field})
    return aside|{'rows':out,'staged_attention_schema':SCHEMA,'staged_attention_counts':{
        'market':counts,'outside_existing_rows':len(set(found)-set(rows)),
        'existing_row_breakdown':{' / '.join(k):v for k,v in sorted(overlap.items())}}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',nargs=2,action='append',required=True)
    parser.add_argument('--sidecar',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    aside=json.loads(args.sidecar.read_text())
    df,calendar,_,sources=load_archives([(Path(p),h) for p,h in args.archive])
    result=enrich(aside,sources,*observe(df,calendar,aside['asof']))
    with args.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
