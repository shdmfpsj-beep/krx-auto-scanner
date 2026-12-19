"""Dec18 research only. Never count reference-only bands as executable TOP."""
from entry_outcomes import collect,observation
from compare_frozen import load,DAY
import json,sys,zipfile,hashlib
from pathlib import Path
from collections import Counter

def compare(original,expanded,prices,pin):
    prior=load(original,'313437768d5ddfceb244c9e7fb7e86a0964d60ff87f6cf3d791dd3f74e6fa1e0')
    updated=load(expanded,pin)
    assert set(prior)<set(updated) and all(updated[k]==v for k,v in prior.items())
    plans={c for c,r in updated.items() if r['bucket'] in ('TOP A','TOP B')}
    price_data=collect(prices,DAY,plans) if plans else {}
    out={}
    for name,group in [('base',prior),('expanded',updated)]:
        trials={c:observation(group[c],price_data[c]) for c in plans.intersection(group)}
        out[name]=dict(size=len(group),buckets=Counter(x['bucket'] for x in group.values()),top_count=len(trials),scenarios=trials,
                       observed_growth=sum(x['research_score']['components']['growth'] is not None for x in group.values()),
                       observed_chart=sum(x['research_score']['components']['structure'] is not None for x in group.values()),
                       performance_status='NO_TOP' if not trials else 'OBSERVATION_ONLY')
    return out
if __name__=='__main__':print(json.dumps(compare(*sys.argv[1:]),indent=2))
