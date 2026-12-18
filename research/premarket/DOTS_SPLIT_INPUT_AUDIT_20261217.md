# 2026-12-17 split-input research validation

Verified on 2026-12-18 (KST). Reviewed Chat commit 5518e72436623011846487793715513bf66d2e6a; no protected branch changes.

## Actual local execution
Reused source ZIP: Actions 50237214168 / Artifact 17200497416 / SHA-256 cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68.
Technical ZIP: Actions 50251026997 / Artifact 17206736553 / SHA-256 74e5b760517d91ef526684adb7d72c279f974808d00bbc1aa235f4012f1099d3.
Other inputs sourced unchanged from the reviewed commit:
- Growth blob 7c0e398ea2ea17abaaed8cf484a6758ef8df68c3 (SHA-256 7108758bb9fd2ca26599d490c12126d38631195b9fa1f11f2004ce426041aa8d).
- Join blob dc1c0108a2432e1926b324152a9d9a8921674828 (SHA-256 f286923e1b8a64e07b4809942d6b6e9a5dec27453895b5172dab6f51e58d3cfc).
- Adapter blob d2e72200ba642785e604754db96863508e55bc32.

31 rows passed source-close checks, comprising 12 technical and 28 growth rows with 9 overlapping. Two local executions produced identical output SHA-256 915108e117885bcc5c12fe380f8b1dc23390e0b5af699873b29cab49e3aec930. Official sector non-null 0; approvals 0, HOLD; classification was not executed. This is not a new GitHub Actions run or a regular-session/official-sector certification. No dated KRX 12025 source was located; do not reuse an older date. Expired bands remain historical only.

## Three defensive input checks
- Wrong top-level date: rejected.
- Synthetic modified nested sector field: accepted and copied into output row while top-level decision remains HOLD.
- Synthetic modified nested entry/approval fields: accepted and copied while top-level trade/delivery remain false.
No such modified values were present in the genuine inputs; no downstream consumer or actual authorization bypass was observed. The ZIPs are hash-pinned, but JSON inputs are not; top-level flags do not sanitize pass-through rows. Before classification, verify exact JSON hashes (or equivalent signed provenance), consume only normalized fields, preserve research/HOLD, and refuse nested approvals or actionable entries. Retain historical references separately and keep official sector null when exact-date source proof is missing.

## Reproduction (read-only, offline)
Save the pinned commit's adapter and the two input JSON files as chat_split_input.py, growth.json and join.json. Name the verified ZIPs raw.zip and technical.zip. Run this script in an empty local directory with Python 3.12+; synthetic variants remain local and are never integration inputs.

```python
import hashlib,json,subprocess,sys,zipfile
from pathlib import Path
here=Path(__file__).resolve().parent
adapter, raw, technical, growth, join=map(Path,sys.argv[1:])
def run(label,g=growth,j=join):
    out=here/(label+'.json')
    p=subprocess.run([sys.executable,str(adapter),str(raw),str(technical),str(g),str(j),str(out)],capture_output=True,text=True)
    return (p.returncode,json.loads(out.read_text()) if p.returncode==0 else p.stderr.strip().splitlines()[-1],hashlib.sha256(out.read_bytes()).hexdigest() if p.returncode==0 else None)
def mutation(file,label,change):
    data=json.loads(file.read_text());change(data)
    out=here/(label+'.input.json');out.write_text(json.dumps(data));return out
code,a,digest=run('actual')
assert code==0,(code,a)
assert len(a['rows'])==31 and a['decision']=='HOLD' and a['classification_executed'] is a['trade_approved'] is a['delivery_authorized'] is False
assert digest==run('actual_again')[2]
assert all(r['join']['sector_score'] is None and r['join']['entry'] is None for r in a['rows'])
raw_names=[]
with zipfile.ZipFile(raw) as z:
    for n in z.namelist():
        if n.startswith('krx_live_attempt/') and '20261217' in n:raw_names.append(n)
checks={}
j=mutation(join,'wrong_day',lambda x:x.update(asof='20261216'))
c,msg,_=run('wrong_day_result',j=j); assert c and 'source scope' in msg;checks['wrong_day']='REJECTED'
j=mutation(join,'changed_score',lambda x:x['rows'][0].update(sector_score=20))
c,b,_=run('changed_score_result',j=j);assert c==0 and b['rows'][0]['join']['sector_score']==20 and b['decision']=='HOLD';checks['modified_sector_score_in_nested_join']='ACCEPTED_WITH_TOP_LEVEL_HOLD'
j=mutation(join,'changed_entry',lambda x:x['rows'][0].update(entry={'low':28050,'high':28550},trade_approved=True,delivery_authorized=True))
c,b,_=run('changed_entry_result',j=j);assert c==0 and b['rows'][0]['join']['trade_approved'] is True and b['trade_approved'] is False;checks['modified_entry_and_approval_in_nested_join']='ACCEPTED_WITH_TOP_LEVEL_HOLD'
print(json.dumps({'rows':len(a['rows']),'native':sum(r['technical'] is not None for r in a['rows']),'growth':sum(r['growth'] is not None for r in a['rows']),'sector':sum(r['join']['sector_score'] is not None for r in a['rows']),'approved':sum(r['join']['trade_approved'] is True for r in a['rows']),'decision':a['decision'],'sha256':digest,'same_second_run':True,'raw_date_members':raw_names,'checks':checks},ensure_ascii=False))
```

Invoke with `python audit.py chat_split_input.py raw.zip technical.zip growth.json join.json`.
