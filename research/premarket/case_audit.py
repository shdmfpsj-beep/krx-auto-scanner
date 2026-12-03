#!/usr/bin/env python3
"""Offline case audit. Discovery dates are hindsight labels, never inputs to a selector."""
import argparse
import json
import math
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from scanner import baseline_by_date, load_archives, make_plan, replay
from setup_comparison import SETUPS, WARMUP, plans_for, prepare

CASES = ('비나텍','아이씨티케이','산일전기','에이엘로봇','엑스게이트','두산에너빌리티','삼성전기','SK하이닉스')
SOURCE_START = '20261130'
SOURCE_END = '20261202'
CLAIM_DAY = '20261201'
THRESHOLD = 10
PRE_SESSIONS = 20


def identify(df, calendar, names=CASES, first=SOURCE_START, last=SOURCE_END,
             claim=CLAIM_DAY, threshold=THRESHOLD):
    reporting = [d for d in calendar if first <= d <= last]
    if not reporting or claim not in reporting:
        raise ValueError('CLAIM_DAY_NOT_COVERED')
    source = df[df.day.isin(reporting) & df.name.isin(names)]
    for name in names:
        rows = source[source.name == name].sort_values('day')
        codes = rows.code.unique().tolist()
        if len(codes) != 1:
            yield {'name':name, 'identity':'AMBIGUOUS_OR_MISSING', 'codes':codes}
            continue
        if rows.day.duplicated().any():
            raise ValueError('DUPLICATE_CASE_ON_DATE')
        daily = {r.day:float(r.change) for r in rows.itertuples(index=False)}
        days = [d for d in reporting if daily.get(d,-math.inf) >= threshold]
        yield {'name':name,'identity':'VERIFIED_IN_WINDOW','code':codes[0],
               'market':rows.market.iloc[-1],'returns_pct':daily,
               'large_up_day':days[0] if days else None,
               'audit_reference':days[0] if days else claim,
               'anchor_status':'FIRST_THRESHOLD_IN_WINDOW' if days else 'NO_THRESHOLD_IN_WINDOW'}


def geometry(row):
    """A diagnostic, not a published NEXTGEN plan."""
    first = int(row.resistance)
    second = int(row.high60) if pd.notna(row.high60) and row.high60 > first else None
    plan = make_plan(row)
    return {'support_5d':int(row.support), 'resistance_prior_20d':first,
            'higher_resistance_prior_60d':second,
            'risk_at_close_pct':round(100*(row.c-int(row.support)+1)/row.c,4),
            'compression':round(float(row.compression),4),
            'plan':asdict(plan) if plan else None}


def matched_controls(x, prior, case, bars, comparison_day, exclude, limit=5):
    """Nearest matches ranked on prior information; outcomes attached afterward."""
    match = x[(x.day==prior)&(x.market==case.market)&~x.code.isin(exclude)].copy()
    match['distance'] = (match.liquid/case.liquid).map(lambda v: abs(math.log(v))) + (
        match.compression - case.compression).abs()
    result = []
    for p in match.sort_values(['distance','code']).head(limit).itertuples(index=False):
        bar = bars.get((comparison_day,p.code))
        value = float(bar.change) if bar else None
        result.append({'code':p.code,'name':p.name,'distance':round(p.distance,4),
                       'event_day_return_pct':value,
                       'reached_case_threshold':None if value is None else value>=THRESHOLD})
    return result


