"""Single read-only research entry point: exact native intake, independent scan and mobile report."""
import argparse
from collections import Counter
from datetime import datetime, time
from html import escape
import json
from math import isfinite
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from evidence_pin import verify_native_evidence
from practical_top5 import proximity, run as practical
from swing_core_finance import day, indexed, listing_evidence, number, read
from ultimate_trial import evaluate as broad
from ultimate_shadow_score import compare as score_shadow
from swing_growth_sector import business_exclusion, market_bundle
from issuer_business_context import attach_pump_business

KST = ZoneInfo('Asia/Seoul')
PATTERNS = {'P1':'FIRST_PULLBACK','P2':'BREAKOUT_SUPPORT','P3':'SUPPORT_RECLAIM',
            'P4':'COMPRESSION_RELEASE','P5':'TREND_TRANSITION'}
READY = {'ENTRY_READY','NEAR_ENTRY'}
ROUTE_KO = {'FIRST_PULLBACK':'상승 첫 눌림','BREAKOUT_SUPPORT':'돌파 후 지지',
            'SUPPORT_RECLAIM':'지지 회복','COMPRESSION_RELEASE':'압축 후 반전',
            'TREND_TRANSITION':'상승 구조 전환',
            'DATED_TURNOVER_LEAD_FIRST_BREAKOUT_RETEST':'선행 거래대금 · 돌파 후 첫 눌림'}
PHARMA_EXTRA={
    '004720':('20260515','https://kind.krx.co.kr/external/2026/05/15/001575/20260515003459/11013.htm'),
}


def excluded_business(code,asof):
    evidence=PHARMA_EXTRA.get(code)
    return bool(business_exclusion(code,asof) or evidence and day(evidence[0])<day(asof))


def sector_relationship(segment,q,market_support):
    if not segment:
        return 'UNVERIFIED'
    if (segment.get('source')=='DATED_RESEARCH_THEME_CROSSREFERENCE'
            and segment.get('document_locator') and segment.get('theme_only') is True):
        return 'THEME_ONLY'
    share=segment.get('external_revenue_share')
    if (not q or segment.get('source')!='OPENDART_VERIFIED_SEGMENT_DISCLOSURE'
            or segment.get('receipt_namespace')!='DART' or not segment.get('document_locator')
            or any(not q.get(k) or q[k]!=segment.get(k) for k in ('receipt','corp_code','division','period'))
            or type(share) not in (int,float) or not .25<=share<=1):
        return 'UNVERIFIED'
    return 'DIRECT_EARNINGS_EVIDENCE' if market_support else 'BUSINESS_RELATED'



def native_input(z, asof, completed_at):
    manifest=read(z,'krx_source_manifest.json')
    rec=read(z,'receipt.json')
    policy=rec['session_policy']
    dates=manifest['session_dates']
    cutoff=datetime.fromisoformat(completed_at)
    expiry=datetime.fromisoformat(rec['entry_valid_until']).astimezone(KST)
    d=day(policy['entry_session'])
    if (cutoff.utcoffset() is None or len(dates) < 21 or dates[-1] != asof
            or policy['asof'] != asof or expiry.date() != d or d <= day(asof)
            or not datetime.combine(d,time(8),KST) <= cutoff < expiry):
        raise ValueError('WRONG_SESSION_OR_PRE_0800_RECEIPT')
    result={}
    for tag,market,minimum in (('stk','KOSPI',500),('ksq','KOSDAQ',800)):
        member=f'{tag}_bydd_trd_{asof}'
        raw=read(z,f'krx_source/{member}.json')['OutBlock_1']
        m=read(z,f'krx_source/{member}.meta.json')
        stamp=datetime.fromisoformat(m['observed_at_utc'])
        if (m['asof'] != asof or m['rows'] != len(raw) or len(raw) < minimum
                or not datetime.combine(d,time(8),KST) <= stamp <= cutoff):
            raise ValueError('MISSING_LATE_OR_WRONG_DATE_MARKET_SOURCE')
        clean=indexed(raw,'ISU_CD')
        for code,r in clean.items():
            if r['BAS_DD'] != asof or r['MKT_NM'] != market or code in result:
                raise ValueError('BAD_MARKET_OR_DUPLICATE_SOURCE')
            result[code]=(market,number(r['TDD_CLSPRC']))
    return result,dates,policy,manifest['verification']


def price_read(code,r,days,source_id,raw):
    p=r.get('representative_plan') or {}
    kind=PATTERNS.get(p.get('pattern'))
    m=r.get('metrics') or {}
    if not kind or raw != (r['market'],m.get('close')):
        return None
    if (r.get('overheated') is not False or r.get('pharmaceutical_biotech_excluded') is not False
            or r.get('trade_approved') is not False or excluded_business(code,days[-1])):
        return None
    g=p.get('geometry') or {}; primary=p.get('original_plan') or {}
    support=p.get('support') or {}; target=p.get('targets') or {}
    low,high,stop=(g.get(k) for k in ('entry_low','entry_high','stop'))
    idx=p.get('trigger'); known=support.get('known')
    close=raw[1];r1=target.get('r1')
    if (p.get('valid') is not True or g.get('valid') is not True or p.get('signal_not_backdated') is not True
            or p.get('original_plan_changed') is not False or p.get('reasons')
            or type(idx) is not int or type(known) is not int or not 0<=known<=idx<len(days)
            or p.get('trigger_date') != days[idx] or p.get('signal_use_session_index') != idx+1
            or len(days)-1-idx > 10 or primary.get('code') != code or primary.get('source_id') != source_id
            or (low,high,stop)!=tuple(primary.get(k) for k in ('initial_entry_low','initial_entry_high','initial_structural_stop'))
            or r1!=primary.get('initial_r1') or target.get('r2')!=primary.get('initial_r2')):
        return None
    seen=proximity(close,low,high,stop,r1,m.get('atr14'))
    if seen not in READY and seen != 'TOO_FAR_ABOVE_BAND':
        return None
    turnover=m.get('value20'); rs=m.get('rs'); v=p.get('volume_phase') or {}
    reason=[]
    if r.get('research_observation_only') is not False:
        reason.append('OBSERVATION_ONLY_IN_ARCHIVE')
    if type(turnover) not in (int,float) or not isfinite(turnover) or turnover < 1_000_000_000:
        reason.append('BELOW_EXISTING_20D_LIQUIDITY_FLOOR')
    if not ((type(rs) in (int,float) and isfinite(rs) and rs>0) or v.get('impulse_participation_expanded') is True
            or v.get('recovery_expansion') is True):
        reason.append('NO_INDEPENDENT_MARKET_OR_VOLUME_SUPPORT')
    if seen not in READY:
        reason.append(seen)
    return {'code':code,'name':r['name'],'route':kind,'signal_date':p['trigger_date'],
            'price_state':seen,'band':[low,high],'stop':stop,'r1':r1,'r2':target.get('r2'),
            'risk_pct':100*(high-stop)/high,'close':close,'avg_turnover_krw':turnover,
            'market_rs_pct':100*rs if type(rs) in (int,float) and isfinite(rs) else None,
            'growth':None,'sector_relationship':'UNVERIFIED','reasons':reason,
            'trade_approved':False}


