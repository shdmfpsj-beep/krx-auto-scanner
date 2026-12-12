"""Pinned WORK archive -> ULTIMATE frozen comparison. Offline; no orders, sending, or native receipts.

Run with checkout of DOTS 689e43d and pinned NEXTGEN d61f091 on PYTHONPATH.
Use the WORK originals and financial/PNG proof; do not synthesize native evidence.
"""
import argparse
import collections
import hashlib
import io
import json
import re
from datetime import date
from html import escape
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import combined_discovery as u
import scanner
from ultimate_work_preview import PriceReadView
from swing_core_finance import cash_risk
from ultimate_shadow_score import score
from vcp_shadow import Bar, detect
from c3_nextgen_operating import build, normalize_payloads

RAW_SHA='af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50'
PROOF_SHA='26ad93271b8ebd961a27f29b979ee31b86eee079ff46e178aa186ec21ee8b90d'
ASOF='20261210'
DOTS='689e43d075244d8351fc151c7c7cf553658d4aad'
NATIVE='d61f0912dba95361e2ab8a04149a0114b6c8c1d9'

def sha(b):return hashlib.sha256(b).hexdigest()
def read(z,n):return json.loads(z.read(n))
def archive(path,pin):
    b=path.read_bytes()
    if sha(b)!=pin:raise ValueError('PIN_MISMATCH')
    z=ZipFile(io.BytesIO(b))
    if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('DUPLICATE_MEMBER')
    return z

def load(raw,proof):
    with archive(raw,RAW_SHA) as z, archive(proof,PROOF_SHA) as p:
        receipt=read(z,'receipt.json'); shared=read(z,'shared_panel.json')
        source=read(p,'checkpoint/shared_panel.json')
        native=read(p,'analysis/pool.json'); geom=read(p,'analysis/geometry.json')
        fin=read(p,'analysis/issuer.json'); selection=read(p,'analysis/selection.json')
        audit=read(p,'analysis/proof.json')
        if any(x['asof']!=ASOF for x in (receipt,shared,source,native,geom,fin,selection,audit)):
            raise ValueError('ASOF_MISMATCH')
        if receipt['status']!='COMPLETE' or receipt['delivery_authorized'] is not False or any(
            x['trade_approved'] is not False for x in (shared,source,fin,native,selection,audit) if 'trade_approved' in x):
            raise ValueError('AUTHORIZATION_MISMATCH')
        days=[r['date'] for r in source['source']['verification']['coverage']]
        if len(days)!=60 or days!=sorted(set(days)) or days[-1]!=ASOF or shared['source']['verification']!=source['source']['verification']:
            raise ValueError('SESSION_COVERAGE_MISMATCH')
        payloads={}; view=PriceReadView()
        with ZipFile(view,'w',ZIP_DEFLATED) as dest:
            for day in days:
                for m in ('stk','ksq'):
                    ep=m+'_bydd_trd'; n='krx_live_attempt/'+ep+'_'+day
                    binary=z.read(n+'.json');meta=read(z,n+'.meta.json')
                    rows=json.loads(binary)['OutBlock_1']
                    if (meta['asof'],meta['endpoint'],meta['sha256'],meta['rows'],meta['http_status'])!=(day,ep,sha(binary),len(rows),200):
                        raise ValueError('RAW_SLOT_MISMATCH')
                    payloads[day,ep]=rows
                    dest.writestr('krx_source/'+ep+'_'+day+'.json',binary)
        if len(payloads)!=120:raise ValueError('RAW_PAIR_MISSING')
        panel=scanner.load_archives([(view,sha(view.getvalue()))])
        if panel[1]!=days:raise ValueError('PRICE_DATE_MISMATCH')
        return payloads,view,panel,native,geom,fin,selection,audit

def pct(cur,prev):
    return round(100*(cur/prev-1),2) if type(cur) in (int,float) and type(prev) in (int,float) and prev>0 else None

