"""Research-only diagnostics. Requires raw.zip, tech.zip, class351.zip, q560.zip
and the existing pinned NEXTGEN modules and normalizer. Does not classify or score."""
import json, hashlib
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
from statistics import mean, median
from normalizer import normalize_payloads, ENDPOINTS
from c3_nextgen_engine import analyze_symbol

PINS={
 'raw':(17293847010,'deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'),
 'tech':(17293647445,'5fec3e8a22d5f2188759a415388c0d0844fa7191cd7ee31a8947b3732008031c'),
 'class351':(17316486604,'25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4'),
 'q560':(17316735542,'c33ebe47e22f95c2582dd8f186f3317262bb08ebc4c25de38a318bbaaa7453cc')}
DAY='20261218'
CASES={'002840','001340','092300'}
def sha(b):return hashlib.sha256(b).hexdigest()
def pct(a,b):return round(100*(a/b-1),4)
def change(bs,k):return pct(sum(b[k] for b in bs[-5:]),sum(b[k] for b in bs[-10:-5]))
def range_pct(bs):return 100*(max(b['high'] for b in bs)/min(b['low'] for b in bs)-1)
def read(z,k):return json.loads(z.read(k))
def run():
 for n,(_,p) in PINS.items():
  assert sha(Path(n+'.zip').read_bytes())==p
 with ZipFile('q560.zip') as z:
  q=read(z,'quarter.json'); assert len(q)==560 and z.testzip() is None
 with ZipFile('class351.zip') as z:
  a=read(z,'actual_classification.json'); f=read(z,'audit560.json'); assert z.testzip() is None
 assert a['quarter_sha256']==PINS['q560'][1] and a['source_sha256']==PINS['raw'][1] and a['asof']==DAY
 assert a['decision']=='HOLD' and not a['top'] and not a['trade_approved'] and not a['delivery_authorized']
 inc={x['code']:x for x in f['rows'] if x['include']}
 assert len(inc)==323 and all(q[c]['receipt']==r['financial']['receipt'] for c,r in inc.items())
 with ZipFile('tech.zip') as z:
  t=read(z,'qualified_chart_pool.json')
 assert t['asof']==DAY and t['source_id']==PINS['raw'][1]
 native={x['code']:x for x in t['candidates']}; assert len(native)==11
 p={}
 with ZipFile('raw.zip') as z:
  ds=read(z,'krx_source_manifest.json')['session_dates']; assert len(ds)==60 and ds[-1]==DAY
  for m,e in ENDPOINTS.items():
   for d in ds:
    path=f'krx_live_attempt/{e}_{d}'; b=z.read(path+'.json'); assert sha(b)==read(z,path+'.meta.json')['sha256']
    p[d,e]=json.loads(b)['OutBlock_1']
 s,_,latest,_=normalize_payloads(p,ds); live={(m,c) for m,c,_ in latest}
 s={x['code']:x for x in s if (x['market'],x['code']) in live}; assert len(s)==2530
 bm={m:median(x['bars'][-1]['close']/x['bars'][-21]['close']-1 for x in s.values() if x['market']==m) for m in ENDPOINTS}
 rows=[]; detail={}
 for r in sorted(a['candidate_disposition'],key=lambda r:r['code']):
  c=r['code']; x=s[c]; bs=x['bars']; v=r['source_growth']; ref=v.get('reference_geometry')
  bar=bs[-1]; last=bar['close']; assert last==r['close'] and not r['trade_approved']
  score=r['score_input']['structure']['research']; assert (score is not None)==bool(native.get(c,{}).get('geometry_validated'))
  state='OFFICIAL_PIPELINE_STRUCTURE_INPUT' if score is not None else 'NATIVE_NO_VALIDATED_GEOMETRY' if c in native else 'OUTSIDE_NATIVE_WITH_REFERENCE' if ref else 'OUTSIDE_NATIVE_NO_REFERENCE'
  row=dict(code=c,state=state,bucket=r['bucket'],new_growth=c in inc,close=last,reference=None,
     ma20_5session_change=pct(mean(z['close'] for z in bs[-20:]),mean(z['close'] for z in bs[-25:-5])),
     range5_pct=round(range_pct(bs[-5:]),4),prior_range5_pct=round(range_pct(bs[-10:-5]),4),
     volume5_change_pct=change(bs,'volume'),turnover5_change_pct=change(bs,'value'))
  if ref:
   lo,hi,stop,r1,r2=(ref[k] for k in ('low','high','stop','r1','r2')); assert 0<stop<lo<=hi<r1 and (hi-stop)/hi<=.05
   row['reference']=dict(lo=lo,hi=hi,stop=stop,r1=r1,r2=r2,expiry=ref.get('expiry'),
      latest_low_below_reference_stop=bar['low']<stop,
      latest_close_below_reference_stop=last<stop,location='ABOVE' if last>hi else 'BELOW' if last<lo else 'INSIDE',
      upper_to_r1_pct=pct(r1,hi),upper_stop_risk_pct=round(100*(hi-stop)/hi,4),
      latest_test_recovery=bar['low']<=hi and bar['high']>=lo and last>=lo and last>bs[-2]['close'] and last*2>=bar['high']+bar['low'])
  if c in CASES:
   eng=analyze_symbol(bs,x['market'],c,x['name'],bm[x['market']],PINS['raw'][1]); plan=eng['representative_plan'] or {}
   detail[c]=dict(name=x['name'],bar=bar,prev=bs[-2],median_relative_strength_pp=round(100*eng['metrics']['rs'],4),
     value20_krw=round(eng['metrics']['value20']),direction=eng['structure']['latest']['direction'],
     protected_low_active=eng['structure']['latest']['protected_low_active'],
     pattern=plan.get('pattern'),native_state=plan.get('state'),reasons=eng['reasons'])
  rows.append(row)
 counts=Counter(x['state'] for x in rows)
 assert len(rows)==len({x['code'] for x in rows})==351
 assert sum(x['new_growth'] for x in rows)==323
 assert sum(x['new_growth'] and x['reference'] is not None for x in rows)==7
 output=dict(schema='DOTS_STRUCTURE_DIAGNOSTICS_V1',asof=DAY,inputs=PINS,counts=counts,dispositions=a['disposition_counts'],
    observation_only=True,trade_approved=False,delivery_authorized=False,decision='HOLD',official_sector_state='DATA_PENDING',
    notes=['Native pipeline chart input is not a regular session certificate','Five-day range is a compression proxy, not VCP confirmation','Turnover change does not establish advance demand','No new score or operational entry supplied'],case_details=detail,rows=rows)
 Path('dots_structure_diagnostics_20261218.json').write_text(json.dumps(output,ensure_ascii=False,separators=(',',':'))+'\n')
 print(dict(counts)); print('references',Counter(r['reference']['location'] for r in rows if r['reference']))
 for r in rows:
  if r['code'] in CASES: print(r,detail[r['code']])
if __name__=='__main__':run()
