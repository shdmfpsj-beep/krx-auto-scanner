"""Preserve approved weights; do not promote unverified auxiliary finance."""
from ultimate_shadow_score import score, WEIGHTS
assert WEIGHTS == {'structure':35,'growth':25,'sector':20,'turnover':15,'relative_strength':5}

def with_finance(prior, auxiliary):
    c=dict(prior['components'])
    # Auxiliary legacy finance uses incompatible weights. Only existing verified growth
    # score is retained for research; ranking caller can suppress it.
    if not auxiliary.get('weight'):
        c['growth']=None
    axes=tuple(k for k,v in c.items() if v is not None)
    assert all(0<=c[k]<=WEIGHTS[k] for k in axes)
    weight=sum(WEIGHTS[k] for k in axes)
    points=round(sum(c[k] for k in axes),3)
    return dict(components=c,evidence=axes,observed_weight=weight,observed_points=points,
                full_score=points if weight==100 else None,
                finance={'evidence':(), 'weight':WEIGHTS['growth'] if c['growth'] is not None else 0,
                         'points':c['growth']})
