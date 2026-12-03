#!/usr/bin/env python3
"""Shadow NEXTGEN research: rising turnover share while price remains compressed."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from attention_context import indexed, LIQUIDITY_RESEARCH_FLOOR
from attention_persistence import SCHEMA_PERSISTENCE, structure_guard
from direction_context import price_inputs
from scanner import load_archives

SCHEMA='NEXTGEN_EARLY_ATTENTION_SHADOW_V1'
DAYS=23


def shape(shares, closes, highs, lows):
    """20-session baseline + three recent sessions. No realized trade return."""
    base=median(shares[:20])
    prev,middle,last=(v/base for v in shares[20:])
    daily_spans=[(hi-lo)/c for hi,lo,c in zip(highs,lows,closes)]
    baseline=median(daily_spans[:20])
    compression=median(daily_spans[20:])/baseline if baseline else None
    three_day_move=closes[-1]/closes[-4]-1
    older_high=max(highs[:-3])
    # Two steps and a 2x ceiling distinguish early pickup from a one-day spike.
    pressure=1.10 <= middle < last < 2 and middle > prev and last >= 1.25 and median(shares[20:])/base < 1.35
    contained=(compression is not None and compression<=.85 and
               -.02 <= three_day_move <= .035 and closes[-1] <= older_high)
    return {'observed':bool(pressure and contained),
            'recent_share_multiples':[round(x,4) for x in (prev,middle,last)],
            'range_ratio':round(compression,4) if compression is not None else None,
            'three_session_change_pct':round(three_day_move*100,4),
            'turnover_step_only':bool(pressure),
            'price_contained':bool(contained)}


def observe(frame,calendar,asof,*,diagnostics=None):
    if asof not in calendar or calendar.index(asof)<DAYS-1:
        raise ValueError('EARLY_SIGNAL_NEEDS_23_VERIFIED_SESSIONS')
    end=calendar.index(asof)+1
    days=calendar[end-DAYS:end]
    panel=frame.loc[frame.day.isin(days)].copy()
    if (panel.duplicated(['day','code']).any() or (panel.turn<=0).any()
            or set(panel.market)!={'KOSPI','KOSDAQ'} or len(panel.groupby(['day','market']))!=2*DAYS):
        raise ValueError('INVALID_PAIRED_EARLY_ATTENTION_PANEL')
    panel['share']=panel.turn/panel.groupby(['day','market']).turn.transform('sum')
    panel=panel.sort_values(['market','code','day'])
    result={}
    counts=Counter(eligible_liquid_comparable=0, turnover_step_only=0, price_contained=0)
    for (market,code),g in panel.groupby(['market','code'],sort=False):
        if len(g)!=DAYS or g.day.tolist()!=days or g.shares.nunique()!=1:
            continue
        change=(100*g.c.pct_change()-g.change).abs().iloc[1:]
        if (change>=.08).any() or median(g.turn.iloc[:20])<LIQUIDITY_RESEARCH_FLOOR:
            continue
        evidence=shape(g.share.tolist(),g.c.tolist(),g.h.tolist(),g.l.tolist())
        counts['eligible_liquid_comparable']+=1
        for label in ('turnover_step_only','price_contained'):
            counts[label]+=int(evidence[label])
        if evidence['observed']:
            result[code]=(market,int(g.c.iloc[-1]),evidence)
    if diagnostics is not None:
        diagnostics.update(counts)
    return result


def shadow_gate(row):
    d=row.get('archived_native_decision') or {}
    if row['record_source']!='ARCHIVED_NEXTGEN':
        return 'OBSERVATION_ONLY_NO_NATIVE_ADMISSION'
    if d.get('financial_verdict')!='PASS':
        return 'OBSERVATION_ONLY_NATIVE_FINANCE_NOT_PASS'
    if (d.get('status') not in ('ENTRY_READY','NEAR_ENTRY') or d.get('top5') is not True):
        return 'OBSERVATION_ONLY_NOT_CURRENT_NATIVE_TOP5'
    if structure_guard(row)!='VERIFIED_NATIVE_BAND_UNCHANGED_NOT_ADMISSION':
        return 'OBSERVATION_ONLY_NO_VERIFIED_NATIVE_5PCT_BAND'
    p=row['archived_native_price_fields']
    if row['close']>p['entry_high']:
        return 'OBSERVATION_ONLY_CLOSE_ABOVE_NATIVE_BAND'
    if row['close']<p['entry_low']:
        return 'NATIVE_TOP5_BAND_NOT_YET_REACHED'
    return 'NATIVE_TOP5_CLOSE_WITHIN_EXISTING_BAND_NOT_FILL'


def enrich(sidecar,provenance,observed):
    if (sidecar.get('persistence_context_schema')!=SCHEMA_PERSISTENCE or
            any(sidecar.get(k) is not False for k in ('order_enabled','delivery_enabled','selection_modified')) or
            sidecar.get('early_attention_schema') is not None):
        raise ValueError('EARLY_OVERLAY_REQUIRES_READ_ONLY_INTEGRATED_SIDECAR')
    if price_inputs(sidecar['inputs'])!=price_inputs(provenance):
        raise ValueError('EARLY_PRICE_SOURCE_MISMATCH')
    rows=indexed(sidecar['rows'])
    joined=[]
    counts=Counter()
    for code,row in rows.items():
        match=observed.get(code)
        if match is not None and match[:2]!=(row['market'],row['close']):
            raise ValueError('EARLY_SYMBOL_IDENTITY_MISMATCH')
        evidence=None
        if match is not None:
            gate=shadow_gate(row)
            evidence=match[2]|{'native_gate':gate,'scope':'OBSERVED_NOT_FORECAST_OR_ADMISSION'}
            counts[gate]+=1
        joined.append(row|{'early_attention_shadow':evidence})
    # Count undisplayed findings for discovery research without adding a user list.
    return sidecar|{'rows':joined,'early_attention_schema':SCHEMA,
                    'early_attention_research_counts':{'market_observations':len(observed),
                    'outside_existing_sidecar':len(set(observed)-set(rows)),
                    'existing_row_gates':dict(counts)}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,action='append',required=True)
    p.add_argument('--sidecar',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    sidecar=json.loads(a.sidecar.read_text())
    df,calendar,_,provenance=load_archives([(Path(path),sha) for path,sha in a.archive])
    counts={}
    result=enrich(sidecar,provenance,observe(df,calendar,sidecar['asof'],diagnostics=counts))
    result['early_attention_research_counts']['diagnostics']=counts
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
