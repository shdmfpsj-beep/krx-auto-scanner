# C3 2026-12-15 incident: separate current and comparative note tables

- Production baseline (unchanged): `5d69f516268e688936fa7d085340782ab60d3067`.
- [Run 49681151131](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49681151131), [artifact 16946586066](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49681151131/artifacts/16946586066), ZIP SHA-256 `a7bff41a4a46b7c6bfdf4440881331fafa25e95362cb2d1d6ff8ce8a981ed9d7`.
- Reusable KRX API source: 120 responses across 60 sessions; row dates, counts and hashes matched 120 metadata records. December 15: 934 KOSPI + 1,837 KOSDAQ. Independent regular-session scope **not certified**.
- Failure chain: Katys (140430), annual OFS receipt 20260323000561, `financing_debt` misread table 209's explicit (전기) as current because broader heading also said 당기. Comparative KRW 13,338,600,000 failed current verified component floor KRW 16,363,200,000; table 207 (당기) reconciles to KRW 16,363,200,000. `NOTE_DEBT_BELOW_VERIFIED_COMPONENTS` → `NOTE_FINANCIAL_COMPONENT_MISMATCH` → `FINANCIAL_EVIDENCE_FAILED_ERROR`.
- The fix discards the explicitly comparative table for current metrics and preserves all validation gates. Offline original-archive replay: Katys ERROR → REVIEW_REQUIRED, not approved. Selector replay replaces only that issuer row, reuses the other 14 official-run classifications, uses actual NEXTGEN geometry/pool, and returns CASH_NO_ELIGIBLE (0 selected; 13 review; 2 financial exclusions; trade_approved false). This is a replay, not production authorization. No Telegram or ledger changes. The frozen session expires at 2026-12-16 15:30 KST and must not be replayed for live delivery.

## Patch for review against the baseline

```diff
--- a/scripts/c3_dart_normalization.py
+++ b/scripts/c3_dart_normalization.py
@@ -191,6 +191,10 @@
     if not header:return None
     col=next(i for i,c in enumerate(header) if re.search('기말|당기말',compact(c)))
     if '전기말' in compact(header[col]):return None
+    # A shared note heading may name both periods. Prefer the nearest
+    # explicit period marker in this table's local caption.
+    periods=re.findall(r'\((당기|당|전기|전)\)',compact(table['metadata']))
+    if periods and periods[-1] in ('전기','전'):return None
     if '당기말' not in compact(header[col]) and not re.search(r'\(당\)|당기',compact(table['metadata']+' '+table['context'])):return None
     entries=[];total=None
     for row in table['rows'][table['rows'].index(header)+1:]:
```

## Offline reproducer

Save original artifact as `run.zip` in the current directory and save below as `replay_issuer.py`. Run with `PYTHONPATH=/path/to/checked-out-repository/scripts python replay_issuer.py` before and after applying the patch. No remote data calls or delivery.

```python
import json, zipfile, tempfile, hashlib
from datetime import date
from pathlib import Path
from c3_balanced_financials import collect_balanced,digest
z=zipfile.ZipFile('run.zip')
lookup={}
for n in z.namelist():
 if not n.startswith('financial_cache/') or not n.endswith('.json') or '/documents/' in n:continue
 d=json.loads(z.read(n))
 if 'payload' in d and digest(d['payload'])==d['sha256']:
  i=d['identity'];lookup[(i['endpoint'],json.dumps(i['params'],sort_keys=True))]=d
docs={hashlib.sha256(z.read(n)).hexdigest():z.read(n) for n in z.namelist() if n.startswith('financial_cache/documents/') and n.endswith('.zip')}
def doc(endpoint,*args,**kwargs):
 return docs[{'document.xml':'8c4073708c6ae8ced7c51353d8be7e712f1ee956759395861466d1f03213c22c','fnlttXbrl.xml':'4fb28a08a27d27922204c7d4f1dc6707a06eb5638aa2533b669285fc8fc55a24'}[endpoint]]
class Cache:
 events=[]
 root=Path(tempfile.mkdtemp())
 def listed_corps(self,*a):return {'140430':'01116265'}
 def request(self,endpoint,params,key,request,receipt=None):
  d=lookup[(endpoint,json.dumps(params,sort_keys=True))]; assert not receipt or receipt==d['identity']['receipt']
  return d['payload']
 def __getattr__(self,key):
  if key=='request_at_or_before':return self.request
  raise AttributeError(key)
def no_network(*a,**k):raise AssertionError("network forbidden")
r=collect_balanced(date(2026,12,15),[dict(ticker='140430',name='카티스')],'X'*40,date(2026,12,16),Cache(),request=no_network,document_fetch=doc)
for x in r['researched']+r['excluded']:
 print({k:x.get(k) for k in ('ticker','financial_verdict','error','risk_assessment')})
from c3_top5_financial_selection import select,attach_support_evidence
g=attach_support_evidence(json.loads(z.read('entry_geometry_audit.json')),json.loads(z.read('qualified_chart_pool.json')))
f=json.loads(z.read('financial_pool_gate.json'))
def view(x):
 return {k:x.get(k) for k in ('operational_status','issuer_error_codes','financial_verdicts','approval_required_codes','selected_count','selection_approval_complete','trade_approved')}
print('BEFORE',view(select(g,f)))
sample=r['excluded'][0]
assert sample['ticker']=='140430'
old=next(x for x in f['excluded'] if x['ticker']=='140430')
f['excluded']=[{**sample,'source_observations':old['source_observations']} if x['ticker']=='140430' else x for x in f['excluded']]
from collections import Counter
f['decision_counts']=dict(Counter(x['financial_verdict'] for x in f['researched']+f['excluded']))
f['decision_counts'].setdefault('ERROR',0)
if not f['decision_counts']['ERROR']:f['status']='REVIEW_REQUIRED'
print('AFTER',view(select(g,f)))

```
