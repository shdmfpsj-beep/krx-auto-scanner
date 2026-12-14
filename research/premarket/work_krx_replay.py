"""Replay the changed gates on the immutable Dec 11 decision, without rerunning discovery."""
import json
from pathlib import Path
from datetime import datetime
from collections import Counter
from work_krx_dated import HOME,panel_dates,checked,DECISION,REVIEWED,reviewed,apply_peer,attach_halt
from work_krx_classify import classify,delivery,geometry_key
from work_krx_snapshot import load_snapshot,attach
from work_krx_provenance import audit_details
from work_krx_preview_gate import preview,bind_prices,price_pin
from ultimate_shadow_score import PROPOSED_WEIGHTS

from work_krx_scope import periodic,scope
from work_krx_light import cohort
from work_krx_kind import link,bridge,resistance,from_official
from work_krx_minimum import batch,select,risk_hash,disclosure_delta,event_leads

def replay(panel,analysis,decision,intake=None,official=None,manifest=None,delta=None,issuer=None,monitor=False):
    d=checked(decision,DECISION)
    day,pin,expiry=d['asof'],d['source_sha256'],d['archive_expiry']
    days=panel_dates(panel,pin,day)
    t=checked(HOME/f'work_krx_dated_{day}.json',REVIEWED[day])
    now=datetime.fromisoformat('2026-12-14T03:32:00+09:00')
    if monitor:now=datetime.fromisoformat('2026-12-14T10:22:00+09:00')
    issuer_index=checked(issuer/'index.json','d5711e18577161454506461eef599b4fdf88f7f08376b382f54ebe2afb4871c9') if issuer else None
    saved,peers=reviewed(day,pin,days,now)

    native=checked(analysis/'pool.json','f987a186000d2f0132c3849adacbd62a6a5461c7c9d103d0485934c7fe2320a7')
    pool={x['code']:x for x in native['candidates']}
    issuers=checked(analysis/'issuer.json','1f4ef1c41d9b5abc601de35965d39aa2344b43d15b670376f1c493169a4b9b65')
    by={x['ticker']:x for x in issuers['researched']+issuers['excluded']}
    findings=checked(HOME/'WORK_EVIDENCE_20261211.json','b7ffdc60f6523d8226c58415c7c874a27b66c1fd0848221531bffe4ef127be92')
    records={x['code']:x['findings'] for x in findings['rows']}
    snapshot=load_snapshot(day)
    ohlc={r['ISU_CD']:r for p in panel.glob('*_bydd_trd_'+day+'.json')
         for r in json.loads(p.read_bytes())['OutBlock_1']}
    raw={c:(r['MKT_NM'],int(r['TDD_CLSPRC'])) for c,r in ohlc.items()}
    market=scope(day,pin,days,raw,expiry,now,saved,official,manifest,snapshot,ohlc)
    lists=batch(official,day,pin,days[0],expiry,now)
    proof=dict(duplicate_scope_verified=d['proof']['duplicate_scope_verified'],
               regular_session_certified=market['price_scope']['asof_ohlc'])
    checked(analysis/'public_statement_evidence.json','4d6d8c0f5fbda991125ee160798ba44960f5071e78d9f8e0158e566d4b511812')
    if intake:checked(intake/'index.json','01cc06bc52992b65520705f6d55ded047b59b5cb9f31c42f83fe8d16f8e9192a')
    finance=cohort(analysis,by,records,day,now)
    # Reuse the four original checks. Other names need continuity diagnostics
    # only if there is a new rights list that could otherwise clear them.
    history={}
    if lists.get('rights',{}).get('source'):
        from work_krx_provenance import market_scan,ENDPOINTS
        need={x['code'] for x in d['candidate_disposition']}-set(records)
        source={(dt,ep):[r for r in json.loads((panel/f'{ep}_{dt}.json').read_bytes())['OutBlock_1']
                        if r['ISU_CD'] in need] for dt in days for ep in ENDPOINTS.values()}
        history=market_scan(source,days)[0]['history']
    scan={}
    rows=[]
    prior={x['code']:x for x in d['candidate_disposition']}
    kind=from_official(official,prior,day,pin)
    for c,old in prior.items():
        x=dict(old,batch_findings=select(lists,c,raw[c][0]))
        if c in pool:
            p=pool[c]
            x.update(band=[p['entry_low'],p['entry_high']],nextgen_entry_status=p['entry_status'])
        if x['geometry_sha256']!=geometry_key(x,day,pin,expiry) or raw[c][1]!=x['close']:
            raise ValueError('PLAN '+c)
        scan[c]=dict(asof=day,market=raw[c][0],metrics=dict(atr14=x['atr14']),
            overheated='OVERHEAT_OR_UNVERIFIED' in x['veto_reasons'],
            pharmaceutical_biotech_excluded='PHARMA_BIO_OR_SCREEN_UNVERIFIED' in x['veto_reasons'])
        x['reasons']=[v for v in x['reasons'] if v not in x['veto_reasons']+x['core_risk_reasons']
                      and v!='MARKET_OR_DUPLICATE_SCOPE_UNVERIFIED']
        f=x['work_finance']
        x['issuer_findings']=records.get(c) or dict(audit=audit_details(by.get(c,{}),f,day),
                                                   capital=f.get('period_equity',{}))
        if c in history:x['issuer_findings']['continuity']=history[c]
        x['issuer_findings']['capital_screen']={k:f.get(k) for k in ('capital_krw','equity_krw','local_flags')}
        if c in finance and finance[c]['statement']==f['statement']:
            f['period_equity']=finance[c]['period_equity']
            periodic(x,intake,day,now)
        if c in market.get('unresolved',[]):x['rights_pending']=True
        attach(x,snapshot,day,pin,now)
        attach_halt(x,day,pin,raw[c][0],now)
        x['sector_peer_quality']=apply_peer(x,raw[c][0],peers)
        link(x,expiry,now,kind,first=days[0],day=day)
        if issuer_index and c in records and delta:
            corp=records[c]['audit']['corp_code']
            dlt=disclosure_delta(delta,c,corp,now)
            x['issuer_findings']['new_notice_leads']=event_leads(
                doc for category in ('B','I') for doc in dlt.get(category,{}).get('documents',[])
                if day<doc['rcept_dt']<=now.strftime('%Y%m%d'))
            x['issuer_findings']['insolvency_window']=bridge(issuer,issuer_index,c,corp,day,pin,now,dlt)
        rows.append(x)
    result=classify(rows,scan,raw,set(d['duplicate_scope']['blocked_codes']),{},{},proof,day,pin,expiry,now.isoformat())
    if any(r.get('trade_approved') or r.get('live_delivery') for r in rows):raise ValueError('REPLAY_CANNOT_AUTHORIZE')
    contract=delivery(result,day,pin,proof)
    prices=bind_prices(market['price_scope'],pin)
    price_pins={(day,'MARKET','session'):price_pin(prices)}
    for t in contract['top']:price_pins[day,t['code'],'minimum']=risk_hash(t,day,pin)
    contract['price_scope']=prices
    contract['rights_scope']=market['rights_scope']
    try:
        preview(None,dict(asof=day,entry_valid_until=expiry),contract,{},now,(),price_pins)
    except ValueError as e:
        if str(e) not in ('NO_ELIGIBLE_TOP','DUPLICATE_SCOPE','SESSION','UNAPPROVED'):raise
        blocked=str(e)
    else:raise ValueError('PREFLIGHT_OPEN')
    out=[]
    for x in result['candidate_disposition']:
        c=x['code']
        old=prior[c]
        if x['price_state']!=old['price_state']:raise ValueError('PRICE_STATE '+c)
        g=x['sector_peer_quality']
        # Frozen historical technical inputs. Only sector coverage changes, no replay ranking.
        before=old['research_score']
        pts=x['research_score']['components']['sector']
        components=dict(before['components'],sector=pts)
        subsequent=disclosure_delta(delta,c,x['issuer_findings'].get('audit',{}).get('corp_code'),
                                    datetime.fromisoformat('2026-12-14T09:53:00+09:00')) if delta else {}
        out.append(dict(subsequent_monitoring=subsequent,code=c,name=x['name'],before=old['bucket'],after=x['bucket'],
            resistance=resistance(old['entry_quality'],old.get('r1'),old.get('r2'),(old['band'] or [None,None])[1]),
            price_state=x['price_state'],nextgen=x.get('nextgen_entry_status'),weekly=x['weekly_context'],
            core_pass=x['core_pass'],duplicate_clear_20d=x['duplicate_clear_20d'],market_evidence=x.get('market_evidence',{}),
            native_entry_diagnostics=pool[c].get('diagnostic_reasons') if c in pool else None,
            native_entry_diagnostics_source='NEXTGEN_POOL' if c in pool else 'NOT_PRESERVED',
            old_reasons=old['reasons'],reasons=x['reasons'],core=x['risk_scope'],findings=x['issuer_findings'],sector=g,
            prior_points=before['observed_points'],prior_weight=before['observed_weight'],
            components=components,points=round(sum(a for a in components.values() if a is not None),3),
            weight=before['observed_weight']+(PROPOSED_WEIGHTS['sector'] if pts is not None else 0),
            sector_rank_input=x['score_input']['sector'],ranked=x['ranking_applied'],finance_basis=x['work_finance']['ranking_basis']))
    return dict(checked_at=now.isoformat(),mode='INTRADAY_MONITOR' if monitor else 'ORIGINAL_REPLAY',contract=contract,preflight_block=blocked,before=d['disposition_counts'],
                after=result['disposition_counts'],rows=out)

if __name__=='__main__':
    import sys
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('--records',type=Path)
    cli.add_argument('--issuer',type=Path)
    cli.add_argument('--monitor',action='store_true')
    cli.add_argument('--delta',type=Path)
    cli.add_argument('--intake',type=Path)
    cli.add_argument('--official',nargs=2)
    args=cli.parse_args(sys.argv[5:])
    opts=dict(official=Path(args.official[0]),manifest=args.official[1]) if args.official else {}
    obj=replay(*map(Path,sys.argv[1:4]),intake=args.intake,delta=args.delta,issuer=args.issuer,monitor=args.monitor,**opts)
    if args.records:
        from work_krx_notice import meeting_records
        # Post-expiry appendix only. No feedback into the 10:22 replay or score.
        later={}
        for row in obj['rows']:
            f=row['findings']
            notes=meeting_records(args.records,f,row['code'],f.get('audit',{}).get('corp_code'),
                                  datetime.fromisoformat('2026-12-14T15:41:00+09:00'))
            if notes:later[row['code']]=notes
        obj['post_expiry_meeting_notices']=later
    Path(sys.argv[4]).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(obj['contract'],obj['after'],obj['preflight_block'])
    print(Counter(x['components']['sector'] for x in obj['rows']))
