"""Research-only compatibility bridge; preserve the pinned score scales."""
from math import isfinite
import re
WEIGHTS=dict(structure=35,growth=25,sector=20,turnover=15,relative_strength=5)
def with_finance(prior, auxiliary):
    c=dict(prior['components'])
    if set(c)!=set(WEIGHTS): raise ValueError('unexpected axes')
    w=auxiliary['weight']
    p=auxiliary.get('points')
    if w not in (0,25): raise ValueError('unapproved finance weights')
    if w==25:
        if type(p) not in (int,float) or not isfinite(p) or not 0<=p<=25: raise ValueError('invalid growth')
        if c['growth'] is None or abs(c['growth']-p)>0.001: raise ValueError('growth parity')
    c['growth']=p if w else None
    for k,v in c.items():
        if v is not None and (type(v) not in (int,float) or not isfinite(v) or not 0<=v<=WEIGHTS[k]): raise ValueError('axis bounds')
    axes=tuple(k for k in WEIGHTS if c[k] is not None)
    denominator=sum(WEIGHTS[k] for k in axes)
    points=round(sum(c[k] for k in axes),3)
    return dict(prior,components=c,evidence=axes,observed_weight=denominator,observed_points=points,full_score=points if denominator==100 else None,finance=dict(auxiliary,evidence=tuple(auxiliary.get('evidence',()))))
# Exact helper from DOTS 81d4e3c6; does not alter the pinned score function.
def growth_basis(q):
    """Scoring requires the verified standalone quarter; YTD summaries are descriptive."""
    year, period, division = (q.get(k) for k in ('fiscal_year','period','division'))
    if (q.get('basis') == 'VERIFIED_STANDALONE_QUARTER_YOY'
            and isinstance(year,str) and re.fullmatch(r'\d{4}',year)
            and period in ('11013','11012','11014') and division in ('CFS','OFS')):
        return (year,period,division)
    return None

def install():
    import ultimate_shadow_score as s
    if s.WEIGHTS!=WEIGHTS: raise ValueError('weight mismatch')
    if hasattr(s,'with_finance'): raise ValueError('unexpected native implementation')
    s.with_finance=with_finance
    if not hasattr(s,'growth_basis'): s.growth_basis=growth_basis
    import work_krx_classify
    return work_krx_classify.classify
if __name__=='__main__':
    classify=install()
    assert callable(classify)
    prior={'components':dict(structure=20,growth=15,sector=None,turnover=10,relative_strength=3)}
    a=with_finance(prior,dict(weight=25,points=15,evidence=()))
    assert a['observed_weight']==80 and a['observed_points']==48 and a['full_score'] is None
    b=with_finance(prior,dict(weight=0,points=None,evidence=()))
    assert b['observed_weight']==55 and b['observed_points']==33 and b['components']['growth'] is None
    print('IMPORT_AND_FIXED_WEIGHT_COMPATIBILITY_OK')
