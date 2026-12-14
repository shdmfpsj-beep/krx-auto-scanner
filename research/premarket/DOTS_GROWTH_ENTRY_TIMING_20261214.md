# Earlier-entry diagnostic for outside-pool growth leads | 2026-12-14

12/11 snapshot's 47 outside leads minus 4 pharmaceutical names plus independently documented Shinsegae I&C gives a 44-name frozen retrospective research group. Use unchanged NEXTGEN technical entry logic over Nov 27 to Dec 10. For each session, require receipt/reported availability strictly earlier than session and a dated sector identity (not a sector-leading requirement). Reuse official archives and native settings; no score/threshold edits. Existing loader inputs: WORK 16614986547 and earlier archived overlapping panel pinned in pullback-1725/audit.py. Dated industry via multiday-1659/compare.py. Finance provisional list from DOTS 3e6bb49 and source a199decb…; earlier receipt does not prove the snapshot numbers were recoverable at the time. Survivorship-conditioned late universe; therefore no prospective efficacy, 20-day repeat eligibility, live approval, or investable return claims. Shinsegae I&C and Satrec primary report references documented at 79038ee and cd077373. No DART/KRX requests in this diagnostic; existing source failures not repeated.

440 candidate-days, 190 assessable and zero earlier NEXTGEN-qualified price plans, 250 unassessable (225 rolling window missing bars, 25 share/reference inconsistency). Satrec 5 assessable with no valid entry, 5 unknown. Shinsegae I&C 10 unassessable. Do not turn unknown into PASS or a missed signal. Finance coverage unchanged 110 provisional / 2770 (48 retrieval leads). No new growth or investable outcome verified. Next acceptance: Dec 15 08:00 KST or later only on approved Dec 14 WORK originals, frozen four plans plus Hyundai Glovis reference, separate daily bounds from actual fills. Main, Work and chat branches unchanged.

## Local diagnostic output and reproducer

```text
4bb55e52cc2c566d1dd870a9634f1b68590b0a529ef9ada2c42b02b45daa6020  result.json
{
  "scope": "RETROSPECTIVE_SCREEN_NOT_PIT_OR_APPROVAL",
  "universe_selection": "12/11 surviving retrospective leads, no universe-wide efficacy inference",
  "dates": [
    "20261127",
    "20261130",
    "20261201",
    "20261202",
    "20261203",
    "20261204",
    "20261207",
    "20261208",
    "20261209",
    "20261210"
  ],
  "tickers": 44,
  "distribution": {
    "PANEL_UNVERIFIED": 250,
    "NO_NATIVE_PRICE_ENTRY": 190
  },
  "unverified_first_reason": {
    "MISSING_BAR": 225,
    "SHARES_OR_REFERENCE_CHANGE": 25
  },
  "hits": [],
  "fixed_cases": {
    "035510": {
      "PANEL_UNVERIFIED": 10
    },
    "099320": {
      "PANEL_UNVERIFIED": 5,
      "NO_NATIVE_PRICE_ENTRY": 5
    }
  }
}

--- REPRODUCER ---
import collections,contextlib,csv,hashlib,importlib.util,io,json,sys,zipfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('inputs','../pullback-1725/audit.py')
N=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(N)
sys.path.insert(0,'../multiday-1659')
with contextlib.redirect_stdout(io.StringIO()): import compare as S
from c3_nextgen_engine import analyze_symbol
old=json.loads(Path('../growth-1851/screen48.json').read_text())
leads={r['code']:r for r in old['rows'] if not r.get('existing') and not r['disposition'].startswith('EXCLUDED')}
leads['035510']=dict(code='035510',name='신세계I&C',market='KOSPI',receipt='20261116001919',official_body=True)
p=Path('../incident-1210/evidence-1155/opendart-v92.zip')
assert hashlib.sha256(p.read_bytes()).hexdigest()=='a199decb8e80cd578e8a68c899901e01f18a6cdc98491f37079ffddc664cc852'
with zipfile.ZipFile(p) as z:
 f={r['ticker']:r for r in csv.DictReader(z.read('v91_financial_pit_provisional.csv').decode('utf-8-sig').splitlines()) if r['report_year']=='2026' and r['report_code']=='11014' and r['available_date']<='2026-12-11'}
res=[]
for d in (d for d in N.days if '20261127'<=d<'20261211'):
 i=N.days.index(d)
 for c,k in leads.items():
  if c=='035510': stamp='20261116'
  else:
   assert f[c]['receipt_no']==k['receipt']
   stamp=max(k['receipt'][:8], f[c]['available_date'].replace('-',''))
  if stamp>=d:continue
  m='stk' if k['market']=='KOSPI' else 'ksq'
  label=S.archive[d,k['market']][0].get(c)
  if label is None or '제약' in label or '바이오' in label:continue
  row=dict(date=d,code=c,name=k['name'],receipt=k['receipt'])
  s=N.series(i,m,c)
  if not s or min(x['volume'] for x in s)<=0:
   ds=N.days[i-59:i+1]
   reason=('MISSING_BAR' if len(ds)!=60 or any((day,c) not in N.bars or c not in N.data.get((day,m),{}) for day in ds)
           else 'OVERLAP_ARCHIVE_DIFFERENCE' if any(N.b0[day,c]!=N.b1[day,c] for day in ds if (day,c) in N.b0 and (day,c) in N.b1)
           else 'SHARES_OR_REFERENCE_CHANGE' if any(not N.comparable(N.bars[prev,c],N.bars[cur,c]) for prev,cur in zip(ds,ds[1:]))
           else 'ZERO_VOLUME')
   res.append(dict(row,state='PANEL_UNVERIFIED',reason=reason));continue
  x=analyze_symbol(s,k['market'],c,k['name'],N.bench(i,m),N.sha)
  plan=x['representative_plan'] or {}; state=plan.get('state')
  ready=x['formal_scope_candidate'] and state in ('ENTRY_READY','NEAR_ENTRY')
  res.append(dict(row,state='NATIVE_PRICE_CANDIDATE' if ready else 'NO_NATIVE_PRICE_ENTRY',geometry=plan.get('geometry') if ready else None,kind=state,heat=x['overheated'],sector_lead=S.sector(d,k['market'],c) if ready else None))
hits=[r for r in res if r['state']=='NATIVE_PRICE_CANDIDATE']
out=dict(scope='RETROSPECTIVE_SCREEN_NOT_PIT_OR_APPROVAL', universe_selection='12/11 surviving retrospective leads, no universe-wide efficacy inference',dates=sorted({r['date'] for r in res}),tickers=len({r['code'] for r in res}),distribution=dict(collections.Counter(r['state'] for r in res)),unverified_first_reason=dict(collections.Counter(r['reason'] for r in res if r['state']=='PANEL_UNVERIFIED')),hits=hits,fixed_cases={c:dict(collections.Counter(r['state'] for r in res if r['code']==c)) for c in ('035510','099320')})
Path('result.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(out,ensure_ascii=False,indent=2))
```