def growth(row):
    """Recorded exact-receipt observations, not raw quarter verification."""
    a=row.get('annual_trend') or {};r=row.get('recent_metrics') or {};basis=row.get('decision_basis') or {}
    if basis.get('source_validated') is not True:return {}
    for rec,daykey,hashkey in [('annual_receipt_no','filing_date','annual_sha256'),('interim_receipt_no','interim_filing_date','interim_sha256')]:
        n=str(row.get(rec,''));d=str(row.get(daykey,'')).replace('-','');h=basis.get(hashkey,'')
        if not re.fullmatch(r'\d{14}',n) or n[:8]!=d or d>ASOF or not re.fullmatch(r'[a-f0-9]{64}',h):return {}
        if not any(e.get('sha256')==h and e.get('expected_receipt')==n and e.get('returned_receipts')==[n]
                   for e in row.get('source_observations',[])):return {}
    def period(x):
        rev,op=x.get('revenue'),x.get('operating_profit')
        prv,pop=x.get('previous_revenue'),x.get('previous_operating_profit')
        margin=round(100*op/rev,2) if type(op) in (int,float) and type(rev) in (int,float) and rev>0 else None
        prev_margin=round(100*pop/prv,2) if type(pop) in (int,float) and type(prv) in (int,float) and prv>0 else None
        return dict(sales_yoy_pct=pct(rev,prv),op_yoy_pct=pct(op,pop),operating_profit_krw=op,
                    margin_pct=margin,margin_yoy_pp=round(margin-prev_margin,2) if margin is not None and prev_margin is not None else None)
    return dict(annual=period(a),recent_ytd=period(r),annual_receipt=row['annual_receipt_no'],interim_receipt=row['interim_receipt_no'],
                evidence='WORK_RECORDED_EXACT_RECEIPT_METRICS_NOT_RAW_QUARTER_CERTIFIED',quarter_unverified=True)

def financial_comparison(row):
    result=cash_risk(row,(None,None),None)
    # WORK published derived observations, not source statements with issued capital.
    g=growth(row)
    return dict(native=row['financial_verdict'],core=result,growth=g,
        sector='UNVERIFIED_DATED_WHOLE_MARKET_CLASSIFICATION_AND_BUSINESS_LINKAGE',
        financial_observation_complete=bool(g),trade_approved=False)

