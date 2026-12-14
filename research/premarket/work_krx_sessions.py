"""No-send WORK session adapter. Accept only validated source directories or pinned replay."""
import json,collections,sys,os
from datetime import datetime,timezone
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from hashlib import sha256
from tempfile import TemporaryDirectory
from c3_source_archive import ENDPOINTS,expected_sessions,validate_payloads,write
from c3_top5_session_policy import session_plan
from c3_nextgen_operating import normalize_payloads,build
from c3_balanced_validation import recent_signals,REPO
from work_krx_capture_clock import approved_capture_start
from ultimate_work_preview import PriceReadView
from ultimate_first_pullback import scan_research
from work_krx_classify import classify,delivery
from work_krx_dated import reviewed,apply_peer,attach_halt
from work_krx_kind import from_official,link
from work_krx_minimum import batch,select,risk_hash
from work_krx_scope import periodic as check_periodic,describe
from work_krx_snapshot import attach,load_snapshot
from work_krx_provenance import reuse_annual,market_scan,issuer_findings,notice_findings
from work_krx_light import cohort
from work_krx_evidence import scoped_risks,technical_row,events,history_check, timing, price_scope, market_documents, sector_excluding_self, business_match
from ultimate_daily_work import geometry_key,NO_SEND,duplicate_scope_verified
from swing_core_finance import listing_evidence
from work_krx_chart_only import encode,checked_bytes,photo_parts

from ultimate_weekly_context import weekly_from_native,entry_quality
from swing_growth_sector import market_bundle,link_sector
import scanner
import combined_discovery as u

def digest(b):return sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def require(value,why):
    if not value:raise ValueError(why)


def history(day,days,repo):
    folder=repo/'receipts/c3_top5_daily'
    ledger=repo/'reports/c3_paper/paper_ledger.json'
    require(folder.is_dir() and ledger.is_file(),'HISTORY_MISSING')
    blocked=recent_signals(day,days,folder,ledger)
    selected={f.name:digest(f.read_bytes()) for f in sorted(folder.glob('*.json')) if read(f).get('asof') in days[-21:-1]}
    scope=dict(policy='READ_ONLY_EXISTING_RESERVATIONS_AND_LEDGER',asof=day,calendar_sessions=days[-21:-1],
        blocked_codes=sorted(blocked),receipt_history_sha256=digest(json.dumps(selected,sort_keys=True).encode()),
        ledger_snapshot_sha256=digest(ledger.read_bytes()))
    return blocked,scope

def load_panel(day,panel,now):
    doc=read(panel/'shared_panel.json')
    src=doc['source']
    require(doc['schema']=='C3_WORK_SHARED_RAW_PANEL_V1' and doc['asof']==src['asof']==day and
            doc['trade_approved'] is False and doc['orders_enabled'] is False and src['delivery_authorized'] is False,'PANEL_SCOPE')
    days=expected_sessions(day)
    require(len(days)==60 and sorted(set(days))==days and days[-1]==day,'DAYS')
    earliest=approved_capture_start(day)
    require(now>=earliest,'EARLY')
    files=panel/'krx_source'
    expected={ep+'_'+d+ext for d in days for ep in ENDPOINTS.values() for ext in ('.json','.meta.json')}
    require({p.name for p in files.iterdir()}==expected and not any(p.is_symlink() for p in files.iterdir()),'PANEL_FILES')
    data={}; hashes={}; view=PriceReadView()
    with ZipFile(view,'w',ZIP_DEFLATED) as z:
        for d in days:
            for ep in ENDPOINTS.values():
                n=ep+'_'+d
                b=(files/(n+'.json')).read_bytes()
                meta=read(files/(n+'.meta.json'))
                rows=json.loads(b)['OutBlock_1']
                stamp=datetime.fromisoformat(meta['observed_at_utc'])
                require(stamp<=now and (d!=day or stamp>=earliest) and meta['source_url']=='https://data-dbg.krx.co.kr/svc/apis/sto/'+ep+'?basDd='+d and
                    (meta['asof'],meta['file'],meta['endpoint'],meta['rows'],meta['http_status'],meta['sha256'])==
                    (d,n+'.json',ep,len(rows),200,digest(b)),'BAD_SLOT')
                data[d,ep]=rows;hashes[n]=digest(b)
                z.writestr('krx_source/'+n+'.json',b)
        z.writestr('krx_source_manifest.json',json.dumps(dict(session_dates=days)))
    require(validate_payloads(data,days)==src['verification'],'COVERAGE_MISMATCH')
    bundle=scanner.load_archives([(view,digest(view.getvalue()))])
    require(bundle[1]==days,'SCANNER_DATES')
    return data,bundle,view,digest(json.dumps(hashes,sort_keys=True).encode()),src

