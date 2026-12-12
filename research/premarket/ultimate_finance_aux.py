"""Auxiliary research finance scoring: observations only, never a filter or retry."""
from hashlib import sha256
from math import isfinite
import re

SHA=re.compile(r'[a-f0-9]{64}\Z')
COMMON_PEER_BASIS='POINT_IN_TIME_SECTOR_TRAILING_4Q_COMMON_V2'
CODE=re.compile(r'[0-9A-Z]{6}\Z')
AXES={'growth':3.0,'roe':0.5,'roic':0.5,'per':0.5,'pbr':0.5}

def real(v):
    return type(v) in (int,float) and isfinite(v)

def fraction(v,cap):
    return min(1,max(0,v/cap))

def origin(r,asof):
    return (isinstance(asof,str) and re.fullmatch(r'\d{8}',asof) is not None
            and r.get('verified') is True and r.get('asof')==asof
            and SHA.fullmatch(str(r.get('source_sha256',''))) is not None)

def finance_points(quarter, quarter_basis, *, asof=None, verified_inputs=None):
    """Additional inputs are upstream-authenticated evidence, not loose vendor ratios.

    capital takes dated, source-bound accounting numerators and average denominators;
    valuation takes dated, same-sector positive EPS/equity/multiple peer observations.
    No caller supplies these until the underlying statement snapshot and roster match.
    """
    q=quarter or {}
    e=verified_inputs or {}
    points={}
    states={k:'UNVERIFIED' for k in AXES}
    keys=('sales_yoy_pct','operating_profit_krw','margin_yoy_pp')
    sales,op,improvement=(q.get(k) for k in keys)
    op_pct=q.get('op_yoy_pct')
    turn=q.get('state')=='TURNAROUND_REPORTED' and real(op) and op>0
    basis=[]
    if (quarter_basis and all(real(x) for x in (sales,op,improvement))
            and (op<=0 or turn or real(op_pct))):
        profit=1 if turn else fraction(op_pct,30) if op>0 else 0
        points['growth']=(fraction(sales,20)+profit+fraction(improvement,4)) if op>0 else 0
        basis.append(('growth',*quarter_basis))
    x=e.get('capital') or {}
    capital_basis=x.get('accounting_basis')
    capital_values={}
    if origin(x,asof):
        y=x.get('fiscal_year')
        rows=()
        vintage=None
        if capital_basis in ('TRAILING_4Q_CFS','TRAILING_4Q_OFS'):
            rows=(('roe','net_income_owner','average_equity_owner'),('roic','nopat','average_invested_capital'))
            vintage=asof
        elif isinstance(y,str) and re.fullmatch(r'\d{4}',y):
            if capital_basis in ('ANNUAL_AVG_EQUITY_CFS','ANNUAL_AVG_EQUITY_OFS'):
                rows=(('roe','net_income_owner','average_equity_owner'),)
            elif capital_basis in ('ANNUAL_AVG_TOTAL_EQUITY_CFS','ANNUAL_AVG_TOTAL_EQUITY_OFS'):
                rows=(('roe','net_income_total','average_equity_total'),)
            vintage=y
        for label,num,den in rows:
            a,b=x.get(num),x.get(den)
            if real(b) and b<=0:
                states[label]='N/A'
            if real(a) and real(b) and b>0 and real(100*(a/b)):
                capital_values[label]=round(100*(a/b),4)
                if x.get('pit_verified') is True:
                    points[label]=AXES[label]*fraction(capital_values[label],15)
                    basis.append((label,capital_basis,vintage))
                else:
                    states[label]='RETROSPECTIVE_ONLY'
    v=e.get('valuation') or {}
    sector, basis_id, division = (v.get(k) for k in ('sector', 'peer_basis', 'division'))
    universe_sha=v.get('universe_sha256')
    benchmarks={}
    if (origin(v,asof) and v.get('pit_verified') is True and isinstance(sector,str) and sector
            and basis_id==COMMON_PEER_BASIS and division in ('CFS','OFS')
            and SHA.fullmatch(str(universe_sha)) is not None):
        code,price,peers=v.get('code'),v.get('price'),v.get('peers')
        if isinstance(code,str) and CODE.fullmatch(code) and real(price) and price>0 and isinstance(peers,list):
            for label,den in (('per','positive_ttm_eps'),('pbr','positive_book_per_share')):
                equity,denom=v.get('equity'),v.get(den)
                if (real(denom) and denom<=0) or (real(equity) and equity<=0):
                    states[label]='N/A'
                if not all(real(a) and a>0 for a in (denom,equity)):
                    continue
                eligible={}
                ambiguous=False
                for peer in peers:
                    if not isinstance(peer,dict):
                        continue
                    key=peer.get('code')
                    if (not origin(peer,asof) or peer.get('pit_verified') is not True or peer.get('sector')!=sector
                        or peer.get('division')!=division or peer.get('universe_sha256')!=universe_sha
                        or not isinstance(key,str) or not CODE.fullmatch(key)):
                        continue
                    p,base,eq=(peer.get(k) for k in ('price',den,'equity'))
                    values=(p,base,eq,peer['source_sha256'])
                    if not all(real(a) and a>0 for a in (p,base,eq)) or not real(p/base):
                        # A conflicting duplicate is ambiguous even if only one row is usable.
                        values=None
                    if key in eligible and eligible[key]!=values:
                        ambiguous=True
                    eligible[key]=values
                valid={k:t for k,t in eligible.items() if t is not None}
                if ambiguous or len(valid)<6 or valid.get(code)!=(price,denom,equity,v['source_sha256']):
                    continue
                target=price/denom
                others=[p/base for k,(p,base,_,__) in valid.items() if k!=code]
                wins=sum(p>target for p in others)
                ties=sum(p==target for p in others)
                points[label]=AXES[label]*(wins+0.5*ties)/len(others)
                # Keep the subject in the fingerprint: all candidates with identical
                # observations share one benchmark, regardless of which is scored.
                group=sha256(repr(sorted((k,float(p).hex(),float(base).hex(),
                                         float(eq).hex(),sha)
                                        for k,(p,base,eq,sha) in valid.items())).encode()).hexdigest()
                basis.append((label,sector,basis_id,division,asof,universe_sha,group))
                benchmarks[label]={'sector':sector,'asof':asof,'division':division,
                                   'common_constituents':len(valid),'other_peers':len(others),
                                   'fingerprint':group}
    states.update((k,'OBSERVED') for k in points)
    return {'points':round(sum(points.values()),3),'weight':sum(AXES[k] for k in points),
            'components':{k:round(points[k],3) if k in points else None for k in AXES},
            'evidence':tuple(basis),'states':states,'capital_values_pct':capital_values,'benchmarks':benchmarks,'used_as_filter':False,'trade_approved':False}
