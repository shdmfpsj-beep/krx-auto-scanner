import json,zipfile,hashlib
from pathlib import Path
from work_krx_classify import classify
DAY='20261215'
PIN='a7bff41a4a46b7c6bfdf4440881331fafa25e95362cb2d1d6ff8ce8a981ed9d7'
with open('run.zip','rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==PIN
with zipfile.ZipFile('run.zip') as z:
    read=lambda n:json.loads(z.read(n))
    pool=read('qualified_chart_pool.json')
    fin=read('financial_selection_research.json')
    blocked=set(read('duplicate_signal_audit.json')['blocked_codes'])
    scan={x['code']:x for x in map(json.loads,z.read('nextgen_full_market.jsonl').splitlines())}
g=json.loads(Path('dots_growth_overlay_20261215_v4.json').read_text())
assert pool['asof']==fin['asof']==g['asof']==DAY and g['source_sha256']==PIN
growth={x['code']:x for x in g['rows']}
native={x['code']:x for x in pool['candidates']}
assert len(native)==17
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
d=classify(rows,scan,raw,blocked,{}, {},proof,DAY,PIN,pool['entry_valid_until'],'2026-12-16T20:22:00+09:00')
assert d['decision']=='HOLD' and not d['top'] and not d['signal_active']
assert len(d['candidate_disposition'])==len(rows)
d.update(source_artifact=16946586066,source_shared_system_error=fin['shared_system_error'],source_issuer_error_codes=fin['issuer_error_codes'],trade_approved=False,delivery_authorized=False,known_duplicate_codes=sorted(blocked),risk_clearance_complete=False)
Path('actual_classification.json').write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False))
print(d['disposition_counts'])
