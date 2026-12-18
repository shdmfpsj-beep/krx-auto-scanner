"""Merge pinned Dec17 research reports. No network, scoring changes or trade output."""
import hashlib,json,re,sys
from collections import Counter
from pathlib import Path

PIN={
 'join':('356da5a66382aef47c68030f9409bd97fdabd984','dots_technical_growth_join_20261217.json','f286923e1b8a64e07b4809942d6b6e9a5dec27453895b5172dab6f51e58d3cfc'),
 'timing':('68bf87afd49dd5ff9e58aa82b30c318b3c83e6d1','dots_sector_timing_sidecar_20261217.json','c8116e30527e053c67c60f64deaf6c04f21527f13ad0b990d610ffecd5da088e'),
 'gaps':('99fa3b7448a16943d6f460555a500a364f730890','dots_growth_gaps_20261217.json','d5669660dc80ec78243a72bfaf5bb44512c0e71164c74bc5de7189f0cb6e0783')}
ASOF='20261217'
RAW='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
def check(ok,msg):
 if not ok: raise ValueError(msg)
def index(rows):
 out={}
 for x in rows:
  code=x['code'];check(re.fullmatch('[0-9]{6}',code) and code not in out,'INVALID_OR_DUPLICATE_CODE')
  out[code]=x
 return out
def read(kind,p):
 b=p.read_bytes()
 check(hashlib.sha256(b).hexdigest()==PIN[kind][2],f'{kind.upper()}_HASH_MISMATCH')
 return json.loads(b)
def build(join,timing,gaps):
 for d in (join,timing,gaps):
  check(d['asof']==ASOF and d['source_artifact']==17200497416 and d['source_sha256']==RAW,'SOURCE_MISMATCH')
  check(d['decision']=='HOLD' and d['research_only'] is True and d['trade_approved'] is False
    and d.get('delivery_authorized',False) is False,'NOT_RESEARCH_ONLY')
 check(join['weights']==timing['weights']==dict(chart=35,growth=25,sector=20,turnover=15,relative_strength=5),'WEIGHT_MISMATCH')
 a,b,c=(index(d['rows']) for d in (join,timing,gaps))
 check(a.keys()==b.keys() and len(a)==31,'ROW_MISMATCH')
 check(c.keys()=={k for k,r in a.items() if r['growth_score'] is None},'FINANCIAL_GAP_MISMATCH')
 rows=[]
 for k,x in sorted(a.items()):
  y=b[k]; z=c.get(k)
  check(all(x[f]==y[f] for f in ('growth_score','name','market','scope')),'JOIN_FIELD_CONFLICT')
  if z: check(z['name']==x['name'] and z['growth_score'] is None,'GAP_SCORE_OR_ISSUER_CONFLICT')
  for r in [x,y]+([z] if z else []):
   check(r['trade_approved'] is False and all(r[f] is None for f in ('entry','stop','r1','r2','sector_score')),'STALE_OR_APPROVED_INPUT')
  old=y['historical_reference']
  ref_state=('ASOF_CLOSE_INSIDE_EXPIRED_REFERENCE' if old['within_band'] else
             'ASOF_CLOSE_ABOVE_EXPIRED_REFERENCE' if old['above_band'] else
             'ASOF_CLOSE_BELOW_EXPIRED_REFERENCE') if old else 'NO_REFERENCE_IN_RESEARCH_DATA'
  references={f:old.get(f) for f in ('low','high','stop','r1','r2','expiry','verified_risk_pct','verified_r1_headroom_pct')} if old else None
  finance=dict(score=x['growth_score'],status=(z['score_state'] if z else 'REPRODUCED_RESEARCH_SCORE'),
     receipt=y['financial_receipt'],quarter=y['quarter'],ytd=y['comparative_ytd'],
     followup_metrics=z['metrics'] if z else None,followup_sources=[v['source_url'] for v in z['source']] if z else None)
  rows.append(dict(code=k,name=x['name'],market=x['market'],scope=x['scope'],
      technical_state=x['technical_state'],finance=finance,business_evidence=y['business_evidence'],
      business_note_from_missing_score_review=z['business_note'] if z else None,official_sector='DATA_PENDING',sector_score=None,
      historical_reference_state=ref_state,historical_reference_only=references,
      weekly_context=y['completed_week'],vcp=y['vcp'],turnover_lead_verified=y['turnover_lead_verified'],
      relative_strength_20_pp=y['rs20_pp'],technical_diagnostics=y['technical_diagnostics'],
      observed_next_session_fill=None,entry=None,stop=None,r1=None,r2=None,trade_approved=False))
 by_state=Counter(x['historical_reference_state'] for x in rows)
 high=[x for x in rows if (x['finance']['score'] or 0)>=20]
 return dict(schema='DOTS_DEC17_INTEGRATED_RESEARCH_V1',asof=ASOF,source_artifact=17200497416,source_sha256=RAW,
   inputs={k:dict(commit=v[0],file=v[1],sha256=v[2]) for k,v in PIN.items()},
   weights=join['weights'],sector_score_state='DATA_PENDING',regular_session_certified=False,decision='HOLD',
   research_only=True,trade_approved=False,delivery_authorized=False,all_reference_bands_expired=True,
   independent_same_session_return_5_10_20='UNMEASURED',
   counts=dict(total=len(rows),growth_score_available=len(a)-len(c),financial_evidence_reviewed_but_unscored=len(c),
     point_in_time_business_segment_evidence=sum(r['business_evidence'] is not None for r in rows),
     exact_date_sector_score_available=0,historical_reference_states=dict(by_state),actionable=0),
   high_growth_diagnostic_NOT_SELECTION=dict(reference_score_gte_20=len(high),
     status_counts=dict(Counter(r['historical_reference_state'] for r in high))),
   rows=rows)
if __name__=='__main__':
 j,t,g,o=map(Path,sys.argv[1:])
 result=build(*(read(k,p) for k,p in zip(('join','timing','gaps'),(j,t,g))))
 o.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:result[k] for k in ('counts','high_growth_diagnostic_NOT_SELECTION')}))
