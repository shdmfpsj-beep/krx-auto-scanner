"""Matched-date research comparison; fixed slot diagnostic, not portfolio returns."""
from collections import Counter
from math import isfinite

from statistics import mean

COHORTS=('compression_on_archived_dates','archived_top5')
RECOGNIZED_PASS={'PASS_NO_FILL','PASS_OPEN_BELOW_STOP','PASS_INVALIDATED'}
MIN_MATCHED_DAYS=60
MIN_MODELED_PER_SIDE=30
MIN_BLOCKS=3
STRESS_PCT=-10.0
PRIMARY_ENTRY_WINDOW=1


def paired(dates, sessions, detail, window=PRIMARY_ENTRY_WINDOW):
    """Compare equal dates and fixed five signal slots, explicitly retaining CASH."""
    dates=sorted(set(dates))
    index={d:i for i,d in enumerate(sessions)}
    if any(d not in index for d in dates):
        raise ValueError('MATCHED_DAY_OUTSIDE_PRICE_PANEL')
    chosen=set(dates)
    groups={(d,c):{} for d in dates for c in COHORTS}
    for row in detail:
        d,c=row['day'],row['cohort']
        if c not in COHORTS or d not in chosen or row['window']!=window:
            continue
        state=row['state']
        key=row['code']
        if row['full_followup'] is not True or key in groups[d,c] or len(groups[d,c])>=5:
            raise ValueError('INVALID_MATCHED_PLAN_SET')
        if not (state=='MODELED_EXIT' or state in RECOGNIZED_PASS or state.startswith(('AMBIGUOUS','SOURCE_GAP'))):
            raise ValueError('MATURE_SIGNAL_UNEXPECTED_STATE')
        if state=='MODELED_EXIT' and not isfinite(row['net_pct']):
            raise ValueError('NONFINITE_OUTCOME')
        groups[d,c][key]=row
    scenarios={'known_outcomes_only':[], 'both_unresolved_minus10':[],
               'adverse_to_research_minus10':[], 'adverse_to_baseline_minus10':[]}
    counts={c:Counter() for c in COHORTS}
    considered=[]
    for d in dates:
        v={}
        for c in COHORTS:
            rows=groups[d,c].values()
            realized=[r['net_pct'] for r in rows if r['state']=='MODELED_EXIT']
            counts[c].update(r['state'] for r in rows)
            counts[c]['EMPTY_SLOT']+=5-len(rows)
            if not rows:
                counts[c]['NO_SIGNAL_DAY']+=1
            unknown=sum(r['state'].startswith(('AMBIGUOUS','SOURCE_GAP')) for r in rows)
            v[c]=(sum(realized)/5,unknown)
        new,base=[v[c] for c in COHORTS]
        values=(new[0]-base[0],new[0]-base[0]+STRESS_PCT*(new[1]-base[1])/5,
                new[0]-base[0]+STRESS_PCT*new[1]/5,new[0]-base[0]-STRESS_PCT*base[1]/5)
        for key,val in zip(scenarios,values):
            scenarios[key].append(val)
        considered.append(index[d]//20)
    summaries={k:round(mean(v),5) if v else None for k,v in scenarios.items()}
    reasons=[]
    if len(dates)<MIN_MATCHED_DAYS:reasons.append('MATCHED_DATE_COUNT_BELOW_60')
    if any(counts[c]['MODELED_EXIT']<MIN_MODELED_PER_SIDE for c in COHORTS):
        reasons.append('MODELED_EXITS_BELOW_30_IN_EITHER_COHORT')
    # Only blocks with >= 10 paired observations count toward time coverage.
    blocks={k:n for k,n in Counter(considered).items() if n>=10}
    if len(blocks)<MIN_BLOCKS:reasons.append('TIME_BLOCK_COVERAGE_BELOW_3')
    if summaries['adverse_to_research_minus10'] is not None and summaries['adverse_to_research_minus10']<=0:
        reasons.append('NO_EDGE_UNDER_ADVERSE_SENSITIVITY')
    return {'entry_window':window,'matched_dates':dates,'matched_date_count':len(dates),
            'diagnostic':'Equal-weight per five daily signal slots; zero for empty/PASS, not investable portfolio return.',
            'stress_note':'Minus 10% on unresolved slots is a sensitivity assumption, not a loss bound.',
            'cohort_state_counts':{c:dict(v) for c,v in counts.items()},
            'positive_difference_favors_research_pp':summaries,'covered_20_session_blocks':len(blocks),
            'comparison_status':'INSUFFICIENT_OR_NOT_BETTER' if reasons else 'READY_FOR_INDEPENDENT_REVIEW_NOT_LIVE',
            'blockers':reasons,'live_promotion_enabled':False}
