"""Compare the exact closed WORK proof against the opt-in research finance policy."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from swing_core_finance import cash_risk, research_minimal_risk, RESEARCH_LEASE_AND_INTEREST_FLAGS
ASOF='20261210'
RAW='af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50'
PROOF='26ad93271b8ebd961a27f29b979ee31b86eee079ff46e178aa186ec21ee8b90d'
p=Path(sys.argv[1]); scan=json.loads(Path(sys.argv[2]).read_bytes()); out=Path(sys.argv[3])
assert hashlib.sha256(p.read_bytes()).hexdigest()==PROOF
assert (scan['asof'],scan['raw_sha256'],scan['proof_sha256'],scan['market_symbols'],scan['payloads'])==(ASOF,RAW,PROOF,2770,120)
assert (scan['telegram_sends'],scan['new_dart_requests'],scan['new_krx_requests'])==(0,0,0) and scan['trade_approved'] is False
with ZipFile(p) as z:
    def load(s): return json.loads(z.read('analysis/'+s+'.json'))
    original=load('candidate_decisions')
    issuer=load('issuer')
    proof=load('proof')
    geom=load('geometry')
    pool=load('pool')
assert all(x['asof']==ASOF for x in (original,issuer,proof,geom,pool))
assert all(x.get('trade_approved') is False for x in (original,issuer,proof)) and proof['telegram_sends']==0 and proof['orders_enabled'] is False
stock={x['code']:x for x in pool['candidates']}
native={x['code']:x for x in original['candidates']}
geo={x['code']:x for x in geom['candidates']}
person={x['ticker']:x for x in issuer['researched']+issuer['excluded']}
assert len(stock)==19 and len(native)==17 and native.keys()==person.keys()==geo.keys()
doubles=set(stock)-set(native)
assert doubles=={'002790','090430'}
exact=set(r['code'] for r in scan['rows'])
assert exact==set(stock)
results=[]; card=[]
for c,n in native.items():
    f=person[c]
    assert n['financial_verdict']==f['financial_verdict']
    g=geo[c]
    risk=f.get('risk_assessment') or {}
    before=cash_risk(f,(None,None),None)  # This proof does not contain raw issued-capital or dated KRX restriction attestations.
    after=research_minimal_risk(before,(f.get('decision_basis') or {}).get('source_validated'),n['financial_verdict'],
                    archived_hard_failures=risk.get('hard_failures'))
    assert not RESEARCH_LEASE_AND_INTEREST_FLAGS.intersection(after['pending']+after['blocked']+after['optional_missing'])
    post=after['status']
    tags=sorted(RESEARCH_LEASE_AND_INTEREST_FLAGS.intersection(n['reasons']))
    asserts_common={'ANNUAL_CAPITAL_EVIDENCE_MISSING','RECENT_CAPITAL_EVIDENCE_MISSING','KRX_RESTRICTION_STATUS_UNVERIFIED'}
    assert asserts_common.issubset(after['pending'])
    additional=set(after['pending'])-asserts_common
    if n['technical_status'] in ('NEAR_ENTRY','ENTRY_READY'):
        assert stock[c]['geometry_validated'] is True
        lo,hi,stop=(n[k] for k in ('entry_low','entry_high','stop_ref'))
        assert 0<stop<lo<=hi and (hi-stop)*100<=5*hi
        price=n['technical_status']
    else:
        price='WATCH'
    final='REJECTED' if post=='FAIL' else 'REVIEW_REQUIRED' if post!='CORE_PASS' else (
        'TOP_A_ELIGIBLE' if price=='ENTRY_READY' else 'TOP_B_ELIGIBLE' if price=='NEAR_ENTRY' else 'WATCH')
    assert final not in ('TOP_A_ELIGIBLE','TOP_B_ELIGIBLE') # This historical fixture has no official source sufficient to clear a name.
    results.append(dict(code=c,name=n['name'],old_finance=n['financial_verdict'],new_finance=post,
        retired_optional_flags=tags,remaining_core=after['pending'],hard_core=after['blocked'],
        additional_core=sorted(additional),price_state=price,new_final=final,
        close=stock[c]['close'],entry=[n.get('entry_low'),n.get('entry_high')],stop=n.get('stop_ref'),
        risk_pct=n.get('risk_pct'),r1=stock[c].get('r1_ref'),r2=stock[c].get('r2_ref'),
        old_decision_reasons=n['reasons']))
    if n['financial_verdict']!='REVIEW_REQUIRED': continue
    msg='자본금 · 거래 제한 공식 자료 미확인'
    if any('LIQUID' in f for f in additional): msg+=' · 유동성'
    elif any('SOLVENCY' in f or 'SECTOR_MODEL' in f for f in additional): msg+=' · 지급여력'
    if any('AUDIT' in f for f in additional): msg+=' · 감사'
    if any('AMENDMENT' in f for f in additional): msg+=' · 정정공시'
    card.append(dict(code=c,name=n['name'],transition='보류 → 보류',remaining=msg,
        removed=('리스 제외 차입금 · 세부 이자비용 삭제' if len(tags)==2 else '리스 제외 차입금 삭제' if tags else '삭제 대상 항목 없음')))
assert len(card)==16
out.write_text(json.dumps(dict(asof=ASOF,raw_sha256=RAW,proof_sha256=PROOF,market_symbols=scan['market_symbols'],
    full_history=scan['full_history'],raw_slots=scan['payloads'],technical_count=len(stock),
    dropped_duplicates=sorted(doubles),technical_route_funnel=scan['route_funnel'],
    native_finance_counts=dict(Counter(r['old_finance'] for r in results)),
    revised_counts=dict(Counter(r['new_finance'] for r in results)),top_a=0,top_b=0,
    financial_results=results,headline='기존 보류 16 → 보류 16 | 리스 차입금 14 · 이자비용 8건 삭제',
    rows=card,telegram_sends=0,new_krx_requests=0,new_dart_requests=0,trade_approved=False,
    production_applied=False,status='REVIEW_REQUIRED_NOT_CASH',
    price_scope='historical not current; no fill represented'),ensure_ascii=False,indent=2)+'\n')