def choose_archived_route(code, record, days, source_id, raw):
    """Keep a usable primary; otherwise evaluate independently eligible archived alternatives."""
    primary = price_read(code, record, days, source_id, raw)
    paths = [candidate for plan in record.get('plans', []) if
             (candidate := price_read(code, record | {'representative_plan': plan}, days, source_id, raw))]

    def viable(candidate):
        return candidate is not None and candidate['price_state'] in READY and not candidate['reasons']

    found = primary
    if not viable(primary):
        alternatives = [p for p in paths if viable(p)]
        if alternatives:
            # Prefer inside the band, then smaller distance and less upper-band stop risk.
            # Finish with stable structural tie-breakers; do not use later outcomes.
            chosen = min(alternatives, key=lambda p: (
                p['price_state'] != 'ENTRY_READY',
                max(0, p['close'] - p['band'][1]) / p['band'][1], p['risk_pct'],
                p['route'], tuple(p['band']), p['stop'], p['signal_date'],
                p['r1'], p['r2'] or 0))
            found = chosen | {'archived_route_fallback': True,
                              'representative_route_state': primary['price_state'] if primary else 'NO_VALID_PLAN'}
    observed = {p['route'] for p in paths}
    if found is not None:
        found = found | {'other_checked_routes': sorted(observed - {found['route']})}
    return found, observed


def build_buckets(reviewed, independent, verified_scope):
    top,watch,review=[],[],[]
    reviewed_codes=set()
    for r in reviewed.get('policy_eligible_pool',reviewed['research_top5'])+reviewed['pending_core_review']:
        r=dict(r)
        if r['code'] in reviewed_codes:
            raise ValueError('DUPLICATE_ELIGIBLE_ISSUER')
        reviewed_codes.add(r['code'])
        r.setdefault('sector_relationship','DIRECT_EARNINGS_EVIDENCE' if r['sector_evidence'] else 'UNVERIFIED')
        if 'asof' in r and excluded_business(r['code'],r['asof']):
            continue
        price_ready = r.get('price_state') in READY
        core_ready = r['core_state']=='CORE_PASS' and verified_scope and not r.get('legacy_observation_only')
        reasons = r['reasons'] + ([] if verified_scope else ['KRX_CORPORATE_ACTIONS_UNVERIFIED'])
        if not price_ready:
            reasons = [*reasons, 'PRICE_ACCESS_NOT_READY']
        if core_ready and price_ready:
            top.append(r|{'tier':'TOP A' if r['price_state']=='ENTRY_READY' else 'TOP B'})
        elif core_ready:
            watch.append(r|{'watch_only':True,'reasons':reasons})
        else:
            review.append(r|{'reasons':reasons})
    for r in independent:
        if r['code'] in reviewed_codes:
            continue
        row=r|{'watch_only':bool(r['reasons'])}
        if row['watch_only']:
            watch.append(row)
        else:
            review.append(row|{'reasons':['INDEPENDENT_ISSUER_FINANCIAL_DOSSIER_MISSING',
                                        'DATED_KRX_RESTRICTIONS_OR_ACTIONS_MISSING']})
    top.sort(key=lambda r:(r['tier']!='TOP A',-r['score'],r['code']))
    return top[:5],watch,review


def observe(ohlc, band, stop):
    """Classify what four reported prices prove, never all underlying trades."""
    o,h,l,c=ohlc
    if not (0<l<=min(o,c)<=max(o,c)<=h and 0<stop<band[0]<=band[1]):
        raise ValueError('INVALID_OBSERVATION_RANGE')
    lo,hi=band
    if h<lo or l>hi:
        band_state='BAND_NOT_REACHED_PASS'
    elif any(lo<p<hi for p in ohlc):
        band_state='RECORDED_IN_BAND_PRICE_NOT_A_FILL'
    elif any(p in (lo,hi) for p in ohlc):
        band_state='RECORDED_BAND_EDGE_PRICE_NOT_A_FILL'
    else:
        band_state='RANGE_OVERLAPS_BAND_NOT_A_FILL'
    stop_state=('CLOSE_AT_OR_BELOW_STOP' if c<=stop else
                'INTRADAY_STOP_LEVEL_ONLY' if l<=stop else 'STOP_LEVEL_NOT_OBSERVED')
    return {'state':band_state,'stop_evidence':stop_state,'fill':None,'sequence':None}


def scoped_observation(bar, band, stop, certified):
    observed=observe(bar,band,stop)
    if certified is not True:
        return dict(state='DAILY_PRICE_SCOPE_UNVERIFIED',stop_evidence='UNVERIFIED',
                    fill=None,sequence=None)
    return observed


def opening_access(ohlc, band, stop):
    """Counterfactual opening accessibility, separate from daily range overlap."""
    opening=ohlc[0]
    if opening<=stop:
        return 'OPEN_AT_OR_BELOW_STOP_DO_NOT_ENTER'
    if opening<band[0]:
        return 'OPEN_BELOW_BAND_NEEDS_RECONFIRMATION'
    if opening>band[1]:
        return 'OPEN_ABOVE_BAND_NO_CHASE'
    return 'OPEN_WITHIN_BAND_NOT_A_FILL'


