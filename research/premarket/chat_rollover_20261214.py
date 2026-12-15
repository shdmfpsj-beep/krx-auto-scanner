import csv,io,json,zipfile,re,hashlib,collections,statistics,math
from pathlib import Path
from c3_nextgen_engine import analyze_symbol
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest('old.zip')=='4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7'
assert digest('new.zip')=='e75139b8b24325893aa5eebcce6ab2a10ceabc39ce6d5b7fb78113b986238a4a'
hist=collections.defaultdict(dict); days=set(); files=[]
def bar(d,vals):return dict(zip(('date','open','high','low','close','volume','value'),[d]+[float(str(v).replace(',','')) for v in vals]))
with zipfile.ZipFile('old.zip') as z:
 for n in z.namelist():
  m=re.search(r'bydd_trd_(\d{8})\.json$',n)
  if not m:continue
  d=m[1];days.add(d);files.append((d,n))
 assert len(days)==60 and len(files)==120
 keep=sorted(days)[1:]
 for d,n in files:
  if d not in keep:continue
  for x in json.loads(z.read(n))['OutBlock_1']:
   try:
    assert x['BAS_DD']==d
    k=(x['MKT_NM'],x['ISU_CD']);assert d not in hist[k]
    hist[k][d]=bar(d,[x[t] for t in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')])
   except (ValueError,TypeError):continue
day='20261214';series=[];skips=collections.Counter();universe=set()
with zipfile.ZipFile('new.zip') as z:
 for market in ('KOSPI','KOSDAQ'):
  for x in csv.DictReader(io.StringIO(z.read('2026-12-14/'+market+'_official.csv').decode('utf-8-sig'))):
   assert x['asof']=='2026-12-14' and x['market']==market
   k=(market,x['ticker']);assert k not in universe;universe.add(k)
   if x['valid_daily_bar']!='True' or set(hist[k])!=set(keep):skips['missing_or_invalid']=skips['missing_or_invalid']+1;continue
   try:
    bars=[hist[k][d] for d in keep]+[bar(day,[x[t] for t in ('open','high','low','close','volume','turnover_krw')])]
    if not all(all(math.isfinite(v) and v>0 for t,v in q.items() if t!='date') and q['low']<=min(q['open'],q['close'])<=max(q['open'],q['close'])<=q['high'] for q in bars):raise ValueError()
    series.append((k,x['name'],bars))
   except (ValueError,TypeError):skips['invalid_bar']+=1
assert len(universe)==2771
bench={m:statistics.median(b[-1]['close']/b[-21]['close']-1 for k,n,b in series if k[0]==m) for m in ('KOSPI','KOSDAQ')}
rows=[];errors=[]
for k,n,b in series:
 try:
  a=analyze_symbol(b,k[0],k[1],n,bench[k[0]],'MIXED_OFFICIAL_EOD_UNCERTIFIED_20261214')
  if a['formal_scope_candidate'] or a['structure_watch_candidate'] or a['legacy_policy_candidate']:
   rows.append(dict(code=k[1],name=n,market=k[0],metrics=a['metrics'],bars=b,plan=a['representative_plan'],reasons=a['reasons'],formal=a['formal_scope_candidate'],watch=a['structure_watch_candidate'],legacy=a['legacy_policy_candidate'],overheated=a['overheated'],decision='RESEARCH_WATCH_UNVERIFIED',approved=False))
 except Exception as e:errors.append(dict(code=k[1],error=type(e).__name__,message=str(e)[:200]))
out=dict(asof=day,source_scope='MIXED_OFFICIAL_EOD_SESSION_UNCERTIFIED',trade_approved=False,universe=len(universe),reused_files=118,new_files=2,series=len(series),skips=dict(skips),errors=errors,rows=rows)
Path('rollover.json').write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))
print('ROLLOVER',len(universe),len(series),len(rows),len(errors),dict(skips))
