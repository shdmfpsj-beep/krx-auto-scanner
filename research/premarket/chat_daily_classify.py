import json,zipfile,hashlib
from pathlib import Path
from work_krx_classify import classify
import argparse
from datetime import datetime, timezone, timedelta
parser=argparse.ArgumentParser()
parser.add_argument('--day',required=True)
parser.add_argument('--sha256',required=True)
parser.add_argument('--artifact',required=True,type=int)
parser.add_argument('--growth',required=True)
a=parser.parse_args()
DAY=a.day; PIN=a.sha256
assert datetime.strptime(DAY,'%Y%m%d').strftime('%Y%m%d')==DAY
now=datetime.now(timezone(timedelta(hours=9)))
assert now >= datetime.strptime(DAY,'%Y%m%d').replace(tzinfo=now.tzinfo)+timedelta(days=1,hours=8)
with open('run.zip','rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==PIN
with zipfile.ZipFile('run.zip') as z:
    read=lambda n:json.loads(z.read(n))
    pool=read('qualified_chart_pool.json')
    fin=read('financial_selection_research.json')
    blocked=set(read('duplicate_signal_audit.json')['blocked_codes'])
    scan={x['code']:x for x in map(json.loads,z.read('nextgen_full_market.jsonl').splitlines())}
g=json.loads(Path(a.growth).read_text())
assert pool['asof']==fin['asof']==g['asof']==DAY and g['source_sha256']==PIN
growth={x['code']:x for x in g['rows']}
native={x['code']:x for x in pool['candidates']}
assert len(native)==len(pool['candidates'])
assert len(growth)==len(g['rows']) and g['source_artifact']==a.artifact
rows=[];raw={}
for c in sorted(set(native)|set(growth)):
    p=native.get(c); t=scan[c]; m=t['metrics']; q=growth.get(c,{})
    close=int(m['close'])
    assert close==m['close'] and (not p or p['close']==close) and (not q or q['close']==close)
    raw[c]=(t['market'],close)
    verdict=fin['financial_verdicts'].get(c)
    basis=q.get('score_basis') or {}; stmt=q.get('official_statement_rows') or {}
    gr={}
    if basis and len(stmt.get('operating_profit_krw',[]))==4:
        gr=dict(sales_yoy_pct=basis.get('sales_yoy'),op_yoy_pct=basis.get('op_yoy'),margin_pct=basis.get('margin'),margin_yoy_pp=basis.get('margin_change'),operating_profit_krw=stmt['operating_profit_krw'][2])
    valid=bool(p and p.get('geometry_validated'))
    rows.append(dict(code=c,name=t['name'],close=close,band=[p['entry_low'],p['entry_high']] if valid else None,stop=p.get('stop_ref') if valid else None,r1=p.get('r1_ref') if valid else None,r2=p.get('r2_ref') if valid else None,route=p.get('pattern') if p else None,signal_date=DAY,reasons=[],growth=gr,sector_evidence=None,core_state='FAIL' if verdict=='REJECTED_FINANCIAL_RISK' else 'UNKNOWN',issuer_findings={'packet_error':True} if verdict=='ERROR' else {},work_finance=dict(local_flags=[],finance=dict(weight=25 if gr else 0),statement=None),source_financial_verdict=verdict,source_growth=q,legacy_observation_only=not valid))
proof=dict(regular_session_certified=False,duplicate_scope_verified=False)
d=classify(rows,scan,raw,blocked,{}, {},proof,DAY,PIN,pool['entry_valid_until'],now.isoformat())
assert d['decision']=='HOLD' and not d['top'] 
assert len(d['candidate_disposition'])==len(rows)
d.update(source_artifact=a.artifact,source_shared_system_error=fin['shared_system_error'],source_issuer_error_codes=fin['issuer_error_codes'],trade_approved=False,delivery_authorized=False,known_duplicate_codes=sorted(blocked),risk_clearance_complete=False)
Path('actual_classification.json').write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False))
print(d['disposition_counts'])
