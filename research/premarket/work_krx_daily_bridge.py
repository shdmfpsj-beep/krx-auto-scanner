"""Offline adapter for the verified Dec 10 WORK pair. No native ZIP impersonation."""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
from zipfile import ZipFile
import json,sys
import work_frozen_market_replay as base
from ultimate_daily_work import classify,NO_SEND
from ultimate_first_pullback import scan_research
from work_krx_residual import guards
from work_krx_preview_gate import verify_png
from work_krx_chart_only import encode,checked_bytes,photo_parts

def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False))

def delivery(result,day,pin,proof):
    top=[]
    for r in result['top']:
        top.append(dict(code=r['code'],name=r['name'],asof_close=r['close'],
            entry_low=r['band'][0],entry_high=r['band'][1],stop_ref=r['stop'],
            r1_ref=r['r1'],r2_ref=r['r2'],risk_pct=r['risk_pct'],
            entry_valid_until=r['entry_valid_until'],**{'class':r['bucket'].replace(' ','_')}))
    return dict(asof=day,source_sha256=pin,decision=result['decision'],top=top,
        verified_panel=True,regular_session_certified=proof['regular_session_certified'],
        delivery_authorized=False,**NO_SEND)

def run(root,raw,prior,out):
    out.mkdir(parents=True,exist_ok=True)
    read=lambda p:json.loads((root/p).read_bytes())
    summary=read('replay_summary.json')
    risk=read('minimum_risk_evidence.json')
    issuers=guards(risk)
    day=summary['asof']
    if (day!=base.ASOF or summary['source_sha256']!=base.RAW_SHA or
        summary['raw_slots_reused']!=120 or summary['krx_http_requests'] or summary['dart_http_requests']):
        raise ValueError('ARCHIVE_SCOPE')
    report=read('analysis/all_candidate_report/manifest.json')
    for r in report['candidates']:verify_png(root/'analysis/all_candidate_report',r,day)
    ctx={}
    baseline=base.main(raw,prior,out/'baseline',verified_context=ctx)
    scan={x['code']:x for x in ctx['analyses']}
    pool=ctx['pool']
    expiry=pool['entry_valid_until']
    now=datetime.now(timezone.utc)
    if expiry!=risk['guards']['entry_valid_until'] or now<datetime.fromisoformat(expiry):raise ValueError('ARCHIVE_EXPIRY')
    blocked=set(risk['guards']['historical_duplicate_excluded_codes'])
    if (set(issuers)|blocked!=ctx['keys'] or blocked & set(issuers) or
        {x['code'] for x in report['candidates']}!=ctx['keys'] or
        len(scan)!=baseline['full_history']):raise ValueError('COVERAGE')
    frame,days,bars,_=ctx['panel']
    first=scan_research(frame,days,bars,ctx['analyses'],ctx['keys'],blocked)
    raw_map={}
    with ZipFile(raw) as z:
        shared=json.loads(z.read('shared_panel.json'))
        for ep,market in [('stk','KOSPI'),('ksq','KOSDAQ')]:
            for item in json.loads(z.read('krx_live_attempt/'+ep+'_bydd_trd_'+day+'.json'))['OutBlock_1']:
                c=item['ISU_CD']
                if c in raw_map or item['BAS_DD']!=day:raise ValueError('DUPLICATE_OR_DATE')
                raw_map[c]=(market,int(item['TDD_CLSPRC']))
                if c in scan and (scan[c]['name']!=item['ISU_NM'] or scan[c]['metrics']['close']!=raw_map[c][1]):raise ValueError('RAW_IDENTITY')
    if len(raw_map)!=baseline['market_symbols'] or not scan.keys()<=raw_map.keys():raise ValueError('MARKET')
    rows={}
    for x in baseline['rows']:
        if x['native']=='OUTSIDE_NATIVE_POOL':continue
        code=x['code']
        reasons=['PRIOR_HARD_RISK_RECONCILIATION_REQUIRED'] if x['ultimate']=='REJECTED_FINANCIAL_RISK' else []
        rows[code]=dict(code=code,name=x['name'],origin='NEXTGEN',route='EXISTING_NEXTGEN_STRUCTURE',
            band=x['entry'],close=x['close'],stop=x['stop'],r1=x['r1'],r2=x['r2'],reasons=reasons,signal_date=day)
    def add(code,route,plan):
        if code in rows:return
        rows[code]=dict(code=code,name=scan[code]['name'],origin='INDEPENDENT',route=route,
            band=[plan['entry_low'],plan['entry_high']] if plan else None,close=raw_map[code][1],
            stop=plan.get('structural_stop'),r1=plan.get('resistance_reference'),r2=None,
            reasons=[] if plan else ['NO_INDEPENDENT_MARKET_OR_VOLUME_SUPPORT'],signal_date=day)
    for x in baseline['rows']:
        if x['native']=='OUTSIDE_NATIVE_POOL':add(x['code'],x['independent_route'],x['geometry'])
    for x in first['candidates']:add(x['code'],x['route'],x)
    for x in baseline['independent_watch_rows']:add(x['code'],x['route'],{})
    proof={k:shared.get(k) is True for k in ('regular_session_certified','corporate_actions_certified')}
    proof['duplicate_scope_verified']=False # the snapshot only covers the native candidates
    # No retroactive clearance from later DART queries or from ordinary trading volume.
    result=classify(list(rows.values()),scan,raw_map,blocked,{}, {},proof,day,base.RAW_SHA,expiry,now.isoformat())
    contract=delivery(result,day,base.RAW_SHA,proof)
    if result['signal_active'] or contract['decision']!='HOLD' or contract['top']:raise ValueError('STALE_SIGNAL')
    by={x['code']:x for x in result['candidate_disposition']}
    if by.keys()!=rows.keys():raise ValueError('LOST_ISSUER')
    write(out/'market.json',{c:by[c]['bucket'] if c in by else 'NOT_SHORTLISTED' if c in scan else 'INSUFFICIENT_HISTORY' for c in raw_map})
    write(out/'ultimate_delivery.json',contract)
    cards=out/'charts'
    cards.mkdir(exist_ok=False)
    files=[]
    for x in by.values():
        c=x['code']
        if x['bucket'] not in ('REVIEW','WATCH') or not x['band']:continue
        if c in blocked or x['risk_pct']>5:raise ValueError('UNSAFE_ARCHIVE')
        plan=dict(name=x['name'],code=c,close=x['close'],bars=scan[c]['bars'],entry_low=x['band'][0],
            entry_high=x['band'][1],stop_ref=x['stop'],risk_pct=x['risk_pct'],r1_ref=x['r1'],r2_ref=x['r2'],entry_valid_until=expiry)
        filename=c+'_ULTIMATE_'+x['bucket']+'.png'
        (cards/filename).write_bytes(encode(day,x['bucket'],plan,now))
        b=checked_bytes(cards,day,x['bucket'],plan,now)
        files.append(dict(code=c,name=x['name'],image=filename,sha256=sha256(b).hexdigest(),expired=True))
    try:photo_parts(cards,root/'analysis/all_candidate_report',report,contract,{},now,None,{}, {})
    except ValueError as e:
        if str(e)!='NOT_APPROVED':raise
    else:raise ValueError('HOLD_ACCEPTED')
    result.update(asof=day,market=len(raw_map),full_history=len(scan),source_sha256=base.RAW_SHA,
        proof=proof,archive_expiry=expiry,decided_at=now.isoformat(),charts=files,source='WORK_ARCHIVED_RAW_PAIR',
        issuer_review={c:i['reason'] for c,i in issuers.items()},first_pullback=first['funnel'],**NO_SEND)
    write(out/'daily_decision.json',result)
    print('DAILY',result['decision'],result['disposition_counts'],len(files))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
