#!/usr/bin/env python3
"""Offline loss attribution and fixed tighter entry ceiling, with unchanged structural stop."""
import argparse
import json
from dataclasses import replace
from pathlib import Path
from statistics import mean

from scanner import HOLD, load_archives, replay
from setup_comparison import SETUPS, WARMUP, metrics, plans_for, prepare

CAP = 3  # Hypothesis fixed before running; compare with original cap, not a parameter sweep.


def tighter_plan(plan):
    # Exactly compare integer KRW; cap is not a closer artificial stop.
    high = min(plan.high, 100 * plan.stop // (100 - CAP))
    if high < plan.low:
        return None
    return replace(plan, high=high)


def exit_components(result, plan, dates, ix, bars):
    if result['state'] != 'MODELED_EXIT':
        return None
    entry = result['entry_price_assumed']
    op = result['exit_price_assumed']
    trigger = dates[ix[result['exit_day']]-1]
    close = bars[trigger, plan.code].c
    close_part = 100*(close-entry)/entry
    gap_part = 100*(op-close)/entry
    return {'entry_to_trigger_close_pp':close_part, 'exit_open_gap_pp':gap_part,
            'assumed_cost_pp':result['net_pct']-close_part-gap_part,
            'net_pct':result['net_pct'],
            'held_sessions':ix[result['exit_day']]-ix[result['entry_day']],
            'exit_reason':result['exit_reason']}


def attribution(parts):
    exits = [r for r in parts if r is not None]
    def section(rows):
        def m(k):
            return round(mean(r[k] for r in rows),4) if rows else None
        out = {k:m(k) for k in ('entry_to_trigger_close_pp','exit_open_gap_pp','assumed_cost_pp',
                                 'net_pct','held_sessions')}
        return out | {'count':len(rows),'within_5_sessions':sum(r['held_sessions']<=5 for r in rows)}
    return {'all':section(exits), **{k:section([r for r in exits if r['exit_reason']==k])
                                    for k in ('CLOSE_STOP','TIME_EXIT')}}


def run(specs):
    df, calendar, bars, proof = load_archives(specs)
    ix = {d:i for i,d in enumerate(calendar)}
    dates = calendar[WARMUP:-HOLD-1]
    if not dates:
        raise ValueError('NO_COMPARABLE_DATES')
    split = len(dates)*2//3
    x = prepare(df, calendar)
    x = x[x.ix>=WARMUP]
    report = {}
    for kind in SETUPS:
        signals = plans_for(x,calendar,kind)
        all_days = []
        for day in dates:
            rows = []
            for plan in signals.get(day,[]):
                new = tighter_plan(plan)
                original = replay(plan,calendar,bars,1)
                trial = replay(new,calendar,bars,1) if new else {'state':'PASS_NO_FEASIBLE_PRICE_AT_TIGHT_CAP'}
                rows.append((plan,new,original,trial))
            all_days.append(rows)
        arm = {}
        for name, ds, weeks in (('all',dates,all_days),('later',dates[split:],all_days[split:])):
            rows = [r for day in weeks for r in day]
            old = [A for _,_,A,_ in rows]
            new = [B for _,_,_,B in rows]
            arm[name] = {
                'original':metrics(old,ds,sum(bool(w) for w in weeks)),
                'tighter':metrics(new,ds,sum(any(r[1] is not None for r in w) for w in weeks)),
                'original_exit_attribution':attribution(exit_components(A,p,calendar,ix,bars) for p,_,A,_ in rows),
                'tighter_exit_attribution':attribution(exit_components(B,q,calendar,ix,bars)
                                                      for _,q,_,B in rows if q),
                'tight_missing_price_band':sum(q is None for _,q,_,_ in rows),
                'both_modeled':sum(A['state']==B['state']=='MODELED_EXIT' for _,_,A,B in rows),
                'only_tighter_modeled':sum(A['state']!='MODELED_EXIT' and B['state']=='MODELED_EXIT' for _,_,A,B in rows),
                'only_original_modeled':sum(A['state']=='MODELED_EXIT' and B['state']!='MODELED_EXIT' for _,_,A,B in rows),
            }
        report[kind] = arm
    return {'experiment':'FIXED_ENTRY_CAP_ATTRIBUTION_V1','status':'EXPLORATORY_NOT_FOR_LIVE',
            'universe':'TECHNICAL_ONLY_NOT_ACTUAL_NEXTGEN','hold_sessions':HOLD,
            'entry_window':1,'original_cap_pct':5,'trial_cap_pct':CAP,'sessions':len(calendar),
            'signal_dates':dates,'later_start':dates[split],'provenance':proof,'cohorts':report}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', action='append', nargs=2, required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    with args.out.open('x',encoding='utf-8') as f:
        json.dump(run([(Path(path),sha) for path,sha in args.archive]),f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    main()
