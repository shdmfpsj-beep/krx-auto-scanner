import json, re, hashlib
from pathlib import Path
from zipfile import ZipFile
from statistics import median
from collections import Counter
from normalizer import normalize_payloads, ENDPOINTS
from c3_nextgen_engine import analyze_symbol
sha=lambda b: hashlib.sha256(b).hexdigest()
day='20261218'
pin='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
pins={'raw':pin,'prior':'cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68','tech':'5fec3e8a22d5f2188759a415388c0d0844fa7191cd7ee31a8947b3732008031c','daily':'2a11f8bf83dac46536bf3c2ae25473f8d16b3c4db9cb6f3f3b9efd60cbbd9336'}
for k,v in pins.items(): assert sha(Path(k+'.zip').read_bytes())==v
load=lambda z,n:json.loads(z.read(n))
with ZipFile('raw.zip') as z,ZipFile('prior.zip') as old:
 assert z.testzip() is None and old.testzip() is None
 receipt=load(z,'receipt.json')
 assert receipt['asof']==day and receipt['status']=='COMPLETE'
 assert all(receipt[k] is False for k in ('delivery_authorized','trade_approved','regular_session_certified','corporate_actions_certified'))
 pat=r'krx_live_attempt/(stk|ksq)_bydd_trd_(\d{8})\.json'
 names=[x for x in z.namelist() if re.fullmatch(pat,x)]
 assert len(names)==len(set(names))==120
 days=sorted({x[-13:-5] for x in names})
 assert len(days)==60 and days[-1]==day
 P={}; oldn=set(old.namelist()); same=0
 for m,e in ENDPOINTS.items():
  for d in days:
   n=f'krx_live_attempt/{e}_{d}.json'; b=z.read(n)
   meta=load(z,n[:-5]+'.meta.json')
   assert meta['asof']==d and meta['sha256']==sha(b)
   if n in oldn:
    assert b==old.read(n);same+=1
   items=json.loads(b)['OutBlock_1']
   assert all(x['BAS_DD']==d and x['MKT_NM']==m for x in items)
   P[d,e]=items
 assert same==118
with ZipFile('tech.zip') as z:
 t=load(z,'qualified_chart_pool.json'); summary=load(z,'summary.json')
with ZipFile('daily.zip') as z:
 d=load(z,'actual_classification.json'); scope=load(z,'scope.json')
assert t['asof']==summary['asof']==d['asof']==scope['asof']==day
assert summary['source_sha256']==d['source_sha256']==pin and d['decision']=='HOLD' and not d['top']
native={x['code']:x for x in t['candidates']}; cds={x['code']:x for x in d['candidate_disposition']}
assert len(native)==len(cds)==11 and native.keys()==cds.keys()
series,_,latest,_=normalize_payloads(P,days)
sites={(m,c) for m,c,_ in latest}; series=[x for x in series if (x['market'],x['code']) in sites]
assert len(series)==2530 and len(latest)==2772
lookup={x['code']:x for x in series}
med={m:median(x['bars'][-1]['close']/x['bars'][-21]['close']-1 for x in series if x['market']==m) for m in ENDPOINTS}
for c in native:
 assert lookup[c]['bars'][-1]['close']==native[c]['close']==cds[c]['close'] and cds[c]['bucket']=='WATCH'
 assert cds[c]['trade_approved'] is False
 assert native[c]['entry_status']=='WATCH'
cache={}
for fname in ('g15.json','g16.json','g17.json'):
 data=json.loads(Path(fname).read_bytes())
 for row in data['rows']:
  f=row.get('official_statement_rows') or {}
  receipt_id=row.get('receipt') or ''
  c=row['code']
  if (not re.fullmatch(r'\d{14}',receipt_id) or receipt_id[:8]>=day or
      row.get('score_period')!='NINE_MONTH_CUMULATIVE' or f.get('scope')!='CFS' or
      f.get('period_order')!=['q3_current','q3_prior','ytd_current','ytd_prior'] or
      not re.fullmatch(r'[a-f0-9]{64}',f.get('payload_sha256','')) or
      not all(len(f.get(k,[]))==4 and all(type(v) in (float,int) for v in f[k]) for k in ('sales_krw','operating_profit_krw'))): continue
  if c not in cache or receipt_id >= cache[c]['receipt']:cache[c]=row
