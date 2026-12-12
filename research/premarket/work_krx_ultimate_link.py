"""Pinned 12/10 no-send bridge, reusing WORK scan and DOTS functions."""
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
DOTS='c6bbc85d8e62b0a8e92a309fda88844a6b6c3f85'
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

"""WORK verified WORK zip and prior proof -> pinned DOTS discovery, no network."""
from pathlib import Path
import sys,json
from ultimate_first_pullback import scan_research
from swing_core_finance import research_minimal_risk
def discover(raw,proof,out):
    payloads,view,panel,pool,geom,fin,selection,audit=load(raw,proof)
    series,_,latest,_=normalize_payloads(payloads,panel[1])
    rebuilt,analyses,_=build(series,pool['source_id'],pool['entry_valid_until'])
    baseline={r['code'] for r in pool['candidates']}
    if {r['code'] for r in rebuilt['candidates']}!=baseline:raise ValueError('COHORT')
    duplicates=baseline-{r['code'] for r in geom['candidates']}
    extras,watch,funnel,paid,raw_count=scan(panel,view,analyses,baseline,duplicates)
    first=scan_research(*panel[:3],analyses,baseline,duplicates)
    result=dict(asof=panel[1][-1],market=len(latest),valid=len(analyses),duplicate=sorted(duplicates),
                independent=extras,watch=watch,first=first,funnel=funnel,trade_approved=False)
    result['financial']={}
    for row in fin['researched']+fin['excluded']:
        state=research_minimal_risk(cash_risk(row,(None,None),None),(row.get('decision_basis') or {}).get('source_validated'),row['financial_verdict'],archived_hard_failures=(row.get('risk_assessment') or {}).get('hard_failures'))
        result['financial'][row['ticker']]=dict(status=state['status'],pending=state['pending'],blocked=state['blocked'])
    result['dots_sha']=DOTS
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    print(len(extras),len(watch),len(first['candidates']),len(analyses))

if __name__=='__main__':discover(*map(Path,sys.argv[1:]))