# Same discovery rules as DOTS work_frozen_market_replay.scan with explicit session date.
def scan(panel,view,analyses,existing,blocked,asof):
    frame,days,bars,_=panel
    _,rel=u.benchmark_window(frame,days,asof)
    stages,_=u.observe_stages(frame,days,asof)
    att=u.metrics_for_date(frame,days,asof)
    transitions=u.rank_transitions(frame,days,asof)
    dispersed=u.displacement(frame,days,asof)
    hist={d:(att if d==asof else u.metrics_for_date(frame,days,d)) for d in days[-(u.RETENTION_SESSIONS+1):]}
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
                band=u.finish_band(u.audit_band(ev['lo'],ev['hi'],ev['stop']),ev['r1'],close,u.SHELF_ROUTE,ev['support_first_usable_on'],asof)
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

def run(day,panel,analysis,out,*,repo=REPO,listing_input=None,risk_input=None,sector_input=None,archive=None,market_pins=None,history_ref=None,official=None,intake=None,disclosures=None,notice_folder=None):
    now=datetime.now(timezone.utc)
    data,bundle,view,pin,src=load_panel(day,panel,now)
    frame,days,bar_index,_=bundle
    expiry=session_plan(now,day)['entry_valid_until']
    blocked,scope=history(day,days,repo)
    history_proof=history_check(repo,history_ref,min(now,datetime.fromisoformat(expiry)),scope,blocked)
    write(out/'history_check.json',history_proof)
    series,_,latest,_=normalize_payloads(data,days)
    pool,analyses,summary=build(series,pin,expiry)
    allrows={a['code']:a for a in analyses}
    native={a['code']:a for a in pool['candidates']}
    raw={r['ISU_CD']:(m,int(r['TDD_CLSPRC'])) for m,ep in ENDPOINTS.items() for r in data[day,ep]}
    require(len(raw)==len(latest) and len(allrows)==len(analyses) and all(
        raw[c]==(a['market'],a['metrics']['close']) and a['asof']==day for c,a in allrows.items()),'PRICE_SCOPE')
    fin=read(analysis/'issuer.json')
    require(fin['asof']==day and fin['trade_approved'] is False and fin['status']!='ERROR','ISSUER_SCOPE')
    obs=fin['researched']+fin['excluded']
    by={x['ticker']:x for x in obs}
    require(len(by)==len(obs) and by.keys()<=native.keys() and all(native[c]['name']==v['name'] for c,v in by.items()),'ISSUER_SET')
    if (analysis/'pool.json').exists():
        old=read(analysis/'pool.json')
        require(old['asof']==day and old['entry_valid_until']==expiry and len(old['candidates'])==len(native) and
            {p['code'] for p in old['candidates']}==native.keys() and all(
            p.get(k)==native[p['code']].get(k) for p in old['candidates'] for k in
            ('close','entry_low','entry_high','stop_ref','r1_ref','r2_ref','risk_pct','entry_status')),'NATIVE_MISMATCH')
    extras,watch,funnel,_,_=scan(bundle,view,analyses,set(native),blocked,day)
    first=scan_research(frame,days,bar_index,analyses,set(native),blocked)
    rows={}
    for c,x in native.items():
        rows[c]=dict(code=c,name=x['name'],origin='NEXTGEN',nextgen_entry_status=x.get('entry_status'),route='EXISTING_NEXTGEN_STRUCTURE',
            close=x['close'],band=[x['entry_low'],x['entry_high']],stop=x['stop_ref'],r1=x['r1_ref'],r2=x['r2_ref'],
            signal_date=day,reasons=[])
    def independent(x,p):
        c=x['code']
        if c in rows:return
        rows[c]=dict(code=c,name=allrows[c]['name'],origin='INDEPENDENT',route=x['route'],signal_date=day,
            close=raw[c][1],band=[p['entry_low'],p['entry_high']] if p else None,stop=p.get('structural_stop'),
            r1=p.get('resistance_reference'),r2=None,reasons=[] if p else ['NO_INDEPENDENT_MARKET_OR_VOLUME_SUPPORT'])
    for x in extras:independent(x,x['geometry'])
    for x in first['candidates']:independent(x,x)
    for x in watch:independent(x,{})
    listing=listing_evidence(*listing_input,day) if listing_input else {}
    risk,attested,invalid=scoped_risks(*risk_input,day,pin,min(now,datetime.fromisoformat(expiry))) if risk_input else ({},None,{})
    scan_result,ohlc=market_scan(data,days)
    independent=market_documents(official,day,pin,raw,min(now,datetime.fromisoformat(expiry)),
        ohlc=ohlc,dates=days,expiry=expiry) if official else {}
    saved,dated=reviewed(day,pin,days,min(now,datetime.fromisoformat(expiry)))
    supplemental=load_snapshot(day)
    if not official:independent=saved
    elif saved and 'session' not in read(official/'manifest.json') and 'official_api_definition' not in read(official/'manifest.json'):
        independent.update(price_scope=saved['price_scope'],session=saved['session'])
        independent['sources']['session']=saved['sources']['session']
    kind=from_official(official,rows,day,pin)
    lists=batch(official,day,pin,days[0],expiry,min(now,datetime.fromisoformat(expiry)))
    independent['list_coverage']={k:v.get('source',v.get('error')) for k,v in lists.items()}
    describe(independent,days,expiry,supplemental)
    from work_krx_preview_gate import bind_prices,price_pin
    prices=bind_prices(independent.get('price_scope') or price_scope(independent,day,days),pin)
    if prices['asof_ohlc']:
        independent['session_pin']=price_pin(prices)
    independent['price_scope']=prices
    write(out/'continuity_review.json',dict(asof=day,source_sha256=pin,**scan_result))
    proof=dict(duplicate_scope_verified=history_proof['verified'] and
               (attested is None or attested==scope) and duplicate_scope_verified(scope,days,blocked,day),
        regular_session_certified=prices['asof_ohlc'])
    write(out/'market_check.json',independent or {'status':'NO_INDEPENDENT_EXPORT','price_scope':prices})
    periodic={}
    finance=cohort(analysis,by,rows,day,now)
    write(out/'finance_checkpoint.json',dict(asof=day,source_sha256=pin,finance=finance))
    if os.environ.get('WORK_STANDARD_DART_KEY') or os.environ.get('WORK_DART_RESTORE'):
        from work_krx_standard import supplement
        supplement(out/'supplement',rows,by,finance,day,blocked,now,index=periodic)
        now=datetime.now(timezone.utc)
    peers={}; pulse={}; segments={}; outside={}; businesses={}
    if intake is None and os.environ.get('WORK_STANDARD_DART_KEY'):
        from work_krx_intake import collect,KST
        intake=out/'filings'
        targets={c:finance[c]['statement']['corp_code'] for c,r in rows.items()
                 if r['band'] and all(r['band']) and c not in blocked and finance[c]['statement']}
        collect(intake,day,targets,market=False,periodic=periodic,
                entry_day=datetime.fromisoformat(expiry).astimezone(KST).strftime('%Y%m%d'))
        now=datetime.now(timezone.utc)
        disclosures=intake
    if sector_input:
        try:
            with ZipFile(view) as z:
                pulse,segments=market_bundle(z,*sector_input,day,min(now,datetime.fromisoformat(expiry)),
                    peer_context=peers,peer_codes=set(rows))
            outside=sector_excluding_self(sector_input[0],days,view,rows,now)
            businesses={r['code']:r for r in read(sector_input[0]).get('businesses',[])}
        except (KeyError,ValueError,TypeError,AttributeError,OSError,IndexError) as error:
            peers={};outside={};segments={};businesses={}
            write(out/'sector_issue.json',dict(status='UNSCORED',reason=type(error).__name__))
    annual={}
    if periodic:
        from ultimate_daily_work import checked_json
        try:
            annual=checked_json(Path(__file__).with_name('work_annual_tables_20261211.json'),
                '4104226c6831e69df57cd982ce04b54edd9903f9e93111bd86820a253dc70b80')['tables']
        except (OSError,KeyError,ValueError):
            write(out/'annual_cache_issue.json',dict(status='NOT_REUSED'))
    for c,row in rows.items():
        f=finance[c]
        if intake:
            f['version_check']=timing(intake,c,f,day,min(now,datetime.fromisoformat(expiry)))
        if c in independent.get('unresolved',[]):row['rights_pending']=True
        row['work_finance']=f
        meta=f['statement']
        op=f['finance']['operating_profit'][2]
        if disclosures and meta and row['band'] and all(row['band']) and c not in blocked:
            row['event_review']=events(disclosures,c,meta,day,min(now,datetime.fromisoformat(expiry)))
            row['event_review']['audit_basis']='ORIGINAL_TABLE' if f['audit_original'] else (
                'STRUCTURED_ONLY' if f['audit_structured'] else 'UNVERIFIED')
            row['event_review']['capital_review']='BASIC_ONLY' if 'CAPITAL_REVIEW' not in f['local_flags'] else 'UNVERIFIED'
        findings=issuer_findings(row,by.get(c,{}),scan_result,day)
        if c not in by and findings['audit']['basis']=='NO_USABLE_RECORD':
            prior=reuse_annual(annual,c,meta,f.get('version_check',{}),periodic,min(now,datetime.fromisoformat(expiry)))
            if prior:
                findings['audit']=prior
                if 'event_review' in row:row['event_review']['audit_basis']='RECHECKED_ANNUAL_TABLE'
        elif findings['audit']['basis']=='ANNUAL_ORIGINAL_TABLE_EXTRACT' and 'event_review' in row:
            row['event_review']['audit_basis']='ORIGINAL_TABLE'
        findings['notices']=notice_findings(c,day,row.get('event_review',{}).get('hits',[]),notice_folder,scan_result)
        if notice_folder and meta and meta.get('corp_code'):
            from work_krx_notice import meeting_records
            findings['notices'].extend(meeting_records(notice_folder,findings,c,meta['corp_code'],
                                                      min(now,datetime.fromisoformat(expiry))))
        row['issuer_findings']=findings
        check_periodic(row,intake,day,min(now,datetime.fromisoformat(expiry)))
        row['geometry_sha256']=geometry_key(row,day,pin,expiry)
        attach(row,supplemental,day,pin,min(now,datetime.fromisoformat(expiry)))
        attach_halt(row,day,pin,raw[c][0],min(now,datetime.fromisoformat(expiry)))
        if not sector_input and dated:
            peer=apply_peer(row,raw[c][0],dated)
            if peer:peers[c]=peer
        if c in outside:
            group=outside[c]
            peers[c]=group
            if business_match(c,businesses.get(c),group['industry'],day,Path(sector_input[0]).parent,min(now,datetime.fromisoformat(expiry))):
                row['sector_relationship']='OFFICIAL_BUSINESS_MATCH'
                row['sector_evidence']=group['peer_only']['leading']
        if meta and op is not None and f.get('version_check',{}).get('eligible') and c in segments and c in outside:
            q=dict(receipt=meta['receipt'],corp_code=meta['corp_code'],period=meta['report_code'],
                   division=meta['statement_division'],operating_profit_krw=op)
            if link_sector(segments[c],{outside[c]["industry"]:outside[c]["peer_only"]},q,day):
                row['sector_evidence']=True
        if c in invalid:findings['packet_error']=invalid[c]
        packet=risk.get(c,{})
        row['batch_findings']=select(lists,c,raw[c][0])
        link(row,expiry,now,kind,first=days[0],day=day)
        if packet and packet.get('geometry_sha256')==row['geometry_sha256']:
            from work_krx_preview_gate import market_state
            evidence=packet.get('market_evidence',{})
            pending=market_state(c,day,evidence,market_pins or {})
            row['market_evidence']={k:v for k,v in evidence.items() if k not in pending and k in (
                'halt','management','delisting','liquidation','rights')}
    result=classify(list(rows.values()),allrows,raw,blocked,listing,risk,proof,day,pin,expiry,now.isoformat())
    weekly=weekly_from_native(view,days,rows,day)
    confirmed={v['code']:v for v in first['candidates']}
    for x in result['candidate_disposition']:
        c=x['code']
        x['weekly_context']=weekly[c]
        x['entry_quality']=entry_quality(x,weekly[c],trend_confirmation=confirmed.get(c))
        x['sector_peer_quality']=peers.get(c,{'coverage':'UNVERIFIED_OR_INSUFFICIENT'})
        if c not in peers and not sector_input and x.get('issuer_findings',{}).get('snapshot',{}).get('industry'):
            x['sector_peer_quality']={'coverage':'DATED_ROSTER_HISTORY_MISSING',
                                      'snapshot_industry':x['issuer_findings']['snapshot']['industry']}
        if archive and c in archive:
            x['archived_observations_only']=archive[c]
        require(x['no_pursuit'] and not x['allow_split_entry'] and x['outside_band']=='PASS','ENTRY_POLICY')
    for bucket in ['review','watch','top']:
        for item in result[bucket]:
            require(item.get('entry_quality') is not None,'MISSING_CONTEXT')
    contract=delivery(result,day,pin,proof)
    pins_out=[dict(code='MARKET',field='session',sha256=independent['session_pin'])] if prices['asof_ohlc'] else []
    pins_out.extend(dict(code=t['code'],field='minimum',sha256=risk_hash(t,day,pin)) for t in contract['top'])
    write(out/'preflight_pins.json',dict(asof=day,trade_approved=False,rows=pins_out))
    contract["rights_scope"]=result["rights_scope"]=independent["rights_scope"]
    contract["price_scope"]=result["price_scope"]=prices
    require(not contract['trade_approved'] and not contract['live_delivery'],'DELIVERY')
    final={x['code']:x for x in result['candidate_disposition']}
    require(final.keys()==rows.keys() and len(final)==len(result['candidate_disposition']),'MISSING_CANDIDATE')
    write(out/'finance_comparison.json',dict(asof=day,source_sha256=pin,proof=proof,
        rows=[dict(**x['work_finance'],name=x['name'],origin=x['origin'],bucket=x['bucket'],
            pending=x['core_risk_reasons'],veto=x['veto_reasons'],price_state=x['price_state'],
            score=x['research_score']['observed_points'],weight=x['research_score']['observed_weight'],
            sector=x['sector_relationship']) for x in final.values()]))
    research=[technical_row(x,proof) for x in final.values() if x['technical_research_only']]
    write(out/'technical_only.json',dict(asof=day,source_sha256=pin,rows=research,delivery_authorized=False))
    charts=out/'charts';charts.mkdir(parents=True,exist_ok=False)
    files=[]
    for c,x in final.items():
        status=x['bucket'].replace(' ','_')
        if status=='EXCLUDED':continue
        lo,hi=x['band'] or (None,None)
        require(c not in blocked and (not x['band'] or 0<x['risk_pct']<=5),'UNSAFE_PLAN')
        p=dict(code=c,name=x['name'],close=x['close'],bars=allrows[c]['bars'],entry_low=lo,
            entry_high=hi,entry_quality=x['entry_quality'],weekly_context=x['weekly_context'],research_score=x['research_score'],stop_ref=x['stop'],risk_pct=x['risk_pct'],r1_ref=x['r1'],r2_ref=x['r2'],entry_valid_until=expiry)
        name=c+'_ULTIMATE_'+status+'.png'
        (charts/name).write_bytes(encode(day,status,p,now))
        files.append(dict(image=name,code=c,name=x['name'],sha256=digest(checked_bytes(charts,day,status,p,now)),expired=not result['signal_active']))
    try:photo_parts(charts,analysis,{},contract,{},now,None,{}, {})
    except ValueError as err:require(str(err)=='NOT_APPROVED','GATE')
    else:raise ValueError('UNAPPROVED_ACCEPTED')
    result.update(asof=day,market=len(raw),full_history=len(allrows),source_sha256=pin,proof=proof,archive_expiry=expiry,
        decided_at=now.isoformat(),charts=files,duplicate_scope=scope,technical=summary['states'],issuer_count=len(obs),
        finance_verdicts=dict(collections.Counter(r.get('financial_verdict') for r in obs)),
        first_pullback=first['funnel'],independent_funnel=funnel,reused=src['reused'],requested=src['requested'],**NO_SEND)
    write(out/'market.json',{c:final[c]['bucket'] if c in final else 'NOT_SHORTLISTED' if c in allrows else 'INCOMPLETE_OR_DISCONTINUOUS' for c in raw})
    write(out/'daily_decision.json',result)
    write(out/'ultimate_delivery.json',contract)
    from work_krx_session_audit import audit
    write(out/'session_integrity.json',audit(out, expected_day=day))
    print('SESSION',day,len(raw),len(allrows),result['disposition_counts'],len(files),contract['decision'])
    return result