rows=[];diag=[]
for c in sorted(native.keys()|cache.keys()):
 if c not in lookup:continue
 s=lookup[c]; x=analyze_symbol(s['bars'],s['market'],c,s['name'],med[s['market']],pin)
 p=x.get('representative_plan') or {}; q=cache.get(c,{})
 f=q.get('official_statement_rows') or {}
 sales=f.get('sales_krw',[]); op=f.get('operating_profit_krw',[])
 both=bool(sales and op and min(sales+op)>0 and all(v[0]>v[1] and v[2]>v[3] for v in (sales,op)))
 use=c in native or (both and not x['pharmaceutical_biotech_excluded'] and c not in {'003090','122900','145720'} and q.get('score') is not None)
 if not use:continue
 m=x['metrics']; close=m['close']; bs=s['bars']
 ref=None
 nt=native.get(c)
 if nt and nt['geometry_validated']:
  lo,hi,stop,r1,r2=[nt[k] for k in ('entry_low','entry_high','stop_ref','r1_ref','r2_ref')]
 elif p.get('valid'):
  eg=p['geometry']; lo,hi,stop=[eg[k] for k in ('entry_low','entry_high','stop')]
  r1,r2=p['targets'].get('r1'),p['targets'].get('r2')
 else:hi=None
 if hi and 0<stop<lo<=hi and 0<100*(hi-stop)/hi<=5 and r1 and r1>hi:
  ref=dict(low=lo,high=hi,stop=stop,r1=r1,r2=r2,risk_pct=100*(hi-stop)/hi,r1_headroom_pct=100*(r1/hi-1),
     above_band=close>hi,within_band=lo<=close<=hi,status='REFERENCE_ONLY_SOURCE_NOT_REGULAR_CERTIFIED',expiry=scope['expiry'])
 row={k:q.get(k) for k in ('score','score_period','score_basis','receipt','source_url','official_statement_rows','quarterly','business')}
 row.update(code=c,name=s['name'],market=s['market'],close=close,technical_scope='NATIVE_POOL' if c in native else 'OUTSIDE_TECHNICAL_RESEARCH_WATCH',
  growth_basis_state='REUSED_DATED_FILING_NOT_RECALCULATED' if q.get('score') is not None else 'DATA_PENDING',
  both_periods_growing=both,reference_geometry=ref,entry=None,stop=None,r1=None,r2=None,entry_valid_until=None,sector_score=None,
  nextgen_reasons=x['reasons'],overheated=x['overheated'],rs20_pp=100*m['rs'],native_state=(nt or {}).get('entry_status') or p.get('state'),
  last5_turnover_vs_prior5_pct=100*(sum(y['value'] for y in bs[-5:])/sum(y['value'] for y in bs[-10:-5])-1),
  turnover_lead_verified=False,research_only=True,approved=False,trade_approved=False)
 if q.get('score') is not None: assert 0<=q['score']<=25
 rows.append(row)
counts=dict(native=11,native_price_structure=sum(x['geometry_validated'] for x in native.values()),
 cache_filing_codes=len(cache),cache_matches_valid_market=len(cache.keys()&lookup.keys()),
 outside_growth=sum(x['code'] not in native for x in rows),scores_available=sum(x['score'] is not None for x in rows),
 technical_scores_available=sum(x['score'] is not None and x['code'] in native for x in rows),
 unscored=sum(x['score'] is None for x in rows),active_approved_entries=0)
out=dict(schema='DOTS_DAILY_GROWTH_RESEARCH_OVERLAY_V1',asof=day,source_artifact=17293847010,source_sha256=pin,
 technical_artifact=17293647445,source_run=50448511906,weights=dict(structure=35,growth=25,sector=20,turnover=15,relative_strength=5),
 coverage=counts,selection_scope='CACHED_OFFICIAL_FINANCIAL_COVERAGE_NOT_FULL_MARKET',financial_input_pins={n:sha(Path(n+'.json').read_bytes()) for n in ('g15','g16','g17')},
 source_verification=dict(raw_hashes_matched=120,overlap_files_byte_identical=same,market_counts=dict(Counter(m for m,c,_ in latest))),
 prior_scores_reused_not_recomputed=True,regular_session_certified=False,corporate_actions_certified=False,
 research_only=True,decision='HOLD',trade_approved=False,delivery_authorized=False,rows=rows)
Path('dots_growth_overlay_20261218.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(counts)
print('native chart gaps',Counter(r for x in native.values() if not x['geometry_validated'] for r in x['diagnostic_reasons']))
print([(x['name'],x['close'],x['reference_geometry']) for x in rows if x['reference_geometry'] and x['reference_geometry']['within_band']])
