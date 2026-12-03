#!/usr/bin/env python3
"""Offline, exploratory three-setup comparison on identical historical dates.

Run: python research/premarket/setup_comparison.py --archive PATH SHA256 \
    [--archive PATH SHA256 ...] --out comparison.json

EARLY reuses the prior compression rule and geometry. PULLBACK requires
5-day MA above 20-day MA, latest close above 20-day MA but at/below
5-day MA; it uses the same support, resistance, and entry geometry as EARLY.
BREAKOUT requires a fresh close above the prior 20-session high after
the preceding close was at/below its own prior high. The breakout close
must be within 2% above the pivot; the pivot is the reference for the
price band and structural risk. All plan limits are at or below signal close.

This is not a prospective holdout or a comparison with live TOP5.
Research-only price data lack point-in-time sector and financial approvals.
No automatic delivery, executable orders, or production integration.
"""
import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean

from scanner import HOLD, Plan, features, load_archives, make_plan, replay, select, summary

EXPERIMENT = 'PREMARKET_SETUPS_EXPLORATORY_V1'
SETUPS = ('EARLY', 'BREAKOUT', 'PULLBACK')
WARMUP = 21  # prior 20-session high on the preceding session
SLOTS = 5
STRESS = -10.0
UNCERTAIN = ('AMBIGUOUS', 'SOURCE_GAP', 'CENSORED')


def prepare(df, calendar):
    h = df.sort_values(['code', 'day']).copy()
    g = h.groupby('code', sort=False)
    h['prior_c'] = g.c.shift(1)
    h['prior_pivot'] = g.h.transform(lambda s: s.shift(2).rolling(20).max())
    ix = {day:i for i,day in enumerate(calendar)}
    h.loc[h.day.map(ix) - g.day.shift(21).map(ix) != 21, 'prior_pivot'] = float('nan')
    h['ma5'] = g.c.transform(lambda s: s.rolling(5).mean())
    h['ma20'] = g.c.transform(lambda s: s.rolling(20).mean())
    return features(h, calendar)


def breakout_plan(row):
    pivot = int(row.resistance)
    try:
        return Plan(row.day, row.code, row.name, row.market,
                    max(pivot, math.ceil(row.c * .98)), int(row.c), pivot - 1, None,
                    round(float(row.compression), 4), int(row.liquid))
    except ValueError:
        return None


def plans_for(x, calendar, setup):
    if setup == 'EARLY':
        return select(x, calendar, 'compression', maximum=SLOTS)
    if setup == 'BREAKOUT':
        candidates = x[(x.c > x.resistance) & (x.c * 100 <= x.resistance * 102) &
                       (x.prior_c <= x.prior_pivot)].copy()
        candidates['quality'] = candidates.c / candidates.resistance - 1
        builder = breakout_plan
    elif setup == 'PULLBACK':
        candidates = x[(x.ma5 > x.ma20) & (x.c > x.ma20) & (x.c <= x.ma5)].copy()
        candidates['quality'] = (candidates.c - candidates.support) / candidates.c
        builder = make_plan
    else:
        raise ValueError('UNKNOWN_SETUP')
    candidates = candidates.sort_values(['day','quality','liquid','code'],
                                        ascending=[True,True,False,True])
    results = {}
    last_selected = {}
    for day, group in candidates.groupby('day', sort=True):
        bucket = []
        for row in group.itertuples(index=False):
            if row.ix - last_selected.get(row.code, -100) <= 20:
                continue
            plan = builder(row)
            if plan is None:
                continue
            bucket.append(plan)
            last_selected[row.code] = row.ix
            if len(bucket) == SLOTS:
                break
        if bucket:
            results[day] = bucket
    return results


