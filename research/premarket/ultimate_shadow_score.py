"""Non-operative research rubric: score verified observations, not missing data."""
from collections import defaultdict
from math import isfinite

WEIGHTS={'structure':35,'growth':25,'sector':20,'turnover':15,'relative_strength':5}

def finite(x):
    return type(x) in (int,float) and isfinite(x)

def positive_fraction(value, target):
    return max(0,min(1,value/target))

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
    if all(map(finite,(sales,op,margin,improvement))):
        op_signal=(8 if q.get('state')=='TURNAROUND_REPORTED' and op>0 else
                   8*positive_fraction(op_pct,30) if op>0 and finite(op_pct) else 0)
        pts['growth']=(8*positive_fraction(sales,20) + op_signal
                       +5*positive_fraction(margin,15)+4*positive_fraction(improvement,4))
    if sector is not None:
        # No points for an unavailable or theme-only business linkage.
        if sector:
            pts['sector']=20
    value, rvol, rs=(metrics.get(k) for k in ('value20','rvol','rs'))
    if finite(value) and value>=0 and finite(rvol) and rvol>=0:
        # These are traded-value/participation proxies, not investor net flows.
        pts['turnover']=8*positive_fraction(value,2_000_000_000)+7*positive_fraction(rvol-1,.5)
    if finite(rs):
        pts['relative_strength']=5*positive_fraction(rs,.10)
    observed=tuple(k for k in WEIGHTS if pts[k] is not None)
    return {'components':{k:round(v,3) if v is not None else None for k,v in pts.items()},
            'evidence':observed,'observed_weight':sum(WEIGHTS[k] for k in observed),
            'observed_points':round(sum(v for v in pts.values() if v is not None),3)}

def compare(rows, native, scan, sector_links):
    grouped=defaultdict(list)
    for row in rows:
        code=row['code']
        current=score(row,scan[code].get('metrics') or {},sector_links.get(code))
        old=native[code].get('score')
        if not finite(old):
            old=native[code].get('opportunity_score')
        if finite(old):
            grouped[current['evidence']].append((code,old,current))
    output=[]
    for evidence, members in sorted(grouped.items()):
        if not evidence:
            continue
        old_order=sorted(members,key=lambda x:(-x[1],x[0]))
        new_order=sorted(members,key=lambda x:(-x[2]['observed_points'],x[0]))
        rank={t[0]:i for i,t in enumerate(old_order,1)}
        output.append({'evidence':list(evidence),'denominator':sum(WEIGHTS[k] for k in evidence),
                       'members':len(members),'rows':[{
                           'code':code,'old_score':old,'old_rank_same_group':rank[code],
                           'shadow_rank_same_group':i,**sc
                       } for i,(code,old,sc) in enumerate(new_order,1)]})
    return {'schema':'ULTIMATE_SCORE_RUBRIC_SHADOW_V1','weights':WEIGHTS,'groups':output,
            'rank_is_within_same_evidence_only':True,'used_to_select_candidates':False,
            'trade_approved':False}
