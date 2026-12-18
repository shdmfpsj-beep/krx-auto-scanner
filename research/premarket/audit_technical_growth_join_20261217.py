import hashlib,json,sys,zipfile
from collections import Counter
from pathlib import Path
def sha(b): return hashlib.sha256(b).hexdigest()
def require(p,msg):
    if not p: raise ValueError(msg)
zip_path,overlay_path,out=map(Path,sys.argv[1:])
growth_hash='7108758bb9fd2ca26599d490c12126d38631195b9fa1f11f2004ce426041aa8d'
zip_hash='74e5b760517d91ef526684adb7d72c279f974808d00bbc1aa235f4012f1099d3'
raw_hash='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
require(sha(zip_path.read_bytes())==zip_hash,'technical artifact hash')
gbytes=overlay_path.read_bytes()
require(sha(gbytes)==growth_hash,'growth overlay hash')
g=json.loads(gbytes)
with zipfile.ZipFile(zip_path) as z:
    pbytes=z.read('qualified_chart_pool.json')
    pool=json.loads(pbytes); summary=json.loads(z.read('summary.json'))
require(g['asof']==pool['asof']==summary['asof']=='20261217','date mismatch')
require(g['source_artifact']==17200497416 and g['source_sha256']==summary['source_sha256']==raw_hash,'source mismatch')
require(g['decision']==summary['decision']=='HOLD' and g['trade_approved'] is summary['trade_approved'] is False
        and g['delivery_authorized'] is summary['delivery_authorized'] is False,'approval mismatch')
def index(rows):
    d={}
    for r in rows:
        code=r['code']
        require(isinstance(code,str) and len(code)==6 and code.isascii() and code.isdigit(),'invalid code')
        require(code not in d,'duplicate code')
        d[code]=r
    return d
tech=index(pool['candidates']); growth=index(g['rows'])
require(Counter(v['entry_status'] for v in tech.values())==summary['states'],'status count mismatch')
overlap=sorted(tech.keys()&growth.keys())
tech_only=sorted(tech.keys()-growth.keys())
independent=sorted(growth.keys()-tech.keys())
require(all(growth[c]['technical_scope']=='NATIVE_POOL' and tech[c]['market']==growth[c]['market'] for c in overlap),'overlap scope or market mismatch')
require(all(growth[c]['technical_scope']=='OUTSIDE_TECHNICAL_RESEARCH_WATCH' and growth[c]['both_periods_growing'] is True for c in independent),'independent scope mismatch')
for c,r in growth.items():
    require(r['trade_approved'] is r['approved'] is False and r['research_only'] is True,'growth approval flags')
    require(all(r[k] is None for k in ['entry','stop','r1','r2','risk_pct','entry_valid_until']),'growth operating levels')
rows=[]
for code in sorted(tech.keys()|growth.keys()):
    t=tech.get(code); r=growth.get(code); ref=(r or {}).get('reference_geometry')
    scope='OVERLAP' if t and r else 'TECHNICAL_ONLY' if t else 'INDEPENDENT_GROWTH_WATCH'
    rows.append(dict(code=code,name=(t or r)['name'],market=(t or r)['market'],scope=scope,
                     technical_state=t['entry_status'] if t else None,growth_score=(r or {}).get('score'),
                     financial_receipt=(r or {}).get('receipt'),sector_score=None,next_session_fill=None,
                     reference_level_state='EXPIRED_RESEARCH_ONLY' if ref else None,
                     asof_close_location=('INSIDE_REFERENCE' if ref['within_band'] else 'ABOVE_REFERENCE' if ref['above_band'] else 'BELOW_REFERENCE') if ref else None,
                     operating_state='HOLD',research_only=True,trade_approved=False,delivery_authorized=False,
                     entry=None,stop=None,r1=None,r2=None))
groups=[dict(codes=['002790','090430'],status='DISTINCT_LISTED_SECURITIES_NOT_CODE_DUPLICATES',
             comparison_scope='RESEARCH_ONLY_SEPARATE_ISSUERS_NO_OPERATING_DUPLICATE_CLEARANCE')]
doc=dict(schema='DOTS_TECHNICAL_GROWTH_JOIN_AUDIT_V1',asof=g['asof'],source_artifact=g['source_artifact'],source_sha256=raw_hash,
         technical_run=50251026997,technical_artifact=17206736553,technical_artifact_sha256=zip_hash,technical_pool_sha256=sha(pbytes),
         growth_overlay_path='research/premarket/dots_growth_overlay_20261217.json',
         growth_overlay_commit='9b1ca5a89d17fab25debe39ed48ca0a25e0b75a4',growth_overlay_sha256=growth_hash,
         weights=g['weights'],counts=dict(technical=len(tech),growth_overlay=len(growth),overlap=len(overlap),technical_only=len(tech_only),
         independent_additions=len(independent),union=len(rows),matched_financial_scores=sum(x['growth_score'] is not None for x in rows),
         overlap_scores=sum(growth[c]['score'] is not None for c in overlap),
         independent_inside_reference=sum(x['scope']=='INDEPENDENT_GROWTH_WATCH' and x['asof_close_location']=='INSIDE_REFERENCE' for x in rows),
         independent_r1_headroom_gte_10=int(sum((growth[c].get('reference_geometry') or {}).get('r1_headroom_pct',0)>=10 for c in independent)),
         independent_r1_headroom_gte_10_and_inside_reference=int(sum((growth[c].get('reference_geometry') or {}).get('r1_headroom_pct',0)>=10 and (growth[c].get('reference_geometry') or {}).get('within_band',False) for c in independent)),
         actionable=0), decision='HOLD',research_only=True,trade_approved=False,delivery_authorized=False,official_sector_certified=False,
         duplicate_20d_operating_scope_verified=False,regular_session_certified=False,future_performance_5_10_20='NOT_MEASURED',
         same_group_disclosure=groups,rows=rows)
out.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(doc['counts'])); print('technical-only:',tech_only)
