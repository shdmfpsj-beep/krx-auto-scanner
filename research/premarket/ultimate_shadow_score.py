"""Non-operative research rubric: score verified observations, not missing data."""
from collections import defaultdict
from math import isfinite
import re

from ultimate_finance_aux import finance_points

WEIGHTS={'structure':35,'growth':25,'sector':20,'turnover':15,'relative_strength':5}
PROPOSED_WEIGHTS={'structure':35,'turnover':25,'relative_strength':20,'sector':15,'growth':5}

def finite(x):
    return type(x) in (int,float) and isfinite(x)

def positive_fraction(value, target):
    return max(0,min(1,value/target))

def growth_basis(q):
    """Scoring requires the verified standalone quarter; YTD summaries are descriptive."""
    year, period, division = (q.get(k) for k in ('fiscal_year','period','division'))
    if (q.get('basis') == 'VERIFIED_STANDALONE_QUARTER_YOY'
            and isinstance(year,str) and re.fullmatch(r'\d{4}',year)
            and period in ('11013','11012','11014') and division in ('CFS','OFS')):
        return (year,period,division)
    return None


def score(row, metrics, sector):
    pts={k:None for k in WEIGHTS}
    lo,hi=(row.get('band') or [None,None])
    stop,r1,price=(row.get(k) for k in ('stop','r1','close'))
    # Price/geometry evidence is not a financial safety or execution clearance.
    if (all(type(x) is int for x in (lo,hi,stop,r1,price))
            and 0<stop<lo<=hi<r1 and 20*(hi-stop)<=hi
            and 'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE' not in row.get('reasons',[])):
        access={'ENTRY_READY':12,'NEAR_ENTRY':8}.get(row.get('price_state'),0)
        pts['structure']=8+access+10*positive_fraction((r1-hi)/hi,.10)+5*(1-20*(hi-stop)/hi)
    q=row.get('growth') or {}
    sales, op, margin, improvement=(q.get(k) for k in ('sales_yoy_pct','operating_profit_krw','margin_pct','margin_yoy_pp'))
    op_pct=q.get('op_yoy_pct')
    basis=growth_basis(q)
    turnaround=q.get('state')=='TURNAROUND_REPORTED' and finite(op) and op>0
    if (basis and all(map(finite,(sales,op,margin,improvement)))
            and (op<=0 or turnaround or finite(op_pct))):
        op_signal=(8 if turnaround else 8*positive_fraction(op_pct,30) if op>0 else 0)
        pts['growth']=(8*positive_fraction(sales,20) + op_signal
                       +5*positive_fraction(margin,15)+4*positive_fraction(improvement,4))
    # Only the upstream verified leading, profitable operating segment is scoreable.
    if sector is True:
        pts['sector']=20
    value, rvol, rs=(metrics.get(k) for k in ('value20','rvol','rs'))
    if finite(value) and value>=0 and finite(rvol) and rvol>=0:
        # These are traded-value/participation proxies, not investor net flows.
        pts['turnover']=8*positive_fraction(value,2_000_000_000)+7*positive_fraction(rvol-1,.5)
    if finite(rs):
        pts['relative_strength']=5*positive_fraction(rs,.10)
    observed=tuple(k for k in WEIGHTS if pts[k] is not None)
    return {'components':{k:round(v,3) if v is not None else None for k,v in pts.items()},
            'evidence':observed,'growth_basis':basis if pts['growth'] is not None else None,
            'observed_weight':sum(WEIGHTS[k] for k in observed),
            'observed_points':round(sum(v for v in pts.values() if v is not None),3)}

def reweight(prior):
    """Apply WORK weights to the identical observed fractions, not to missing axes."""
    old=prior['components']
    if set(old)!=set(WEIGHTS):
        raise ValueError('INVALID_COMPARE_COMPONENTS')
    out={}
    for k,w in PROPOSED_WEIGHTS.items():
        val=old[k]
        if val is not None and (not finite(val) or not 0<=val<=WEIGHTS[k]):
            raise ValueError('INVALID_COMPARE_COMPONENT_VALUE')
        out[k]=None if val is None else round(w*val/WEIGHTS[k],3)
    observed=tuple(k for k,v in out.items() if v is not None)
    points=round(sum(out[k] for k in observed),3)
    denominator=sum(PROPOSED_WEIGHTS[k] for k in observed)
    return {'components':out,'evidence':observed,'growth_basis':prior.get('growth_basis'),
            'observed_points':points,'observed_weight':denominator,
            'full_score':points if denominator==100 else None}


