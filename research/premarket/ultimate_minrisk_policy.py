"""ULTIMATE minimal risk / 95:5 research policy. Does not authorize delivery."""
from collections import defaultdict
from math import isfinite
from swing_core_finance import cash_risk
from ultimate_shadow_score import WEIGHTS as PREVIOUS_WEIGHTS, score as previous_score

WEIGHTS={'structure':35,'turnover':25,'relative_strength':20,'sector':15,'growth':5}
# Unknown flags are never silently downgraded. Ordinary valuation, leverage and
# earnings metrics are not proof of delisting, default or material uncertainty.
OPTIONAL_PENDING=frozenset({
    'ANNUAL_GROSS_LEVERAGE_UNVERIFIED','RECENT_GROSS_LEVERAGE_UNVERIFIED',
    'LOSS_TREND_UNVERIFIED','CURRENT_OPERATING_LOSS_REVIEW',
    'RECENT_LIQUIDITY_UNVERIFIED',
    'roe','roic','roe_pct','roic_pct','per','pbr','PER','PBR','ROE','ROIC',
})
METRIC_ONLY_VETO=frozenset({
    'ANNUAL_GROSS_LEVERAGE_OVER_EXISTING_CAP','RECENT_GROSS_LEVERAGE_OVER_EXISTING_CAP',
    'EXISTING_LEVERAGE_CEILING_300PCT','RECENT_EXISTING_LEVERAGE_CEILING_300PCT',
    'PERSISTENT_OPERATING_LOSSES',
})
# Material unresolved liquidity/sector solvency and audit/capital/listing remain
# mandatory. A prior established rejection must be reconciled, not silently cleared.
def minimal_risk(row,capital,listing_state=None):
    old=cash_risk(row,capital,listing_state)
    pending=set(old['pending']); blocked=set(old['blocked'])
    warnings=(pending & OPTIONAL_PENDING)|(blocked & METRIC_ONLY_VETO)
    pending-=OPTIONAL_PENDING; blocked-=METRIC_ONLY_VETO
    if row.get('financial_verdict')=='REJECTED_FINANCIAL_RISK' and not blocked:
        pending.add('PRIOR_HARD_RISK_RECONCILIATION_REQUIRED')
    if (row.get('decision_basis') or {}).get('source_validated') is not True:
        pending.add('OFFICIAL_FINANCIAL_SOURCE_UNVERIFIED')
    status='FAIL' if blocked else 'REVIEW_REQUIRED' if pending else 'CORE_PASS'
    return dict(status=status,pending=sorted(pending),blocked=sorted(blocked),
                optional_missing=sorted(set(old['optional_missing'])|warnings),
                prior_core_status=old['status'],prior_core_pending=old['pending'],
                prior_core_blocked=old['blocked'],trade_approved=False)

def reweight(old):
    """Same independently validated component fractions; no missing-data scaling."""
    c=old['components']
    if set(c)!=set(WEIGHTS):raise ValueError('UNMATCHED_SCORE_COMPONENTS')
    components={}
    for k,weight in WEIGHTS.items():
        v=c[k]
        if v is not None and (type(v) not in (int,float) or not isfinite(v) or not 0<=v<=PREVIOUS_WEIGHTS[k]):
            raise ValueError('INVALID_COMPONENT')
        components[k]=None if v is None else round(weight*v/PREVIOUS_WEIGHTS[k],3)
    observed=tuple(k for k in WEIGHTS if components[k] is not None)
    points=round(sum(components[k] for k in observed),3);weight=sum(WEIGHTS[k] for k in observed)
    return dict(components=components,evidence=observed,growth_basis=old.get('growth_basis'),
                observed_points=points,observed_weight=weight,full_score=points if weight==100 else None,
                unknown_components=[k for k in WEIGHTS if k not in observed])

def score(row,metrics,sector):
    return reweight(previous_score(row,metrics,sector))

def price_class(row,core,duplicate=False):
    """Historical snapshot eligibility only; not a current execution signal."""
    if duplicate:return 'DUPLICATE_EXCLUDED'
    if core and core['status']=='FAIL':return 'REJECTED_CORE_RISK'
    state=row.get('entry_status')
    if state not in ('ENTRY_READY','NEAR_ENTRY'):
        return 'WATCH'
    lo,hi,stop,close,r1=(row.get(k) for k in ('entry_low','entry_high','stop_ref','close','r1_ref'))
    if (not all(type(x) in (int,float) and isfinite(x) for x in (lo,hi,stop,close,r1))
        or not 0<stop<lo<=hi<r1 or (hi-stop)*100>5*hi
        or row.get('geometry_validated') is not True):
        return 'WATCH'
    # No widened price gate: exact inherited native geometry plus range validation.
    if state=='ENTRY_READY' and not lo<=close<=hi:return 'WATCH'
    if state=='NEAR_ENTRY' and not hi<close<=hi*1.02:return 'WATCH'
    if not core or core['status']!='CORE_PASS':return 'REVIEW'
    return 'TOP_A_ELIGIBLE' if state=='ENTRY_READY' else 'TOP_B_ELIGIBLE'

def final_class(price,core):
    if price=='DUPLICATE_EXCLUDED':return price
    if core and core['status']=='FAIL':return 'REJECTED_CORE_RISK'
    if not core or core['status']!='CORE_PASS':return 'REVIEW'
    return price

def grouped_ranks(rows):
    groups=defaultdict(list)
    for r in rows:
        s=r['new_score']
        if r['new_state']=='DUPLICATE_EXCLUDED' or not s['evidence']:continue
        groups[(tuple(s['evidence']),s.get('growth_basis'))].append(r)
    result=[]
    for (evidence,basis),g in groups.items():
        def order(field):
            values=sorted({x[field]['observed_points'] for x in g},reverse=True)
            return {v:1+sum(1 for x in g if x[field]['observed_points']>v) for v in values}
        prior,new=order('old_score'),order('new_score')
        result.append(dict(evidence=evidence,growth_basis=basis,old_weight=g[0]['old_score']['observed_weight'],
            new_weight=g[0]['new_score']['observed_weight'],rows=[dict(code=x['code'],
            old_points=x['old_score']['observed_points'],new_points=x['new_score']['observed_points'],
            old_rank=prior[x['old_score']['observed_points']] if len(g)>1 else None,
            new_rank=new[x['new_score']['observed_points']] if len(g)>1 else None) for x in g]))
    return result
