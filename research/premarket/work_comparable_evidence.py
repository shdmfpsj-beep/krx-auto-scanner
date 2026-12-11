"""Research-only postprocessing for an already verified same-raw WORK comparison."""
from collections import defaultdict
from math import isfinite

WEIGHTS={'structure':35,'turnover':15,'relative_strength':5}
BASIS='WORK_PINNED_SAME_DAY_PRICE_AND_TURNOVER_ONLY'
REQUIRED=('FRESH_OFFICIAL_CLOSE','VERIFY_RESTRICTIONS_RIGHTS_AND_DUPLICATE',
          'INDEPENDENT_FINANCE_REQUIRED')

def diagnostic_groups(rows):
    groups=defaultdict(list)
    for row in rows:
        state=row.get('ultimate')
        if state not in ('REVIEW','WATCH') or row.get('trade_approved') is not False:
            continue
        comp=(row.get('price_score_diagnostic') or {}).get('components') or {}
        points={k:comp[k] for k,w in WEIGHTS.items() if type(comp.get(k)) in (int,float)
                and isfinite(comp[k]) and 0<=comp[k]<=w}
        if points:
            groups[(state,tuple(points))].append((row['code'],round(sum(points.values()),3)))
    result=[]
    for (state,axes),members in sorted(groups.items()):
        if len(members)<2:
            continue
        sorted_rows=sorted(members,key=lambda t:(-t[1],t[0]))
        ranks={}
        for i,(_,value) in enumerate(sorted_rows,1):
            ranks.setdefault(value,i)
        result.append({'classification':state,'evidence':list(axes),'source_basis':BASIS,
                       'denominator':sum(WEIGHTS[k] for k in axes),
                       'rows':[{'code':code,'diagnostic_points':value,'diagnostic_rank':ranks[value]}
                               for code,value in sorted_rows]})
    return result

def watch_followup(row, *, independent=False):
    if row.get('trade_approved') is not False:
        raise ValueError('EXPECTED_RESEARCH_ONLY_ROW')
    if independent:
        return {'status':'WATCH_ONLY_NEW_DATED_CONFIRMATIONS_REQUIRED',
                'conditions':('RECONFIRM_SUPPORT_WITHOUT_INVALIDATION','CONFIRM_INDEPENDENT_SIGNAL_INTERSECTION',
                              'CALCULATE_FRESH_NONCHASE_BAND_AND_RISK_AT_MOST_5PCT',*REQUIRED),
                'prior_band_reusable':False,'trade_approved':False}
    lo,hi=row.get('entry') or (None,None)
    stop=row.get('stop')
    valid=all(type(x) is int for x in (lo,hi,stop)) and 0<stop<lo<=hi and 20*(hi-stop)<=hi
    conditions=(('RECOMPUTE_BAND_AFTER_SUPPORT_RECHECK' if valid else 'WAIT_FOR_NEW_CONFIRMED_SUPPORT'),
                'ONLY_REVIEW_FRESH_BAND_IF_RISK_AT_MOST_5PCT',
                'NO_CHASE_AND_OUTSIDE_NEW_BAND_PASS',*REQUIRED)
    return {'status':'WATCH_ONLY_NEW_DATED_CONFIRMATIONS_REQUIRED','conditions':conditions,
            'prior_band_reusable':False,'trade_approved':False}

def attach(result):
    if (result.get('trade_approved') is not False or result.get('production_applied') is not False
            or result.get('status')!='RESEARCH_HOLD_DATA_INCOMPLETE'
            or result.get('top_a')!=0 or result.get('top_b')!=0):
        raise ValueError('EXPECTED_VERIFIED_NO_SEND_WORK_RESEARCH')
    rows=result['rows']; watch=result['independent_watch_rows']
    all_rows=rows+watch
    if any(r.get('trade_approved') is not False for r in all_rows) or len({r['code'] for r in all_rows})!=len(all_rows):
        raise ValueError('DUPLICATE_OR_UNSAFE_WORK_ROW')
    return result|{'rank_scope':'PARTIAL_TECHNICAL_SAME_EVIDENCE_ONLY_NEVER_FINAL_RANK',
        'diagnostic_rank_groups':diagnostic_groups(rows),
        'strategy_score_overlay':{'CAN_SLIM':0,'SEPA':0,'VCP':0},
        'rows':[r|{'next_check':watch_followup(r)} if r['ultimate']=='WATCH' else r for r in rows],
        'independent_watch_rows':[r|{'next_check':watch_followup(r,independent=True)} for r in watch]}