def with_finance(prior, auxiliary):
    """Keep technical scales; add only the actually observed finance subweights."""
    current=reweight(prior)
    c=current['components']|{'growth':auxiliary['points'] if auxiliary['weight'] else None}
    axes=tuple(k for k,v in c.items() if v is not None)
    denominator=sum(PROPOSED_WEIGHTS[k] for k in axes if k!='growth')+auxiliary['weight']
    points=round(sum(c[k] for k in axes),3)
    confirmed_growth=next((x[1:] for x in auxiliary['evidence'] if x[0]=='growth'),None)
    return current|{'components':c,'evidence':axes,'growth_basis':confirmed_growth,'observed_weight':denominator,
        'observed_points':points,'full_score':points if denominator==100 else None,'finance':auxiliary}


def compare(rows, native, scan, sector_links, *, finance_evidence=None):
    grouped=defaultdict(list)
    for row in rows:
        code=row['code']
        prior=score(row,scan[code].get('metrics') or {},sector_links.get(code))
        q=row.get('growth') or {}
        supplied=(finance_evidence or {}).get(code,{})
        # Compare the valuation numerator to the existing exact archival close.
        val=supplied.get('valuation') or {}
        if val and (val.get('code')!=code or val.get('price')!=row.get('close')):
            supplied=supplied|{'valuation':None}
        scan_date=scan[code].get('asof')
        row_date=row.get('asof')
        asof=row_date or scan_date
        if row_date and scan_date and row_date!=scan_date:
            supplied={}
        aux=finance_points(q,growth_basis(q),asof=asof,verified_inputs=supplied)
        current=with_finance(prior,aux)
        old=native[code].get('score')
        if not finite(old):
            old=native[code].get('opportunity_score')
        if finite(old):
            grouped[(current['evidence'],current['finance']['evidence'],prior['evidence'])].append((code,old,current,prior))
    output=[]
    for (evidence,finance_basis,prior_evidence), members in sorted(grouped.items()):
        if not evidence:
            continue
        old_order=sorted(members,key=lambda x:(-x[1],x[0]))
        new_order=sorted(members,key=lambda x:(-x[2]['observed_points'],x[0]))
        compared=len(members)>1
        prior_order=sorted(members,key=lambda x:(-x[3]['observed_points'],x[0]))
        no_finance_points={x[0]:round(sum(v for k,v in x[2]['components'].items()
                                          if k!='growth' and v is not None),3) for x in members}
        distinct_no_finance=sorted(set(no_finance_points.values()),reverse=True)
        no_finance_rank={v:1+sum(p>v for p in no_finance_points.values()) for v in distinct_no_finance}
        old_rank={}
        new_rank={}
        prior_rank={}
        for i,(_,points,_,_) in enumerate(old_order,1):
            old_rank.setdefault(points,i)
        for i,(_,_,sc,_) in enumerate(new_order,1):
            new_rank.setdefault(sc['observed_points'],i)
        for i,(_,_,_,prior) in enumerate(prior_order,1):
            prior_rank.setdefault(prior['observed_points'],i)
        output.append({'evidence':list(evidence),'growth_basis':members[0][2]['growth_basis'],'finance_basis':finance_basis,
                       'denominator':members[0][2]['observed_weight'],
                       'prior_denominator':members[0][3]['observed_weight'],
                       'members':len(members),'rows':[{
                           'code':code,'old_score':old,'old_rank_same_group':old_rank[old] if compared else None,
                           'prior_observed_points':prior['observed_points'],
                           'prior_observed_weight':prior['observed_weight'],
                           'prior_rank_same_group':prior_rank[prior['observed_points']] if compared else None,
                           'without_finance_points':no_finance_points[code],
                           'without_finance_rank_same_group':no_finance_rank[no_finance_points[code]] if compared else None,
                           'shadow_rank_same_group':new_rank[sc['observed_points']] if compared else None,**sc
                       } for code,old,sc,prior in new_order]})
    return {'schema':'ULTIMATE_SCORE_RUBRIC_SHADOW_V4','weights':PROPOSED_WEIGHTS,'prior_weights':WEIGHTS,'groups':output,
            'rank_is_within_same_evidence_only':True,
            'finance_rank_changes':sum(r['shadow_rank_same_group']!=r['without_finance_rank_same_group']
                for g in output for r in g['rows'] if r['shadow_rank_same_group'] is not None),'used_to_select_candidates':False,
            'trade_approved':False}