if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('day')
    cli.add_argument('--history-root',type=Path,default=REPO)
    for key in ('panel','analysis','out'):cli.add_argument(key,type=Path)
    for key in ('listing','risk','sector'):cli.add_argument('--'+key,nargs=2)
    cli.add_argument('--history-ref')
    cli.add_argument('--intake',type=Path)
    cli.add_argument('--notices',type=Path)
    cli.add_argument('--disclosures',type=Path)
    cli.add_argument('--official',nargs=2)
    cli.add_argument('--market-pins',nargs=2)
    cli.add_argument('--reviewed-root',type=Path)
    args=cli.parse_args()
    day,panel,analysis,out=args.day,args.panel,args.analysis,args.out
    if args.reviewed_root:
        import re
        require(re.fullmatch(r'[0-9]{8}',day),'ASOF')
        base=args.reviewed_root/day
        if (base/'inputs.json').exists():
            index=read(base/'inputs.json')
            require(index.get('asof')==day and index.get('trade_approved') is False,'REVIEWED_INPUT_SCOPE')
            for name in ('listing','risk','sector','market_pins','official'):
                if name not in index:continue
                require(getattr(args,name) is None and re.fullmatch('[a-f0-9]{64}',index[name]),'PIN_CONFLICT')
                path=base if name=='official' else base/(name+'.json')
                setattr(args,name,[path,index[name]])
    options={k+'_input':(Path(v[0]),v[1]) for k in ('listing','risk','sector') if (v:=getattr(args,k))}
    if args.market_pins:
        from ultimate_daily_work import checked_json
        manifest=checked_json(Path(args.market_pins[0]),args.market_pins[1])
        require(manifest['asof']==day and manifest['trade_approved'] is False,'MARKET_PIN_SCOPE')
        pins={(day,x['code'],x['field']):x['sha256'] for x in manifest['rows']}
        require(len(pins)==len(manifest['rows']),'DUPLICATE_PIN')
        options['market_pins']=pins
    if args.official:
        from ultimate_daily_work import checked_json
        folder=Path(args.official[0])
        checked_json(folder/'manifest.json',args.official[1])
        options['official']=folder
    require(not out.exists(),'REUSED_OUTPUT_DIRECTORY')
    try:run(day,panel,analysis,out,repo=args.history_root,history_ref=args.history_ref,intake=args.intake,disclosures=args.disclosures,notice_folder=args.notices,**options)
    except Exception as err:
        write(out/'ultimate_delivery.json',dict(asof=day,decision='HOLD',top=[],verified_panel=False,delivery_authorized=False,error=type(err).__name__,**NO_SEND))
        raise