def quote_snapshot(z,asof):
    board={}
    for market in ('stk','ksq'):
        raw=read(z,f'krx_source/{market}_bydd_trd_{asof}.json')['OutBlock_1']
        for k,r in indexed(raw,'ISU_CD').items():
            if k in board or r['BAS_DD']!=asof:
                raise ValueError('DUPLICATE_OR_WRONG_OBSERVATION_ROW')
            board[k]=(market,tuple(number(r[x]) for x in
                ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL','LIST_SHRS','CMPPREVDD_PRC')))
    return board


def observed_continuity(prior, later):
    """A negative-only data safeguard, not a corporate-action, halt or session certificate."""
    previous_market, previous = prior
    current_market, current = later
    if previous_market != current_market:
        return 'MARKET_CONTINUITY_UNVERIFIED'
    shares, new_shares = previous[6],current[6]
    if type(shares) is not int or shares<=0 or shares!=new_shares:
        return 'SHARE_BASE_CHANGED_OR_UNKNOWN'
    before, after, delta = previous[3],current[3],current[7]
    if not all(type(k) is int for k in (before,after,delta)) or min(before,after)<=0:
        return 'REFERENCE_PRICE_UNVERIFIED'
    if after-delta!=before:
        return 'REFERENCE_PRICE_DISCONTINUITY'
    return 'DAILY_ARITHMETIC_MATCH_ONLY'


def observed_resistance(level, band, bar, certified):
    """Only classify a known, valid historical resistance against a certified day high."""
    if (type(level) is not int or not isinstance(band, (list, tuple))
            or len(band) != 2 or type(band[1]) is not int or level <= band[1]):
        return 'NO_VERIFIED_TARGET'
    if not certified or bar is None:
        return 'TARGET_SESSION_UNVERIFIED'
    return ('DAILY_HIGH_AT_OR_ABOVE_TARGET_NOT_A_FILL' if bar[1]>=level
            else 'DAILY_HIGH_BELOW_TARGET')


def followup(spec, asof, policy, rows, origin_quotes=None, origin_scope=None):
    if not spec:
        return {'state':'AWAITING_OFFICIAL_NEXT_SESSION_AFTER_0800','rows':[]}
    p,sha,completed=spec
    next_day=policy['entry_session']
    p=Path(p)
    verified=verify_native_evidence(p,sha,next_day)
    with ZipFile(p) as z:
        market,days,_,_=native_input(z,next_day,completed)
        if len(days)<2 or days[-2:] != [asof,next_day]:
            raise ValueError('FOLLOWUP_SKIPPED_ENTRY_SESSION')
        later=quote_snapshot(z,next_day)
        prior=quote_snapshot(z,asof)
        origin_quotes=origin_quotes or {}
        origin_scope=origin_scope or {}
        out=[]
        certified = all(scope.get(key) is True for scope in (origin_scope,verified)
                        for key in ('regular_session_certified','corporate_actions_certified'))
        for r in rows:
            code=r['code']
            base={'code':code,'date':next_day,'role':r.get('observation_role','RESEARCH_ONLY'),'fill':None,
                  'sequence':None,'stop_evidence':'UNVERIFIED',
                  'r1_evidence':observed_resistance(r.get('r1'),r.get('band'),None,False),
                  'r2_evidence':observed_resistance(r.get('r2'),r.get('band'),None,False)}
            if code not in market or code not in later:
                out.append(base|{'state':'NO_VERIFIED_ROW'})
                continue
            anchor=origin_quotes.get(code)
            if not anchor or anchor!=prior.get(code) or anchor[0]!=later[code][0]:
                out.append(base|{'state':'PRIOR_BAR_OR_MARKET_CONTINUITY_UNVERIFIED'})
                continue
            continuity=observed_continuity(anchor,later[code])
            if continuity!='DAILY_ARITHMETIC_MATCH_ONLY':
                out.append(base|{'state':continuity})
                continue
            bar=later[code][1][:4]
            try:
                if not all(type(x) is int and x>0 for x in bar):
                    raise ValueError('INVALID_BAR')
                result=scoped_observation(bar,r['band'],r['stop'],certified)
            except (ValueError,TypeError):
                out.append(base|{'state':'NO_VALID_OHLC'})
                continue
            out.append(base|result|{'ohlc':bar,'scope_certified':certified,
                'opening_access':opening_access(bar,r['band'],r['stop']) if certified else None,
                'prior_bar_matched':True,'analytical_daily_only':not certified,
                'entry_executed':None,
                'r1_evidence':observed_resistance(r.get('r1'),r['band'],bar,certified),
                'r2_evidence':observed_resistance(r.get('r2'),r['band'],bar,certified)})
    return {'state':'READ_ONLY_PRICE_OBSERVATIONS_NOT_FILLS','rows':out}


def disposition(scan, original, assessed, buckets, blocked, raw, asof):
    selected={}
    for state, rows in buckets.items():
        for row in rows:
            if row['code'] in selected:
                raise ValueError('DUPLICATE_CANDIDATE_DISPOSITION')
            selected[row['code']] = state, row
    if not selected.keys() <= scan.keys() or not original.keys() <= assessed.keys():
        raise ValueError('INCOMPLETE_CANDIDATE_DISPOSITION')
    result=[]
    for code, issuer in sorted(scan.items()):
        a=assessed.get(code)
        state, chosen=selected.get(code,('REJECTED',a or {}))
        why=list(chosen.get('reasons') or [])
        if state=='REJECTED':
            if code not in raw:
                why.append('MARKET_PRICE_NOT_VERIFIED')
            if code in blocked:
                why.append('DUPLICATE_WITHIN_20_SESSIONS')
            if issuer.get('pharmaceutical_biotech_excluded') is not False or excluded_business(code,asof):
                why.append('PHARMA_BIO_OR_SCREEN_UNVERIFIED')
            if issuer.get('overheated') is not False:
                why.append('OVERHEAT_OR_UNVERIFIED')
            if not why and a and a['state']=='RESEARCH_TOP5_POOL':
                why.append('BELOW_SHARED_TOP5_CAP')
            if not why:
                why.extend(issuer.get('reasons') or ['NO_ELIGIBLE_INDEPENDENT_PLAN'])
        result.append({'code':code,'name':issuer['name'],'bucket':state,
                       'origin':'NEXTGEN' if code in original else 'INDEPENDENT',
                       'price_state':chosen.get('price_state'),'reasons':list(dict.fromkeys(why)),
                       'legacy_filter_reasons':chosen.get('legacy_filter_reasons',[]),
                       'trade_approved':False})
    return result


def eligible_independent_entries(plans, native_codes, blocked, seen, raw, scan, asof):
    """No technical prefix cap; never promote issuer clearance here."""
    for r in plans:
        code=r['code']
        if code in native_codes or code in blocked or code in seen or code not in raw or code not in scan:
            continue
        source=scan[code]
        if (source['pharmaceutical_biotech_excluded'] is not False or source['overheated'] is not False
                or excluded_business(code,asof) or r['trade_approved'] is not False):
            continue
        close=raw[code][1]
        lo,hi,stop,r1=(r[k] for k in ('entry_low','entry_high','structural_stop_close_rule','first_resistance'))
        state=proximity(close,lo,hi,stop,r1,source['metrics'].get('atr14'))
        if state in READY:
            seen.add(code)
            yield {'code':code,'name':source['name'],'route':r['independent_signal'],'price_state':state,
                'band':[lo,hi],'stop':stop,'r1':r1,'r2':None,'risk_pct':100*(hi-stop)/hi,'close':close,
                'growth':None,'sector_relationship':'UNVERIFIED','reasons':[],'trade_approved':False,
                'independent_local_review_id':r['unsent_local_review_id']}


def run(p,sha,asof,completed,listing=None,sector=None,follow=None,*,daily_context=None):
    proof=verify_native_evidence(p,sha,asof)
    with ZipFile(p) as z:
        raw,days,policy,quality=native_input(z,asof,completed)
        n=indexed(read(z,'candidate_decisions.json')['candidates'],'code')
        g=read(z,'entry_geometry_audit.json')
        duplicate=read(z,'duplicate_signal_audit.json')
        origin_quotes=quote_snapshot(z,asof) if follow else None
        scan={}
        for line in z.open('nextgen_full_market.jsonl'):
            r=json.loads(line)
            if r['asof']!=asof or r['code'] in scan:
                raise ValueError('INVALID_MARKET_SCAN_RECORD')
            scan[r['code']]=r
        if daily_context is not None:
            summary=read(z,'nextgen_execution.json')
            if (summary.get('asof')!=asof or summary.get('source_verification')!=quality
                    or summary.get('raw_market_symbols')!=len(raw)
                    or summary.get('valid_data_symbols')!=len(scan)
                    or summary.get('session_count')!=len(days)
                    or any(code not in raw or raw[code][0]!=row['market']
                           for code,row in scan.items())):
                raise ValueError('INCOMPLETE_DAILY_FULL_MARKET_SCAN')
    reviewed=practical(p,sha,asof,completed,listing,sector,use_research_minimal_risk=True)
    sectors={}
    if sector:
        with ZipFile(p) as z:
            _,sectors=market_bundle(z,*sector,asof,datetime.fromisoformat(completed))
    for row in reviewed['policy_eligible_pool']+reviewed['pending_core_review']:
        row['asof']=asof
        row['sector_relationship']=sector_relationship(sectors.get(row['code']),row['growth'],row['sector_evidence'])
    independent_trial=broad(asof,[(p,sha)],(p,sha),full=True)
    comparison=independent_trial['comparison']
    if comparison['status']!='VERIFIED_ARCHIVED_COMPARISON':
        raise ValueError('MISSING_INDEPENDENT_MARKET_COMPARISON')
    extra=[]
    route_counts=Counter()
    observed_routes=Counter()
    for code,r in scan.items():
        if code in n or code in duplicate['blocked_codes'] or code not in raw:
            continue
        found,routes=choose_archived_route(code,r,days,g['source_id'],raw[code])
        observed_routes.update(routes)
        if found is not None:
            if found.get('archived_route_fallback'):
                found['entry_valid_until']=policy['entry_valid_until']
            extra.append(found)
            if found['price_state'] in READY:
                route_counts[found['route']]+=1
    # Existing autonomous pattern routes remain independent of the finance cohort.
    # Their separate support geometry may not override a conflicting archived plan.
    seen={r['code'] for r in extra}
    for row in eligible_independent_entries(independent_trial['research_entry_plans'],n,
            set(duplicate['blocked_codes']),seen,raw,scan,asof):
        extra.append(row)
        route_counts[row['route']]+=1
    for r in independent_trial['research_watch_only']:
        code=r['code']
        if code in n or code in seen or code in duplicate['blocked_codes'] or code not in scan:
            continue
        source=scan[code]
        if source['overheated'] is False and source['pharmaceutical_biotech_excluded'] is False and not excluded_business(code,asof):
            extra.append({'code':code,'name':source['name'],'route':'EARLY_STRUCTURE_OBSERVATION',
                'price_state':'NO_ENTRY_BAND','band':[None,None],'stop':None,'r1':None,'r2':None,
                'growth':None,'sector_relationship':'UNVERIFIED','reasons':['NO_VALID_ENTRY_BAND'],
                'trade_approved':False})
            seen.add(code)
    for row in extra:
        if row.get('price_state') in READY:
            row.setdefault('entry_valid_until',policy['entry_valid_until'])
    if daily_context is not None:
        peer_context={}
        if sector:
            codes={r['code'] for r in reviewed['rows']+extra}
            with ZipFile(p) as z:
                market_bundle(z,*sector,asof,datetime.fromisoformat(completed),
                              peer_context=peer_context,peer_codes=codes)
        for row in reviewed['rows']+extra:
            row['sector_peer_quality']=peer_context.get(row['code'],{'coverage':'UNVERIFIED_OR_INSUFFICIENT',
                             'windows':{},'turnover_is_net_flow':False,'extra_score':0})
        daily_context.update(raw=raw,scan=scan,native_rows=reviewed['rows'],independent_rows=extra,
                            blocked=set(duplicate['blocked_codes']),expiry=policy['entry_valid_until'],
                            proof=proof,days=days)
    verified=proof['corporate_actions_certified'] and proof['regular_session_certified']
    top,watch,review=build_buckets(reviewed,extra,verified)
    watch.sort(key=lambda r:(r['price_state'] not in READY,-(r.get('avg_turnover_krw') or 0),r['code']))
    reason=Counter(reason for r in extra for reason in r['reasons'])
    assess=indexed(reviewed['rows'],'code')
    trace=disposition(scan,n,assess,{'TOP':top,'WATCH':watch,'REVIEW':review},
                      set(duplicate['blocked_codes']),raw,asof)
    trace_counts=Counter(row['bucket'] for row in trace)
    rubric=score_shadow(reviewed['rows'],n,scan,{code:row['sector_evidence'] for code,row in assess.items()})

    return {'asof':asof,'source_sha256':sha,'phase':'OFFLINE_RESEARCH_ONLY','market_raw_rows':len(raw),
        'market_scanned':len(scan),'fi_cohort':len(n),'outside_financial_cohort':len(scan)-len(n),
        'native_top5':reviewed['old_delivered_top5'],'native_cash':read_status(p),
        'disposition_counts':dict(trace_counts),'candidate_disposition':trace,'research_score_comparison':rubric,

        'top':top,'watch':watch,'review':review,'full_market_route_counts':dict(route_counts),
        # Observed routes come from sets. Hash-seed order must not alter report receipts.
        'observed_route_tallies_non_additive':dict(sorted(observed_routes.items())),
        'full_market_exclusion_counts':dict(reason),
        'independent_signal_intersections':comparison['new_names_at_signal_intersection'],
        'independent_geometry_failures':comparison['blocked_at_geometry'],
        'independent_discovery_audit':independent_trial.get('opportunity_gate_audit',{}),
        'first_pullback_research_only':independent_trial.get('first_pullback_research_only',{}),
        'independent_issuer_queue':{'searched_count':len(independent_trial['research_entry_plans']),
            'local_request_count':len(independent_trial.get('local_issuer_evidence_queue',[])),
            'approval_supported':False,'provider_submission_enabled':False},
        'data_scope':{'price_archive':'EXACT_OFFICIAL_DAILY',
            'regular_session_certified':proof['regular_session_certified'],
            'corporate_actions_certified':proof['corporate_actions_certified'],
            'complete_dated_restriction_snapshot':listing is not None and raw.keys() <= listing.keys(),
            'verified_sector_bundle_loaded':sector is not None},
        'decision':'RESEARCH_TOP' if top else 'REVIEW_DATA_PENDING' if review else 'CASH_NO_ELIGIBLE',
        'followup':followup(follow,asof,policy,observation_rows(n,top,review,watch),origin_quotes,proof),
        'trade_approved':False,'live_delivery':False}


def observation_rows(native,top,review,watch=()):
    output={}
    for code,r in native.items():
        lo,hi,stop=(r.get(k) for k in ('entry_low','entry_high','stop_ref'))
        if (r.get('top5') is True and all(type(x) is int for x in (lo,hi,stop))
                and 0<stop<lo<=hi and 20*(hi-stop)<=hi):
            output[code]={'code':code,'band':[lo,hi],'stop':stop,'observation_role':'ARCHIVED_NATIVE_TOP5'}
    for rows,role in ((top,'RESEARCH_TOP'),(review,'RESEARCH_REVIEW'),(watch,'RESEARCH_WATCH_ONLY')):
        for r in rows:
            band=r.get('band')
            if not isinstance(band,(list,tuple)) or len(band)!=2 or r['code'] in output:
                continue
            lo,hi=band
            stop=r.get('stop')
            if (not all(type(x) is int for x in (lo,hi,stop))
                    or not 0<stop<lo<=hi or 20*(hi-stop)>hi):
                continue
            output[r['code']]=r|{'observation_role':role}
    return list(output.values())


def read_status(p):
    with ZipFile(p) as z:
        return read(z,'financial_selection_research.json')['operational_status']


def mobile_state(row, bucket):
    label={
        'ENTRY_READY':'기준일 종가가 범위 안',
        'NEAR_ENTRY':'기준일 종가가 범위 근처',
        'TOO_FAR_ABOVE_BAND':'기준일 종가가 범위보다 높음',
        'NO_ENTRY_BAND':'확정 범위 없음',
    }.get(row.get('price_state'),'가격 상태 확인 대기')
    close=row.get('close')
    band=row.get('band') or ()
    if type(close) is int and len(band)==2 and all(type(x) is int for x in band):
        lo,hi=band
        distance=(f"상단보다 {close-hi:,}원 높음" if close>hi else
                  f"하단보다 {lo-close:,}원 낮음" if close<lo else '범위 안')
        label=f"기준일 종가 {close:,}원 · {distance}"
    expiry=row.get('entry_valid_until')
    if isinstance(expiry,str) and (bucket!='WATCH' or 'research_score' in row):
        dt=datetime.fromisoformat(expiry)
        if dt.utcoffset() is None:
            raise ValueError('UNZONED_RESEARCH_ENTRY_EXPIRY')
        label+=dt.astimezone(KST).strftime(' · 당시 관찰 기한 %m/%d %H:%M KST')
    if 'EXPIRED_SIGNAL' in row.get('reasons',[]):
        label+=' · 매수계획 만료'
    return label


def mobile(r):
    esc=lambda x:escape(str(x))
    rubric=r.get('research_score_comparison',{})
    rubric_rows={x['code']:x for g in rubric.get('groups',[]) for x in g['rows']}
    def rows(xs,bucket):
        out=''
        for x in xs:
            band=x.get('band') or []
            money=lambda value: f"{value:,}원" if type(value) is int and value>0 else '미확인'
            price=(f"{band[0]:,}~{band[1]:,}원 · 구조손절 {money(x.get('stop'))} · R1 {money(x.get('r1'))}"
                   if len(band)==2 and all(type(v) is int and v>0 for v in band) else '확정 매수범위 없음')
            if x.get('r2'):
                price+=f" · R2 {x['r2']:,}원"
            else:
                price+=" · R2 미확인"
            if x.get('risk_pct') is not None:
                price+=f" · 계획 위험 {x['risk_pct']:.2f}%"
            g=x.get('growth')
            growth='비교 가능한 분기 성장 수치 미표시'
            if g:
                op=(f"영업이익 {g['op_yoy_pct']:+.1f}%" if g['op_yoy_pct'] is not None else
                    '영업이익 흑자 전환' if g.get('state')=='TURNAROUND_REPORTED' else '영업이익 증가율 비교 불가')
                growth=(f"매출 {g['sales_yoy_pct']:+.2f}% · {op} · "
                        f"영업이익률 {g['margin_pct']:.1f}% ({g['margin_yoy_pp']:+.1f}%p)")
            score=(f" · 기존 연구점수 {x['score']:.1f}" if type(x.get('score')) in (int,float)
                   and isfinite(x['score']) else '')
            reasons=' · '.join(KOREAN_REASONS.get(code,code) for code in x['reasons'])
            legacy=' · '.join(KOREAN_REASONS.get(code,code) for code in x.get('legacy_filter_reasons',[]))
            if legacy:
                reasons+=' · 기존 기준: '+legacy
            if x.get('gap_above_pct') is not None and x.get('gap_atr') is not None and x['gap_above_pct']>0:
                price+=f" · 상단 거리 {x['gap_above_pct']:.2f}% / {x['gap_atr']:.2f} ATR" 
            sector={'DIRECT_EARNINGS_EVIDENCE':'직접 수혜 근거 · 사업부 이익과 시장 근거 확인',
                    'BUSINESS_RELATED':'실제 사업 연관 · 직접 수혜 가점 없음',
                    'THEME_ONLY':'테마만 확인 · 가점 없음',
                    'UNVERIFIED':'미확인 · 가점 없음'}[x['sector_relationship']]
            if bucket in ('WATCH','REVIEW') and len(band)==2 and all(band):
                price='이전 구조 참고(매수 미승인) · '+price
            tag=x.get('tier') or bucket
            shadow=rubric_rows.get(x['code'])
            rubric_note=(f"<br>시험 배점 {shadow['observed_points']:.1f}/{shadow['observed_weight']}점"
                          + (f" · 같은 근거를 가진 종목 중 {shadow['shadow_rank_same_group']}위"
                            if shadow['shadow_rank_same_group'] is not None else " · 비교 상대 없음")
                         if shadow else '')

            daily_score=x.get('research_score')
            if daily_score:
                rubric_note=(f"<br>확인된 근거 점수 {daily_score['observed_points']:.1f}/{daily_score['observed_weight']}"
                             " · 검증되지 않은 항목은 제외")
                score=''

            weekly_note=''
            diagnostics=x.get('weekly_context')
            quality=x.get('entry_quality')
            if diagnostics and quality:
                trend={'FALLING':'하락','RISING':'상승','MIXED':'혼재','UNKNOWN':'미확인'}
                mode={'A_WEEKLY_TREND_ALIGNED':'상승 추세 지속형 · 주봉 방향 일치',
                      'B_WEEKLY_REPAIR_CANDIDATE_PENDING_DATED_CONFIRMATION':'추세 전환 관찰 · 저점 상승',
                      'B_WEEKLY_REPAIR_VERIFIED':'추세 전환형 · 거래대금과 지지 확인',
                      'WEEKLY_TREND_UNCONFIRMED':'추세 확인 대기',
                      'WEEKLY_TREND_NOT_ALIGNED':'현재 주봉 추세와 불일치'}
                notes=[mode.get(quality.get('trend_type'),'추세 확인 대기'),
                       f"완결 주봉 {diagnostics.get('usable_contiguous_weeks',0)}개 · 단기 {trend.get(diagnostics.get('short_weekly_trend'),'미확인')} · 장기 {trend.get(diagnostics.get('long_weekly_trend'),'미확인')}"]
                for j in (1,2):
                    rr=quality.get(f'r{j}_reward_risk')
                    upside=quality.get(f'r{j}_upside_pct')
                    if rr is not None:
                        notes.append(f"R{j} 손익비 {rr:.2f}배"+(f" · 상단 대비 여력 {upside:.2f}%" if upside is not None else ''))
                weekly_r=quality.get('nearer_weekly_resistance')
                if type(weekly_r) is int:
                    notes.append(f"확인된 주봉 상단 저항 {weekly_r:,}원")
                peers=(x.get('sector_peer_quality',{}).get('windows') or {}).get('5',{})
                def unit(key,suffix):
                    v=peers.get(key)
                    return f"{v:+.2f}{suffix}" if type(v) in (int,float) else '미확인'
                if peers:
                    notes.append("5일 업종 RS "+unit('sector_vs_market_mean_daily_pp','%p')
                                 +" · 종목의 업종 대비 RS "+unit('issuer_vs_same_industry_mean_daily_pp','%p')
                                 +" · 업종 거래대금 비중 변화 "+unit('sector_turnover_share_change_pp','%p')
                                 +" · 종목 평균 거래대금 변화 "+unit('issuer_avg_turnover_change_pct','%'))
                weekly_note='<br>'+'<br>'.join(esc(k) for k in notes)

            product=r.get('issuer_product_sales_context',{}).get(x['code'])
            product_note=(
                f"<br>실제 사업·매출: {esc(product['product'])} {product['reported_product_sales_share_pct']:.1f}%"
                f" ({esc(product['period_start'])}~{esc(product['period_end'])} 누적)"
                f" · <a href=\"{esc(product['source'])}\">DART 공시</a>"
                + "<br>품목 이익·주도 섹터 수혜 확인 아님 · 점수 미반영"
                if product else '')
            out+=(f"<article><b>{esc(x['name'])} {esc(x['code'])}</b><p>{esc(tag)} · "
                  f"{esc(ROUTE_KO.get(x.get('route'),x.get('route') or '기존 구조'))} · 매수 미승인<br>"
                  f"{esc(mobile_state(x,bucket))}<br>{esc(price)}<br>"
                  f"{esc(growth+score)}{rubric_note}{product_note}{weekly_note}<br>주도 섹터: {sector}</p><small>{esc(reasons)}</small></article>")
        return out or '<p>해당 종목 없음</p>'
    status={'REVIEW_DATA_PENDING':'필수 자료 확인 대기',
            'RESEARCH_TOP':'연구 TOP 확인 · 실제 매수 승인 아님',
            'CASH_NO_ELIGIBLE':'적격 없음 · CASH'}[r['decision']]
    follow_rows=r['followup']['rows']
    if r['followup']['state']=='AWAITING_OFFICIAL_NEXT_SESSION_AFTER_0800':
        follow='다음 거래일 오전 공식 자료 대기'
    elif not any(x.get('scope_certified') is True for x in follow_rows):
        follow='후속 가격 판정 보류 · 검증된 관측 없음'
    else:
        follow='후속 일봉 관측 · 체결 미확인'
    obs_labels={
        'BAND_NOT_REACHED_PASS':'매수범위 미도달 · PASS',
        'BAND_NOT_REACHED_AND_CLOSE_BELOW_STOP':'범위 미도달 · 종가가 손절 기준 이하',
        'BAND_EDGE_ONLY_NOT_A_FILL':'기존 기록: 범위 경계 가격 · 체결 미확인',
        'RECORDED_IN_BAND_PRICE_NOT_A_FILL':'일봉 4개 가격 중 범위 안 가격 있음 · 체결 미확인',
        'RECORDED_BAND_EDGE_PRICE_NOT_A_FILL':'일봉 4개 가격 중 범위 경계 가격 있음 · 체결 미확인',
        'DAILY_PRICE_SCOPE_UNVERIFIED':'정규장·권리변동 범위 미인증 · 도달 판정 보류',
        'RANGE_OVERLAPS_BAND_NOT_A_FILL':'일봉과 범위 겹침 · 체결 미확인',
        # Read old receipts without interpreting their ambiguous stop classification.
        'TOUCH_AND_STOP_IN_SAME_BAR_SEQUENCE_UNKNOWN':'범위·손절 기준 가격 동시 포함 · 종가 판정 별도 확인',
        'BAND_TOUCHED_AND_CLOSE_AT_OR_BELOW_STOP_NOT_A_FILL':'기존 일봉상 범위 겹침 · 종가가 손절 기준 이하 · 체결·순서 미확인',
        'BAND_TOUCHED_INTRADAY_STOP_LEVEL_ONLY_NOT_A_FILL':'기존 일봉상 범위 겹침 · 장중 최저가가 손절 기준 이하 · 종가 손절 미충족',
        'PRIOR_BAR_OR_MARKET_CONTINUITY_UNVERIFIED':'기준일 가격 원본 또는 시장 일치 미확인',
        'SHARE_BASE_CHANGED_OR_UNKNOWN':'상장주식수 변화 또는 미확인 · 가격 비교 보류',
        'MARKET_CONTINUITY_UNVERIFIED':'시장 연결 미확인 · 가격 비교 보류',
        'REFERENCE_PRICE_UNVERIFIED':'전일 대비 기준가 미확인 · 가격 비교 보류',
        'REFERENCE_PRICE_DISCONTINUITY':'공시 시세의 대비 기준과 이전 종가 불일치 · 가격 비교 보류',
        'NO_VERIFIED_ROW':'정확한 날짜 종목 자료 미확인',
        'NO_VALID_OHLC':'유효한 일봉 확인 불가',
    }
    stop_labels={
        'CLOSE_AT_OR_BELOW_STOP':'종가가 구조손절 기준 이하 · 진입·손절 순서 미확인',
        'INTRADAY_STOP_LEVEL_ONLY':'장중 최저가가 구조손절 기준 이하 · 종가 손절 미충족',
        'STOP_LEVEL_NOT_OBSERVED':'구조손절 기준 미도달',
    }
    opening_labels={
        'OPEN_AT_OR_BELOW_STOP_DO_NOT_ENTER':'시가가 구조손절가 이하 · 진입 배제',
        'OPEN_BELOW_BAND_NEEDS_RECONFIRMATION':'시가가 범위 아래 · 구조 재확인 필요',
        'OPEN_ABOVE_BAND_NO_CHASE':'시가가 범위 위 · 추격 금지',
        'OPEN_WITHIN_BAND_NOT_A_FILL':'시가가 범위 안 · 체결 미확인',
    }
    target_labels={
        'DAILY_HIGH_AT_OR_ABOVE_TARGET_NOT_A_FILL':'고가가 저항가 이상 · 체결·순서 미확인',
        'DAILY_HIGH_BELOW_TARGET':'고가가 저항가 미만',
        'NO_VERIFIED_TARGET':'유효한 저항가 미확인',
        'TARGET_SESSION_UNVERIFIED':'자료 검증 대기',
    }
    def target_notes(row):
        if row.get('scope_certified') is not True:
            return ''
        return ''.join(
            f" · R{j} {esc(target_labels[row[key]])}"
            for j in (1,2) if (key:=f'r{j}_evidence') in row and row[key] in target_labels
        )
    obs=''.join(f"<p>{esc(x['code'])} · {esc(obs_labels[x['state']])}"
                + (f" · {esc(stop_labels[x['stop_evidence']])}" if x.get('stop_evidence') in stop_labels else '')
                + (' · WATCH 관찰만' if x.get('role')=='RESEARCH_WATCH_ONLY' else '')
                + (f" · {esc(opening_labels[x['opening_access']])}" if x.get('opening_access') in opening_labels else '')
                + target_notes(x)
                + ('' if x.get('scope_certified') is True or x['state']=='DAILY_PRICE_SCOPE_UNVERIFIED'
                   else ' · 정규장·권리변동 범위 미인증') + '</p>'
                for x in follow_rows)
    rejected=[x for x in r.get('candidate_disposition',[]) if x['bucket']=='REJECTED' and x['origin']=='NEXTGEN']
    reject_text=''.join(f"<p>{esc(x['name'])} {esc(x['code'])}: "
                        +esc(' · '.join(KOREAN_REASONS.get(c,c) for c in x['reasons']))+'</p>' for x in rejected)
    omitted=(f"<section><details><summary>기존 심사 후보 중 미선정 {len(rejected)}종목</summary>{reject_text}</details></section>"
             if rejected else '')
    rubric_footer=("<p>시험 배점은 확인된 항목만의 점수이며 서로 같은 근거가 있는 종목끼리만 비교했습니다. "
                   "기존 TOP 선정·검토에는 적용하지 않았습니다.</p>" if rubric else '')
    return ('''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ULTIMATE 현실화 연구판</title><style>body{font:16px system-ui;background:#f1f5f9;color:#14253a;margin:0}main{max-width:650px;margin:auto;padding:16px}h1{font-size:24px}h2{font-size:19px}section,article{background:#fff;border-radius:12px;padding:12px;margin:8px 0}article{border:1px solid #e2e8f0}p{line-height:1.5;margin:6px 0}small{color:#853211}</style><main>'''
            f"<h1>강현AI PRO · ULTIMATE 최종 연구판</h1><p>{day(r['asof']).isoformat()} 종가 · {status}</p>"
            f"<section><p>양 시장 원본 {r['market_raw_rows']:,}행 · 전시장 판정 {r['market_scanned']:,}종목.</p>"
            f"<p>기존 TOP5 {r['native_top5']} · 연구 TOP {len(r['top'])} · REVIEW {len(r['review'])} · WATCH {len(r['watch'])}.</p>"
            "<p>추격·분할매수·물타기 금지. 원래 범위 미도달 PASS. 거래대금은 실제 순매수가 아닙니다.</p>"
            f"<p>후속 가격: {follow}.</p>{obs}{rubric_footer}</section>"
            f"<section><h2>TOP A · 범위 안</h2>{rows([x for x in r['top'] if x['tier']=='TOP A'],'TOP A')}</section>"
            f"<section><h2>TOP B · 범위 접근</h2>{rows([x for x in r['top'] if x['tier']=='TOP B'],'TOP B')}</section>"
            f"<section><h2>REVIEW · 필수 근거 보류</h2>{rows(r['review'],'REVIEW')}</section>"
            f"<section><h2>WATCH · 추가 관찰</h2>{rows(r['watch'][:6],'WATCH')}"
            + (f"<details><summary>나머지 {len(r['watch'])-6}종목 보기</summary>{rows(r['watch'][6:],'WATCH')}</details>"
               if len(r['watch'])>6 else '') + "</section>" + omitted + "</main></html>")


KOREAN_REASONS={
    'NO_CONFIRMED_ENTRY_BAND':'확인된 매수구간 없음',
    'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE':'기존 매수구조 불일치 또는 유효성 미확인',
    'MARKET_OR_DUPLICATE_SCOPE_UNVERIFIED':'정규장·권리변동·20거래일 중복 근거 중 일부 미확인',
    'DATED_KRX_LISTING_RESTRICTIONS_UNVERIFIED':'기준일 거래정지·관리종목 등 공식 거래 제한 미확인',
    'WORK_CORE_ISSUER_RISK_EVIDENCE_UNVERIFIED':'WORK의 종목·거래일·매수계획에 연동된 핵심 위험 증빙 미확인',
    'EXPIRED_SIGNAL':'유효기간 종료 · 이전 매수계획 사용 금지',
    'DELISTING_RISK_UNVERIFIED':'공식 상장폐지 위험 미확인',
    'OFFICIAL_DELISTING_RISK':'공식 상장폐지 위험 확인',
    'CAPITAL_IMPAIRMENT_UNVERIFIED':'심각한 자본잠식 여부 미확인',
    'AUDIT_OPINION_UNVERIFIED':'감사의견 유효 근거 미확인',
    'GOING_CONCERN_UNVERIFIED':'중대한 계속기업 위험 여부 미확인',
    'INSOLVENCY_UNVERIFIED':'중대한 지급불능 위험 여부 미확인',
    'STOP_RISK_ABOVE_5PCT':'매수상단에서 구조손절 위험 5% 초과',
    'BELOW_SHARED_TOP5_CAP':'적격 후보이나 통합 순위 5개 한도 밖',

    'LEGACY_FILTER_OBSERVATION_ONLY':'기존 조건 미충족으로 관찰 전용 · TOP 승격 금지',
    'CLOSE_GE_MA20':'종가가 20일선 아래',
    'MA20_DISTANCE_MINUS1_TO8PCT':'20일선 이격 허용범위 벗어남',
    'OBSERVATION_ONLY_IN_ARCHIVE':'기존 원본에서도 관찰 전용', 'BELOW_EXISTING_20D_LIQUIDITY_FLOOR':'기존 20일 거래대금 기준 미달',
    'NO_INDEPENDENT_MARKET_OR_VOLUME_SUPPORT':'상대강도·거래량 근거 부족', 'TOO_FAR_ABOVE_BAND':'매수상단과 거리 초과',
    'KRX_RESTRICTION_STATUS_UNVERIFIED':'기준일 거래 제한 미확인','KRX_CORPORATE_ACTIONS_UNVERIFIED':'정규장 분리 또는 권리변동 미확인',
    'INDEPENDENT_ISSUER_FINANCIAL_DOSSIER_MISSING':'독립 기업 심사 미확인',
    'DATED_KRX_RESTRICTIONS_OR_ACTIONS_MISSING':'기준일 거래 제한·권리변동 미확인','NO_VALID_ENTRY_BAND':'타점 미형성',
}


def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--native',nargs=2,required=True)
    a.add_argument('--asof',required=True)
    a.add_argument('--completed-at',required=True)
    a.add_argument('--listing',nargs=2)
    a.add_argument('--sector',nargs=2)
    a.add_argument('--pump-dart',nargs=2,type=Path,metavar=('MAIN_HTML','PRODUCT_SECTION_HTML'))
    a.add_argument('--follow',nargs=3)
    a.add_argument('--out',type=Path,required=True)
    a.add_argument('--mobile',type=Path)
    x=a.parse_args()
    p,sha=Path(x.native[0]),x.native[1]
    listing=listing_evidence(Path(x.listing[0]),x.listing[1],x.asof) if x.listing else None
    sector=(Path(x.sector[0]),x.sector[1]) if x.sector else None
    try:
        r=run(p,sha,x.asof,x.completed_at,listing,sector,x.follow)
        if x.pump_dart:
            r=attach_pump_business(r,*x.pump_dart)
    except (ValueError, OSError, KeyError) as err:
        with x.out.open('x',encoding='utf-8') as f:
            json.dump({'asof':x.asof,'decision':'SOURCE_OR_EVIDENCE_BLOCKED_NOT_CASH',
                       'error_type':type(err).__name__,'trade_approved':False},f)
        raise
    with x.out.open('x',encoding='utf-8') as f:
        json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    if x.mobile:
        with x.mobile.open('x',encoding='utf-8') as f:
            f.write(mobile(r))


if __name__=='__main__':
    main()
