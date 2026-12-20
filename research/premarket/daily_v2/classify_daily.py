"""Offline research classification of the verified split intake."""
import hashlib,json,zipfile
from pathlib import Path
from datetime import datetime,timezone
from statistics import median
from chat_finance_compat import install
from c3_source_archive import ENDPOINTS,expected_sessions,validate_payloads
from c3_nextgen_shadow import normalize_payloads
from c3_nextgen_engine import analyze_symbol
def run(d):
    DAY,PIN,EXPIRY=d['asof'],d['source_sha256'],d['expiry']
    classify=install()
    hist=d['history']
    verified=hist.get('verified') is True
    blocked=set(hist['blocked']) if verified else set()
    sectors=d['sectors']
    assert hashlib.sha256(Path('raw.zip').read_bytes()).hexdigest()==PIN
    days=expected_sessions(DAY); payloads={}
    with zipfile.ZipFile('raw.zip') as z:
        for day in days:
            for ep in ENDPOINTS.values():
                payloads[day,ep]=json.loads(z.read('krx_live_attempt/'+ep+'_'+day+'.json'))['OutBlock_1']
    validate_payloads(payloads,days)
    series,invalid,latest,excluded=normalize_payloads(payloads,days)
    med={m:median(s['bars'][-1]['close']/s['bars'][-21]['close']-1 for s in series if s['market']==m) for m in ('KOSPI','KOSDAQ')}
    index={s['code']:s for s in series}
    rows=[]; scan={}; raw={}
    for x in d['rows']:
        c=x['code']; s=index[c]; p=x.get('technical') or {}; q=x.get('growth') or {}
        t=analyze_symbol(s['bars'],s['market'],c,s['name'],med[s['market']],PIN)
        if q.get('finance_artifact'):
            from technical560 import inspect
            current=inspect(s,t,EXPIRY,DAY)
            q=dict(q,nextgen_reasons=t['reasons'],reference_geometry=current['reference_geometry'])
        scan[c]=t; close=int(s['bars'][-1]['close']); assert close==x['close']
        raw[c]=(s['market'],close)
        basis=q.get('score_basis') or {}; stmt=q.get('official_statement_rows') or {}; gr={}
        if q.get('score') is not None and basis and len(stmt.get('operating_profit_krw',[]))==4:
            gr=dict(sales_yoy_pct=basis['sales_yoy'],op_yoy_pct=basis['op_yoy'],margin_pct=basis['margin'],margin_yoy_pp=basis['margin_change'],operating_profit_krw=stmt['operating_profit_krw'][2],state='TURNAROUND_REPORTED' if stmt['operating_profit_krw'][2]>0>=stmt['operating_profit_krw'][3] else None)
        valid=bool(p.get('geometry_validated'))
        rows.append(dict(code=c,name=s['name'],close=close,band=[p['entry_low'],p['entry_high']] if valid else None,stop=p.get('stop_ref') if valid else None,r1=p.get('r1_ref') if valid else None,r2=p.get('r2_ref') if valid else None,route=p.get('pattern'),signal_date=DAY,native_reasons=p.get('rejection_reasons',q.get('nextgen_reasons',[])),reasons=[],growth=gr,sector_evidence=sectors.get(c,{}).get('sector_evidence'),core_state='UNKNOWN',issuer_findings={},work_finance=dict(local_flags=[],finance=dict(weight=25 if gr else 0,points=q.get('score') if gr else None,evidence=()),statement=None),source_growth=q,legacy_observation_only=not valid))
    assert len(rows)==len(raw)==len(d['rows'])
    from work_krx_dated import reviewed
    now=datetime.now(timezone.utc)
    evidence,_=reviewed(DAY,PIN,days,min(now,datetime.fromisoformat(EXPIRY)))
    prices=evidence.get('price_scope') or {}
    certified=(prices.get('asof')==DAY and prices.get('asof_ohlc') is True
               and evidence.get('price_set')==PIN)
    proof=dict(regular_session_certified=certified,duplicate_scope_verified=verified)
    result=classify(rows,scan,raw,blocked,{}, {},proof,DAY,PIN,EXPIRY,datetime.now(timezone.utc).isoformat())
    validate_decision(result, proof, len(d['rows']))
    meta=d.get('expanded',{})
    checks=meta.get('prior_support',{})
    if isinstance(checks,dict):
        for row in result['candidate_disposition']:
            row['prior_support_observation']=checks.get(row['code'])
    result['finance_seed']={k:v for k,v in meta.items() if k!='prior_support'}
    result.update(asof=DAY,source_artifact=d['source_artifact'],source_sha256=PIN,intake_sha256=hashlib.sha256(Path('intake.json').read_bytes()).hexdigest(),expiry=EXPIRY,history=hist,growth_status=d['growth_status'],trade_approved=False,delivery_authorized=False,duplicate_scope_verified=verified,official_sector_certified=bool(rows) and all(r["code"] in sectors and sectors[r["code"]].get("official") is True and type(sectors[r["code"]].get("sector_evidence")) is bool and sectors[r["code"]].get("source_url") and sectors[r["code"]].get("basis") for r in rows))
    Path('actual_classification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    print(result['disposition_counts'])


def validate_decision(result, proof, count):
    rows=result['candidate_disposition']
    top=[r['code'] for r in result['top']]
    selected=[r['code'] for r in rows if r['bucket'] in ('TOP A','TOP B')]
    if len(rows)!=count or len(top)>5 or len(set(top))!=len(top) or sorted(top)!=sorted(selected):
        raise ValueError('unexpected WORK selection')
    state=result['decision']
    if state not in ('HOLD','CASH','RESEARCH_TOP') or bool(top)!=(state=='RESEARCH_TOP'):
        raise ValueError('inconsistent WORK decision')
    if state!='HOLD' and not (proof['regular_session_certified'] and proof['duplicate_scope_verified']):
        raise ValueError('missing market evidence')