def run(specs, baseline_specs):
    df, calendar, bars, provenance = load_archives(specs)
    # Cut all model inputs at the last pre-reference date. Outcome labels come
    # from the immutable session data and cannot feed any selection function.
    identity = list(identify(df,calendar))
    references = [c['audit_reference'] for c in identity if 'audit_reference' in c]
    if not references:
        raise ValueError('NO_VERIFIED_CASES')
    limit = calendar.index(max(references))
    history = calendar[:limit]
    raw = df[df.day.isin(history)].sort_values(['code','day']).copy()
    g = raw.groupby('code', sort=False)
    index = {d:i for i,d in enumerate(calendar)}
    raw['high60'] = g.h.transform(lambda s:s.shift(1).rolling(60).max())
    raw.loc[raw.day.map(index)-g.day.shift(60).map(index)!=60,'high60'] = float('nan')
    x = prepare(raw,history)
    x = x[x.ix>=WARMUP].copy()
    lookup = {(r.day,r.code):r for r in x.itertuples(index=False)}
    selections = {name:plans_for(x,history,name) for name in SETUPS}
    production, proof = baseline_by_date(baseline_specs,calendar,df.set_index(['day','code']).market.to_dict()) if baseline_specs else ({},[])
    exclude = {c['code'] for c in identity if 'code' in c}
    for case in identity:
        if 'code' not in case:
            continue
        code = case['code']
        pos = index[case['audit_reference']]
        case['prior_price_observations'] = int(((df.code==code)&(df.day<calendar[pos])).sum())
        case['earlier_large_up_days_in_lookback'] = {
            day: float(bars[day, code].change) for day in calendar[max(0,pos-PRE_SESSIONS):pos]
            if (day, code) in bars and bars[day, code].change >= THRESHOLD}
        case['timeline'] = []
        for i in range(max(0,pos-PRE_SESSIONS),pos):
            day = calendar[i]
            qualified = lookup.get((day,code))
            entry = {'asof':day,'technical_universe_pass':qualified is not None,
                     'technical_snapshot':geometry(qualified) if qualified is not None else None,
                     'actual_top5_status':('NO_ARCHIVED_ACTUAL_RUN' if day not in production else
                         ('ACTUAL_TOP5_MATCH' if any(p.code==code for p in production[day]) else
                          ('ACTUAL_TOP5_OTHER_NAMES' if production[day] else 'ACTUAL_CASH'))),
                     'actual_financial_status':'NOT_RECONSTRUCTED',
                     'bare_early_geometry_reason': (
                         'OUTSIDE_RESEARCH_FEATURE_UNIVERSE' if qualified is None else
                         'COMPRESSION_ABOVE_THRESHOLD' if qualified.compression > .55 else
                         'CLOSE_AT_OR_ABOVE_PRIOR_RESISTANCE' if qualified.c >= qualified.resistance else
                         'PLANNED_RISK_ABOVE_5' if (qualified.c-qualified.support+1)*100>5*qualified.c else
                         'SCREEN_AND_GEOMETRY_ELIGIBLE_BEFORE_RANK_AND_DEDUP'),
                     'research_signals':{}}
            for k, by_day in selections.items():
                pick = next((p for p in by_day.get(day,[]) if p.code==code),None)
                if pick is None:
                    continue
                outcome = replay(pick,calendar,bars,1)
                entry['research_signals'][k] = {'plan':asdict(pick),
                    'next_session_strictly_before_event': i+1<pos,'replay_with_hindsight':outcome}
            case['timeline'].append(entry)
        # Use latest qualified pre-reference observation; no post-event filtering.
        prior = next((d for d in reversed(case['timeline']) if d['technical_universe_pass']),None)
        case['matched_prior_day'] = prior['asof'] if prior else None
        case['matched_controls'] = [] if prior is None else matched_controls(
            x,prior['asof'],lookup[prior['asof'],code],bars,case['audit_reference'],exclude)
    return {'schema':'EARLY_OPPORTUNITY_CASE_AUDIT_V1','sources':provenance,
            'source_sessions':len(calendar),'claim_day':CLAIM_DAY,
            'anchor_window':[SOURCE_START,SOURCE_END],'objective_label_pct':THRESHOLD,
            'actual_baseline_dates':list(sorted(production)),'baseline_provenance':proof,
            'technical_research_only':True,'cases':identity}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',required=True,nargs=2)
    p.add_argument('--baseline-archive',action='append',default=[],nargs=2)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    result = run([(Path(x),y) for x,y in a.archive],[(Path(x),y) for x,y in a.baseline_archive])
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    main()