def metrics(rows, dates, signal_days):
    modeled = [r for r in rows if r['state'] == 'MODELED_EXIT']
    net = sum(r['net_pct'] for r in modeled)
    unresolved = sum(r['state'].startswith(UNCERTAIN) for r in rows)
    slots = SLOTS * len(dates)
    reasons = Counter(r['exit_reason'] for r in modeled)
    return summary(rows) | {
        'cash_no_signal_days': len(dates) - signal_days,
        'eligible_days': len(dates), 'days_with_signals': signal_days,
        'blank_slots': slots - len(rows), 'unresolved': unresolved,
        'close_stop_count': reasons['CLOSE_STOP'],
        'modeled_exits_below_minus_5': sum(r['net_pct'] < -5 for r in modeled),
        'modeled_net_sum_per_slot_pct': round(net/slots, 4) if slots else None,
        'stressed_net_per_slot_pct': round((net+unresolved*STRESS)/slots, 4) if slots else None,
    }


def horizon_statistics(rows, date_index):
    """Conditional measurements limited to modeled, resolved exits."""
    resolved = [r for r in rows if r['state'] == 'MODELED_EXIT']
    losses = [r['net_pct'] for r in resolved if r['net_pct'] < 0]
    def avg(xs):
        xs = list(xs)
        return round(mean(xs), 4) if xs else None
    count = len(resolved)
    takeaways = {
        'mean_net_loss_pct':avg(losses),
        'mean_max_favorable_close_pct':avg(r['max_close_gain_pct'] for r in resolved),
        'mean_max_observed_adverse_pct':avg(r['max_adverse_pct'] for r in resolved),
        'mean_holding_sessions_to_exit_open':avg(date_index[r['exit_day']]-date_index[r['entry_day']]
                                               for r in resolved),
    }
    takeaways['target_close_observation_pct'] = {
        str(target): round(100*sum(r['max_close_gain_pct']>=target for r in resolved)/count,4) if count else None
        for target in (10,15,20)
    }
    return takeaways


def run(specs, asof=None):
    df, calendar, bars, proof = load_archives(specs)
    cutoff = asof or calendar[-1]
    if cutoff not in calendar:
        raise ValueError('UNKNOWN_ASOF')
    calendar = calendar[:calendar.index(cutoff)+1]
    if len(calendar) <= WARMUP+HOLD+1:
        raise ValueError('NO_FULLY_OBSERVED_SIGNAL_DAYS')
    df = df[df.day<=cutoff]
    # Signal day d, entry d+1, 20th holding day d+20, exit proxy d+21.
    dates = calendar[WARMUP:-HOLD-1]
    x = prepare(df, calendar)
    # Begin all experiments on the same warmup date with fresh duplicate history.
    x = x[x.ix>=WARMUP]
    # Split the available sample chronologically; this isn't unseen data.
    split = len(dates)*2//3
    subsets = {'all': dates, 'earlier': dates[:split], 'later': dates[split:]}
    cohorts = {}
    horizons = {}
    date_index = {d:i for i,d in enumerate(calendar)}
    for name in (*SETUPS, 'TURNOVER_PROXY'):
        signals = select(x, calendar, 'turnover', maximum=SLOTS) if name == 'TURNOVER_PROXY' else plans_for(x,calendar,name)
        horizons[name] = {}
        for holding_period in (5,10,HOLD):
            by_day = {d:[replay(p,calendar,bars,1,hold=holding_period) for p in signals.get(d,[])] for d in dates}
            levels = {}
            for scope, ds in subsets.items():
                rows = [r for d in ds for r in by_day[d]]
                levels[scope] = (metrics(rows,ds,sum(bool(by_day[d]) for d in ds))
                                 | horizon_statistics(rows,date_index))
            horizons[name][str(holding_period)] = levels
        cohorts[name] = horizons[name][str(HOLD)]
    return {'experiment': EXPERIMENT, 'status':'EXPLORATORY_TECHNICAL_ONLY',
            'asof':cutoff,'source_sessions':len(calendar),'sources':proof,
            'signal_dates':dates,'later_start':dates[split], 'entry_window':1,
            'hold_sessions':HOLD,'cost_bps':{'entry':15,'exit':25},
            'unresolved_stress_pct':STRESS, 'cohorts':cohorts, 'horizons':horizons}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', action='append', nargs=2, required=True)
    p.add_argument('--asof')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    result = run([(Path(path), sha) for path,sha in args.archive], args.asof)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(result,out,indent=2,allow_nan=False)
        out.write('\n')


if __name__ == '__main__':
    main()
