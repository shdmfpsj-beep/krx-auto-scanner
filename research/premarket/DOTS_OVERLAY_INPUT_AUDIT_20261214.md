# DOTS independent overlay audit | 2026-12-14

- Reviewed immutable chat commit f7e9e08a76b3538316d30f5724579bd07b52da39. GitHub Actions 49252004694 completed successfully; Artifact 16734695432, SHA-256 b4b6e5c10605f24ff9281f80c5104ef21db1e91a70607ae9a5c1463a73da072b. Workflow intentionally uses a synthetic one-row WATCH fixture. It is not a same-market replay, a candidate search or historical performance proof.
- Reused the actual overlay source from that commit unchanged for synthetic independent checks. Approval and delivery remained off; no production code or workflow change.
- Reproduced: an independently sourced ticker not in the baseline rows disappears from the output (expected for current score overlay, but not a discovery engine). The current interface does not check the pool's date, nor the full bar order/date range; a future-dated pool with 19 future bars followed by the requested as-of bar contributed 7 turnover points. A stale last bar blocked turnover and RS but contributed 21 structure points. Duplicate growth rows silently supersede earlier rows. Old and new ranks in a new-evidence group can still refer to different old-evidence scopes. These are controlled synthetic observations, not proof that live or archival input actually contained future data.
- Recommended minimum before performance replay: bind price evidence to hashed market/date manifests and identity, require ordered unique sessions at or before cutoff, validate same-date geometry and its lineage or leave unscored, reject duplicate source rows, compare on common evidence, and report independently discovered records in a separate WATCH/validation cohort before ranking. Keep existing 5%-stop, no-chase, no-split, duplicate/PASS and approval rules.
- Official finance coverage did not advance in this round: 110/2,770 provisional matches, 48 initial candidates for source lookups, four additional verified originals from the prior 79038ee pass (different coverage buckets, not additive proof of eligibility). Four new source leads (019540/20261116000832, 286940/20261113001595, 123410/20261113001076, 192080/20261116001237) returned upstream timeout without original financial statements. No numbers imputed, no new candidate or trade eligibility established, and no measured performance gain.
- Next check: reuse WORK's Dec 14 market originals after Dec 15 08:00 KST, freeze four existing plans plus Hyundai Glovis research reference. Separate daily price reach, modeled opportunity and confirmed fill. No early performance or 5/10/20-session claim.

## Local synthetic output followed by reproduction code
Save pinned chat_integrated_overlay.py as overlay.py alongside the reproduction code and run python probe.py. The first section below records the resulting JSON. Assertions describe observed behavior of the current source, not desired acceptance behavior.

```text
{
  "scope": "SYNTHETIC_ONLY",
  "outside_overlay_universe": "000003 silently absent",
  "future_bar_scores": {
    "structure": 21.0,
    "growth": 10,
    "sector": null,
    "turnover": 7.0,
    "relative_strength": 3.5000000000000004
  },
  "stale_structure": 21.0,
  "duplicate_row_score": 24,
  "different_old_evidence_rank": [
    1,
    2
  ],
  "live_approval": false
}
from overlay import score
import copy,json
d='20261211'
def row(c,components,points):
 return {'code':c,'name':c,'after':'WATCH','price_state':'NEAR_ENTRY','components':components,'points':points,'sector':{'business_basis':None,'peer_only':{}}}
old={'contract':{'asof':d,'trade_approved':False,'delivery_authorized':False},'rows':[row('000001',{'structure':12,'turnover':25},37),row('000002',{'structure':25},25)]}
def g(c,s):return {'code':c,'score':s,'research_only':True}
growth={'asof':d,'rows':[g('000001',10),g('000002',20),g('000003',25)]}
a=score(old,{'asof':d,'candidates':[{'code':'000003'}]},growth,d)
assert [r['code'] for r in a['rows']]==['000001','000002']
assert [r['decision'] for r in a['rows']]==['WATCH','WATCH']
assert [r['old_rank'] for r in a['rows']]==[1,2] and [r['new_rank'] for r in a['rows']]==[2,1]
q={'code':'000001','geometry_validated':True,'entry_low':99,'entry_high':100,'stop_ref':95,'r1_ref':105,
'bars':[{'date':'2026-12-31','value':1e9} for _ in range(19)]+[{'date':'2026-12-11','value':2e9}], 'rs20pp':7}
b=score(old,{'asof':'20261231','candidates':[q]},growth,d)
assert all(b['rows'][0]['new_components'][k]>0 for k in ('structure','relative_strength','turnover'))
dup=copy.deepcopy(growth);dup['rows'].append(g('000001',24))
c=score(old,{'candidates':[]},dup,d)
assert c['rows'][0]['new_components']['growth']==24
past=dict(q,bars=[{'date':'2026-12-10','value':2e9}]*20)
e=score(old,{'candidates':[past]},growth,d)['rows'][0]['new_components']
assert e['structure']>0 and e['turnover'] is None and e['relative_strength'] is None
assert all(x['trade_approved'] is False for x in (a,b,c))
print(json.dumps({'scope':'SYNTHETIC_ONLY','outside_overlay_universe':'000003 silently absent','future_bar_scores':b['rows'][0]['new_components'],'stale_structure':e['structure'],'duplicate_row_score':c['rows'][0]['new_components']['growth'],'different_old_evidence_rank':[a['rows'][0]['old_rank'],a['rows'][0]['new_rank']],'live_approval':False},indent=2))
```