def scan(panel,view,analyses,existing,blocked):
    frame,days,bars,_=panel
    _,rel=u.benchmark_window(frame,days,ASOF)
    stages,_=u.observe_stages(frame,days,ASOF)
    att=u.metrics_for_date(frame,days,ASOF)
    transitions=u.rank_transitions(frame,days,ASOF)
    dispersed=u.displacement(frame,days,ASOF)
    hist={d:(att if d==ASOF else u.metrics_for_date(frame,days,d)) for d in days[-(u.RETENTION_SESSIONS+1):]}
    recent=frame[frame.day.isin(days[-25:])]
    turn={(d,m,k):int(v) for d,m,k,v in recent[['day','market','code','turn']].itertuples(index=False,name=None)}
    totals={m:g.groupby('day').turn.sum().to_dict() for m,g in recent.groupby('market')}
    paid,paid_coverage=u.observed_averages(view,days,bars,turn)
    by={r['code']:r for r in analyses};funnel=collections.Counter();extras=[];watch=[]
    for k,(market,close,a) in att.items():
        row=by.get(k)
        if not row or row['market']!=market or row['metrics']['close']!=close:continue
        s=stages.get(k,(None,None,None))[2];r=rel.get(k);m=transitions.get(k,(None,None,None))[2]
        gate=u.admission_block(row,k in existing,k in blocked)
        flags=u.independent_components(a,r,s,m)
        if flags:funnel['COMPONENT_INTERSECTION']+=1
        if gate not in (None,'NATIVE_20_SESSION_RELATIVE_STRENGTH'):
            if flags:funnel[gate]+=1
            continue
        values={d:turn.get((d,market,k),0) for d in days[-25:]}
        if a.get('data')=='OBSERVED' and a.get('flag')!='PRICE_ALREADY_EXPANDED':
            repair=u.compressed_setup(days,bars,k,values,totals[market],r)
            if repair:
                band=u.compressed_band(row,days,bars,repair)
                funnel['COMPRESSED_REPAIR_SIGNAL']+=1
                if band:extras.append(dict(code=k,name=row['name'],route=u.REPAIR_ROUTE,geometry=band));continue
            shelf=u.shelf_observe(days,bars,k,values,totals[market],r,watch_only=True)
            plan=row.get('representative_plan') or {}
            if shelf and shelf[0]=='WATCH_SETUP_ONLY' and not plan.get('valid') and not u.INVALID_PLAN.intersection((row.get('reasons') or [])+(plan.get('reasons') or [])):
                ev=shelf[1]
                band=u.finish_band(u.audit_band(ev['lo'],ev['hi'],ev['stop']),ev['r1'],close,u.SHELF_ROUTE,ev['support_first_usable_on'],ASOF)
                if band and band['entry_state']=='IN_BAND_AT_SNAPSHOT_NOT_FILL':watch.append(dict(code=k,route=u.SHELF_ROUTE,geometry=band))
        p=u.paid_price_evidence(row,days,bars,paid,values,r,a,gate)
        pb=u.lead_fixed_band(row,days,bars,close) if p else None
        route=u.component(a,r,s,m) if gate is None else None
        retained=disp=None
        if gate is None and not route:
            retained=u.retained_observation(days,bars,k,market,hist)
            if retained:route=u.sequential_route(retained,r,s,m)
        if gate is None and not route and k in dispersed and dispersed[k][:2]==(market,close):
            alternate=u.sequential_route(dispersed[k][2],r,s,m)
            if a.get('data')=='OBSERVED' and a.get('flag')!='PRICE_ALREADY_EXPANDED' and a['prior20_median_daily_turnover_krw']>=2e9 and alternate:
                route='LIQUID_PEER_SHARE_DISPLACEMENT_AND_PRICE';disp=dispersed[k][2];retained=None
        band=u.assess_geometry(row,days,bars,close) if route else None
        if route:funnel['ADDITIONAL_SIGNAL']+=1
        if band and (route=='EMERGING_RELATIVE_RANK_AFTER_TURNOVER' or retained or disp) and not u.route_recovery(days,bars,k,band,retained,disp):band=None
        if not band and pb:band=pb;route=u.PAID_PRICE_ROUTE
        if band:extras.append(dict(code=k,name=row['name'],route=route,geometry=band))
        elif route:funnel['NO_SAFE_CONFIRMED_BAND']+=1
    return extras,watch,dict(funnel),paid_coverage,len(att)

