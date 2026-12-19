"""Offline research classification of the verified split intake."""
import hashlib,json,zipfile
from pathlib import Path
from datetime import datetime,timezone
from statistics import median
from chat_finance_compat import install
from c3_source_archive import ENDPOINTS,expected_sessions,validate_payloads
from c3_nextgen_shadow import normalize_payloads
from c3_nextgen_engine import analyze_symbol
DAY='20261217'
PIN='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
INTAKE='17b3887603967ddd5b01d36bc4da99c41581bf737edd52f9a1d28d09462e6f8c'
EXPIRY='2026-12-18T15:30:00+09:00'
def checked(path,pin):
    with open(path,'rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=pin: raise ValueError('HASH')
    z=zipfile.ZipFile(path)
    if z.testzip() or len(z.namelist())!=len(set(z.namelist())): raise ValueError('ZIP')
    return z
def run():
    classify=install()
    with checked('intake.zip',INTAKE) as z: d=json.loads(z.read('intake.json'))
    assert d['asof']==DAY and d['source_sha256']==PIN and d['trade_approved'] is False and d['delivery_authorized'] is False
    days=expected_sessions(DAY); payloads={}
    with checked('raw.zip',PIN) as z:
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
        scan[c]=t; close=int(s['bars'][-1]['close']); assert close==x['close']
        raw[c]=(s['market'],close)
        basis=q.get('score_basis') or {}; stmt=q.get('official_statement_rows') or {}; gr={}
        if q.get('score') is not None and basis and len(stmt.get('operating_profit_krw',[]))==4:
            gr=dict(sales_yoy_pct=basis['sales_yoy'],op_yoy_pct=basis['op_yoy'],margin_pct=basis['margin'],margin_yoy_pp=basis['margin_change'],operating_profit_krw=stmt['operating_profit_krw'][2],state='TURNAROUND_REPORTED' if stmt['operating_profit_krw'][2]>0>=stmt['operating_profit_krw'][3] else None)
        valid=bool(p.get('geometry_validated'))
        rows.append(dict(code=c,name=s['name'],close=close,band=[p['entry_low'],p['entry_high']] if valid else None,stop=p.get('stop_ref') if valid else None,r1=p.get('r1_ref') if valid else None,r2=p.get('r2_ref') if valid else None,route=p.get('pattern'),signal_date=DAY,reasons=[],growth=gr,sector_evidence=None,core_state='UNKNOWN',issuer_findings={},work_finance=dict(local_flags=[],finance=dict(weight=25 if gr else 0,points=q.get('score') if gr else None,evidence=()),statement=None),source_growth=q,legacy_observation_only=not valid))
    assert len(rows)==len(raw)==31
    # No complete historical duplicate or sector evidence is available in this intake.
    proof=dict(regular_session_certified=False,duplicate_scope_verified=False)
    result=classify(rows,scan,raw,set(),{}, {},proof,DAY,PIN,EXPIRY,datetime.now(timezone.utc).isoformat())
    assert result['decision']=='HOLD' and not result['top'] and len(result['candidate_disposition'])==31
    result.update(asof=DAY,source_artifact=17200497416,source_sha256=PIN,intake_artifact=17223091012,trade_approved=False,delivery_authorized=False,duplicate_scope_verified=False,official_sector_certified=False)
    Path('actual_classification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    print(result['disposition_counts'])
if __name__=='__main__': run()
