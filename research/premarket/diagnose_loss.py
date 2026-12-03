#!/usr/bin/env python3
"""Decompose a fixed backtest without changing signal selection or fill rules."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean, median

def audit(rows, later_start, cohort):
    plans = [r for r in rows if r['cohort'] == cohort and r['window'] == 1 and r['full_followup']]
    sections = {'all': plans, 'earlier': [r for r in plans if r['day'] < later_start],
                'later': [r for r in plans if r['day'] >= later_start]}
    result = {}
    for key, data in sections.items():
        exits = [r for r in data if r['state'] == 'MODELED_EXIT']
        count = len(exits)
        perf = {}
        for reason in ('CLOSE_STOP', 'TIME_EXIT'):
            trades = [r for r in exits if r['exit_reason'] == reason]
            vals = [r['net_pct'] for r in trades]
            perf[reason] = {
                'count': len(trades), 'mean': round(mean(vals), 4) if vals else None,
                'contribution_pct_points': round(sum(vals) / count, 4) if count else None,
                'worse_than_minus_5': sum(v < -5 for v in vals),
                'reached_10pct_close': sum(r['max_close_gain_pct'] >= 10 for r in trades),
            }
        gains = [r['net_pct'] for r in exits]
        gross = [100 * (r['exit_price_assumed'] / r['entry_price_assumed'] - 1) for r in exits]
        result[key] = {'signals': len(data), 'states': dict(Counter(r['state'] for r in data)),
            'exits': count, 'mean_net': round(mean(gains), 4) if count else None,
            'median_net': round(median(gains), 4) if count else None,
            'mean_before_costs': round(mean(gross), 4) if count else None,
            'wins': sum(v > 0 for v in gains), 'reasons': perf}
    return result

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('backtest_dir', type=Path)
    args = p.parse_args()
    report = json.loads((args.backtest_dir / 'report.json').read_text())
    rows = json.loads((args.backtest_dir / 'replay_details.json').read_text())
    if report.get('schema') != 'C3_PREMARKET_RESEARCH_V1' or report.get('mode') != 'backtest':
        p.error('expected a C3 premarket backtest report')
    results = {c: audit(rows, report['holdout_first_signal_day'], c)
               for c in ('compression', 'turnover_proxy')}
    for cohort, splits in results.items():
        for key, scope in (('all','mature'), ('later','later_slice')):
            shown = splits[key]
            ref = report['cohorts'][cohort]['1'][scope]
            if (shown['signals'], shown['exits'], shown['mean_net']) != (
                    ref['signals'], ref['modeled_exits'], ref['mean_net_pct']):
                p.error(f'report and replay details disagree: {cohort} / {scope}')
    print(json.dumps(results, indent=2))