def main(raw,proof,out,*,verified_context=None):
    payloads,view,panel,pool,geom,fin,selection,audit=load(raw,proof)
    series,_,latest,_=normalize_payloads(payloads,panel[1])
    reconstructed,analyses,ng=build(series,pool['source_id'],pool['entry_valid_until'])
    old={r['code']:r for r in pool['candidates']};new={r['code']:r for r in reconstructed['candidates']}
    if old.keys()!=new.keys() or any(any(old[c].get(k)!=new[c].get(k) for k in ('entry_status','entry_low','entry_high','stop_ref','risk_pct','r1_ref','r2_ref','close'))
        for c in old):raise ValueError('NEXTGEN_REPRODUCTION_MISMATCH')
    if verified_context is not None:
        verified_context.update(panel=panel,pool=pool,analyses=analyses,keys=set(reconstructed_row['code']
                                for reconstructed_row in reconstructed['candidates']))
    blocked=set(old)-{r['code'] for r in geom['candidates']}
    finance={r['ticker']:financial_comparison(r) for r in fin['researched']+fin['excluded']}
    extras,watch,funnel,paid,raw_count=scan(panel,view,analyses,set(old),blocked)
    by={r['code']:r for r in analyses};rows=[]
    for c,r in old.items():
        f=finance.get(c);g=(f or {}).get('growth',{})
        state='DUPLICATE_EXCLUDED' if c in blocked else 'REJECTED_FINANCIAL_RISK' if f and f['core']['blocked'] else 'REVIEW' if r['entry_status']!='WATCH' else 'WATCH'
        # VCP uses volume from the same verified raw price series; no extra points.
        vcp=detect([Bar(b['date'],int(b['high']),int(b['low']),int(b['volume'])) for b in r['bars']],ASOF)
        metrics=by[c]['metrics']
        diagnostic=score(dict(band=[r.get('entry_low'),r.get('entry_high')],stop=r.get('stop_ref'),
            r1=r.get('r1_ref'),close=int(r['close']),price_state=r['entry_status'],growth={}),metrics,None)
        rows.append(dict(code=c,name=r['name'],native=r['entry_status'],ultimate=state,close=r['close'],
            entry=[r.get('entry_low'),r.get('entry_high')],stop=r.get('stop_ref'),risk=r.get('risk_pct'),
            r1=r.get('r1_ref'),r2=r.get('r2_ref'),finance=f, vcp=vcp,price_score_diagnostic=diagnostic,valid_until=pool['entry_valid_until'],
            price_access_historical_only=True,trade_approved=False))
    for x in extras:
        rows.append(dict(code=x['code'],name=x['name'],native='OUTSIDE_NATIVE_POOL',ultimate='REVIEW',
            independent_route=x['route'],geometry=x['geometry'],finance=None,duplicate_state='UNVERIFIED_OUTSIDE_ARCHIVED_COHORT',
            price_access_historical_only=True,trade_approved=False))
    for x in watch:
        x['name']=by[x['code']]['name']
        x['state']='WATCH_ONLY_NO_CONFIRMED_INTERSECTION'
        x['duplicate_state']='UNVERIFIED_OUTSIDE_ARCHIVED_COHORT'
        x['finance_state']='UNVERIFIED'
        x['trade_approved']=False
    vcp_counts=collections.Counter()
    for a in analyses:
        pattern=detect([Bar(b['date'],int(b['high']),int(b['low']),int(b['volume'])) for b in a['bars']],ASOF)
        vcp_counts[pattern['state']]+=1
    counts=collections.Counter(r['ultimate'] for r in rows)
    result=dict(asof=ASOF,raw_sha256=RAW_SHA,proof_sha256=PROOF_SHA,dots_commit=DOTS,nextgen_commit=NATIVE,
        sessions=60,payloads=120,market_symbols=len(latest),full_history=len(analyses),raw_attention_symbols=raw_count,
        nextgen_states=ng['states'],native_status=selection['operational_status'],native_finance_counts=audit['decision']['financial_decisions'],
        ultimate_counts=dict(counts),independent_extra=len(extras),independent_watch=len(watch),route_funnel=funnel,
        paid_price_source_coverage=paid,vcp_full_market_diagnostic=dict(vcp_counts),
        strategy_scope={'CAN_SLIM':'ANNUAL_YTD_GROWTH_AND_RELATIVE_STRENGTH_ONLY; QUARTERLY_INSTITUTIONAL_AND_MARKET_DIRECTION_NOT_VERIFIED',
            'SEPA':'EXISTING_STRUCTURE_SUPPORT_TREND_RISK_ROUTE; NOT_FULL_SEPA_CERTIFICATION',
            'VCP':'SHADOW_DIAGNOSTIC_ONLY_NO_DUPLICATE_POINTS_OR_ADMISSION'},rows=rows,independent_watch_rows=watch,top_a=0,top_b=0,
        status='RESEARCH_HOLD_DATA_INCOMPLETE',sector_state='UNVERIFIED_DO_NOT_SCORE',rank_state='UNAVAILABLE_COMMON_SECTOR_AND_QUARTER_EVIDENCE',
        new_krx_requests=0,new_dart_requests=0,telegram_sends=0,trade_approved=False,production_applied=False)
    out.mkdir(parents=True,exist_ok=True);(out/'comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','independent_watch_rows')},ensure_ascii=False),flush=True)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--proof',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    main(a.raw,a.proof,a.out)

