#!/usr/bin/env python3
"""Shadow candidate selection and support-based entry geometry on pinned NEXTGEN data."""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

from attention_context import indexed, metrics_for_date
from bos_support import verify_p5_bos
from compressed_reversal import ROUTE as REPAIR_ROUTE, setup as compressed_setup
from direction_context import benchmark_window
from emerging_price import first_recovery, rank_transitions
from pivot_timing_audit import audit_band, safe_integer, checked_pivots, resolve_support
from research_replay import native_status
from research_rank import prioritize
from rising_shelf import ROUTE as SHELF_ROUTE, observe as shelf_observe
from retained_turnover import RETENTION_SESSIONS, retained_observation, sequential_route
from scanner import CODE, comparable, digest_check, load_archives, valid_day
from share_dispersion import displacement
from staged_attention import observe as observe_stages
from ultimate_frozen_cohort import attach as merge_frozen_cohort
from ultimate_first_pullback import scan_research as first_pullback_scan
from turnover_price_lead import (ROUTE as PAID_PRICE_ROUTE, observed_averages,
                                 selection_evidence as paid_price_evidence)

SCHEMA='NEXTGEN_COMBINED_DISCOVERY_RESEARCH_V1'
EARLY_STAGES={'EARLY_TURNOVER_AFTER_COMPRESSION','WAITING_FOR_PRICE_CONFIRMATION',
               'PRICE_FOLLOWTHROUGH_OBSERVED'}
ATTENTION={'OBSERVED_ATTENTION_PICKUP','OBSERVED_LEADER_SHARE_PICKUP'}
INVALID_PLAN={'SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER','PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER'}


def staged_followthrough(staged):
    """A sequenced route requires distinct, already-observed dated milestones."""
    if not staged or staged.get('stage')!='PRICE_FOLLOWTHROUGH_OBSERVED':
        return False
    times=tuple(staged.get(k) for k in (
        'setup_observed','turnover_observed','followthrough_observed','known_asof'))
    return (all(isinstance(d,str) and valid_day(d) for d in times)
            and times[0]<times[1]<times[2]<=times[3])


def component(att, strength, staged, rank=None):
    if (att.get('data')!='OBSERVED' or att.get('flag')=='PRICE_ALREADY_EXPANDED'
            or att['prior20_median_daily_turnover_krw']<2_000_000_000
            or strength is None):
        return None
    if staged and staged['stage'] in ('ADVANCE_ALREADY_EXTENDED','COMPRESSED_SETUP_LOST'):
        return None
    timing=staged_followthrough(staged)
    share=att.get('flag') in ATTENTION
    if strength['positive_and_top_quartile']:
        if timing:
            return 'SEQUENCED_TURNOVER_AND_PRICE_STRENGTH'
        if share:
            return 'MARKET_SHARE_PICKUP_AND_PRICE_STRENGTH'
    elif (timing or share) and rank and rank['transition_pass']:
        return 'EMERGING_RELATIVE_RANK_AFTER_TURNOVER'
    return None


def checked_plan(r, days, bars, close):
    """Respect existing fixed geometry when it exists; never recut an archived plan."""
    p=r.get('representative_plan') or {}
    if p.get('valid') is not True or p.get('reasons'):
        return None
    if p.get('trigger_date') not in days[-5:] or p.get('signal_not_backdated') is not True:
        return None
    try:
        g=p['geometry']
        o=p['original_plan']
        if g.get('valid') is not True or o['code']!=r['code'] or o['first_selected_date']!=days[-1]:
            return None
        band=audit_band(g['entry_low'],g['entry_high'],g['stop'])
        r1=safe_integer(o['initial_r1'])
        if (g['entry_low'],g['entry_high'],g['stop'])!=tuple(o[k] for k in (
                'initial_entry_low','initial_entry_high','initial_structural_stop')):
            return None
        if (o.get('signal_observed_date')!=p.get('trigger_date') or
                p.get('trigger')!=days.index(p['trigger_date']) or
                p.get('signal_use_session_index')!=p['trigger']+1):
            return None
        enriched=checked_pivots(r['structure']['pivots'],days,days)
        source = o['initial_support'].get('source_ids')
        if (p.get('pattern') == 'P5' and isinstance(source,list) and len(source)==1
                and isinstance(source[0],str) and source[0].startswith('BOS_UP:')):
            known=verify_p5_bos(r,p,days,bars,enriched)
        else:
            known,_=resolve_support(o['initial_support'],enriched,days)
        if known>p['trigger'] or o['initial_support']!=p.get('support'):
            return None
        window=[bars.get((d,r['code'])) for d in days[known:]]
        if not window or None in window or any(not comparable(a,b) for a,b in zip(window,window[1:])):
            return None
    except (ValueError,KeyError,TypeError,IndexError,AttributeError):
        return None
    if p.get('state') not in ('ENTRY_READY','NEAR_ENTRY'):
        return None
    if p['signal_use_session_index']>=len(days):
        return None
    return finish_band(band,r1,close,'EXISTING_NATIVE_GEOMETRY',
                       days[p['signal_use_session_index']],days[-1])


def safe_pivot(p, kind, days, code, bars):
    try:
        i=p['center']
        k=p['confirmed']
        u=p['available_from']
        if not all(type(x) is int for x in (i,k,u)) or not 0<=i<k<u<len(days):
            return None
        if p['kind']!=kind or (p['occurred_date'],p['confirmed_date'],p['usable_date'])!=(days[i],days[k],days[u]):
            return None
        q=bars.get((days[i],code))
        value=safe_integer(p['price'])
        if q is None or (q.l if kind=='L' else q.h)!=value:
            return None
    except (ValueError,KeyError,TypeError):
        return None
    return i,u,value


def higher_low_band(r,days,bars,close):
    """Build a separate research band from confirmed higher-low and actual quoted prices."""
    code=r['code']
    latest=(r.get('structure') or {}).get('latest') or {}
    p=r.get('representative_plan') or {}
    if latest.get('direction')!='UPTREND' or latest.get('protected_low_active') is not True:
        return None
    if INVALID_PLAN.intersection((r.get('reasons') or [])+(p.get('reasons') or [])):
        return None
    # Only an active support zone tied to a real low pivot is usable.
    zones=[z for z in r.get('confirmed_support_candidates',[]) if
           z.get('active') is True and type(z.get('known')) is int and z['known']<=len(days)-1]
    pivots=(r.get('structure') or {}).get('pivots',[])
    lows=sorted((q[0],q[1],q[2],p['id']) for p in pivots
                if (q:=safe_pivot(p,'L',days,code,bars)))
    if len(lows)<2:
        return None
    first,last=lows[-2:]
    if first[0]==last[0]:
        lows=[p for p in lows if p[0]<last[0]]
        if not lows:
            return None
        first=lows[-1]
    center,available,stop,pivot_id=last
    if (stop<=first[2] or len(days)-1-available>5 or close<=stop or
            latest.get('protected_low') is None or stop<latest['protected_low']):
        return None
    linked=[z for z in zones if pivot_id in z.get('source_ids',[]) and z['low']<=stop<=z['high']]
    if not linked:
        return None
    cap=min(z['high'] for z in linked)
    recent=[bars.get((d,code)) for d in days[center:]]
    if None in recent or any(not comparable(a,b) for a,b in zip(recent,recent[1:])):
        return None
    if any(q.c<=stop for q in recent[1:]):
        return None
    # Only previously observed quoted prices, from a shallow pullback above the fixed stop.
    quotes={x for q in recent[1:] for x in (q.l,q.c) if stop<x<=cap and 100*(x-stop)<=5*x}
    if not quotes:
        return None
    lo,hi=min(quotes),max(quotes)
    highs=[q[2] for p in pivots if (q:=safe_pivot(p,'H',days,code,bars)) and q[2]>hi]
    if not highs:
        return None
    return finish_band(audit_band(lo,hi,stop),min(highs),close,'NEW_CONFIRMED_HIGHER_LOW_GEOMETRY',days[available],days[-1])


def defended_retest_band(r,days,bars,close):
    """Use a previously confirmed active zone; freeze its floor before retest.

    Before major trend confirmation require native verified origin and a
    confirmed internal higher low, without upgrading the native trend state."""
    if len(days)<10:
        return None
    code=r['code']
    structure=r.get('structure') or {}
    latest=structure.get('latest') or {}
    mature=latest.get('direction')=='UPTREND' and latest.get('protected_low_active') is True
    early=(latest.get('direction')=='UP_CANDIDATE' and latest.get('origin_verified') is True
           and latest.get('internal_direction')=='UP' and latest.get('degree_conflict') is False
           and latest.get('future_pivots_used') is False)
    if not (mature or early):
        return None
    previous=r.get('representative_plan') or {}
    if previous.get('valid') is True or INVALID_PLAN.intersection(
            (r.get('reasons') or [])+(previous.get('reasons') or [])):
        return None
    pivots=structure.get('pivots',[])
    by_low={p['id']:value for p in pivots if (value:=safe_pivot(p,'L',days,code,bars))}
    internal={p['id'] for p in pivots if p.get('degree')=='INTERNAL' and p['id'] in by_low}
    highs=[value[2] for p in pivots if (value:=safe_pivot(p,'H',days,code,bars))]
    supported=[]
    for zone in r.get('confirmed_support_candidates',[]):
        known=zone.get('known')
        if (zone.get('active') is not True or type(known) is not int or
                not len(days)-9<=known<len(days)-2):
            continue
        lows=[by_low[i] for i in zone.get('source_ids',[]) if i in by_low and by_low[i][1]-1<=known]
        if not lows:
            continue
        pivot=max(lows,key=lambda x:(x[0],x[1]))
        stop=pivot[2]
        if mature:
            protected=latest.get('protected_low')
            if protected is None or protected>stop:
                continue
        else:
            internal_before=sorted((by_low[i] for i in internal
                                    if by_low[i][0]<pivot[0] and by_low[i][1]<=pivot[1]),reverse=True)
            if (not internal_before or stop<=internal_before[0][2] or not
                    any(by_low[i]==pivot for i in internal.intersection(zone.get('source_ids',[])))):
                continue
        if not (stop<close and zone['low']<=stop<=zone['high']):
            continue
        # A zone confirmed today cannot justify a retest observed today.
        available=max(pivot[1],known+1)
        series=[bars.get((d,code)) for d in days[available:]]
        if (len(series)<2 or None in series or
                any(not comparable(a,b) for a,b in zip(series,series[1:]))):
            continue
        if any(b.l<=stop for b in series):
            continue
        touched=[j for j,b in enumerate(series[:-1]) if stop<b.l<=zone['high'] and b.h>=zone['low']]
        if touched!=[len(series)-2]:
            continue
        retest,today=series[-2:]
        if (today.c!=close or not today.c>max(retest.c,retest.o) or
                today.l<retest.l or retest.c<zone['low']):
            continue
        # Both bounds come from traded prices, never a newly invented tick.
        lo=retest.l
        hi=max(price for price in (retest.l,retest.c,today.l) if price<=zone['high'])
        higher=[x for x in highs if x>max(close,hi)]
        if not higher:
            continue
        band=finish_band(audit_band(lo,hi,stop),min(higher),close,
                         'FIRST_DEFENDED_NATIVE_ZONE_RETEST' if mature else
                         'EARLY_INTERNAL_HIGHER_LOW_RETEST_RESEARCH',days[available],days[-1])
        if band is not None:
            supported.append((available,-band['planned_risk_pct_at_upper'],lo,band))
    if not supported:
        return None
    band=max(supported,key=lambda x:x[:3])[-1]
    return band|{'first_support_retest_session':days[-2]}


def recaptured_resistance_band(r,days,bars,close):
    """Freeze a known ceiling and a confirmed floor before a first retest."""
    if len(days)<10:
        return None
    code=r['code']
    plan=r.get('representative_plan') or {}
    if plan.get('valid') is True or INVALID_PLAN.intersection(
            (r.get('reasons') or [])+(plan.get('reasons') or [])):
        return None
    structure=r.get('structure') or {}
    latest=structure.get('latest') or {}
    if (latest.get('direction')!='UPTREND' or latest.get('protected_low_active') is not True
            or latest.get('degree_conflict') is not False or latest.get('future_pivots_used') is not False):
        return None
    try:
        protected=safe_integer(latest.get('protected_low'))
    except ValueError:
        return None
    pivots=structure.get('pivots',[])
    highs=[q for p in pivots if (q:=safe_pivot(p,'H',days,code,bars))]
    lows=[q for p in pivots if (q:=safe_pivot(p,'L',days,code,bars))]
    end=len(days)-1
    result=[]
    for trigger in (end-3,end-2):
        prev,breakout,*later=[bars.get((d,code)) for d in days[trigger-1:]]
        series=[prev,breakout,*later]
        if None in series or any(not comparable(x,y) for x,y in zip(series,series[1:])):
            continue
        retest,today=later[-2:]
        if today.c!=close or today.c<=max(retest.c,retest.o):
            continue
        for i,known,ceiling in highs:
            # Need a contemporaneously known horizontal level and a real crossing.
            if not (known<trigger and trigger-i<=20 and
                    prev.c<=ceiling<breakout.c and 100*breakout.c<=103*ceiling):
                continue
            floors=[q for q in lows if i<q[0] and q[1]<trigger and protected<=q[2]<ceiling]
            if not floors:
                continue
            _,floor_available,stop=max(floors)
            intact=[bars.get((d,code)) for d in days[floor_available:trigger+1]]
            if (None in intact or any(not comparable(x,y) for x,y in zip(intact,intact[1:]))
                    or any(x.c<=stop for x in intact) or breakout.l<=stop):
                continue
            if (any(x.c<ceiling or x.l<=stop for x in later)
                    or any(x.l<=ceiling for x in later[:-2])
                    or not (stop<retest.l<=ceiling) or today.l<retest.l):
                continue
            # Do not pretend the recaptured ceiling is remaining upside.
            above=[p for _,u,p in highs if u<trigger and p>max(today.c,retest.c,ceiling)]
            if not above:
                continue
            band=finish_band(audit_band(retest.l,retest.c,stop),min(above),close,
                             'RECAPTURED_RESISTANCE_FIRST_RETEST_RESEARCH',
                             days[trigger],days[-1])
            if band is not None:
                result.append(band|{'first_support_retest_session':days[-2],
                                    'recaptured_resistance':ceiling})
    return min(result,key=lambda b:(b['planned_risk_pct_at_upper'],
                                   -b['headroom_to_resistance_pct_from_upper'])) if result else None


def assess_geometry(r,days,bars,close):
    existing=checked_plan(r,days,bars,close)
    if existing is not None or (r.get('representative_plan') or {}).get('valid') is True:
        # In particular, do not make a refused existing plan pass by moving its stop.
        return existing
    return (higher_low_band(r,days,bars,close) or defended_retest_band(r,days,bars,close)
            or recaptured_resistance_band(r,days,bars,close))


def finish_band(band,r1,close,source,known,asof=None):
    lo,hi=band['entry_low'],band['entry_high']
    if (not band['whole_native_band_within_cap'] or r1<=max(hi,close) or close<lo
            or 100*max(close-hi,0)>2*hi):
        return None
    return {'entry_low':lo,'entry_high':hi,'structural_stop':band['fixed_stop'],
            'resistance_reference':r1,'setup_first_usable_on':known,'band_computed_asof':asof or known,
            'band_basis':source,'planned_risk_pct_at_upper':band['risk_pct_at_original_upper'],
            'headroom_to_resistance_pct_from_upper':round(100*(r1-hi)/hi,3),
            'entry_state':'IN_BAND_AT_SNAPSHOT_NOT_FILL' if close<=hi else 'WAIT_FOR_PULLBACK_INTO_BAND_OR_PASS',
            'expiry_policy':'NEXT_REGULAR_SESSION_ONLY_RESEARCH_ASSUMPTION',
            'stop_policy':'CLOSE_BELOW_FIXED_STOP_NO_REALIZED_LOSS_GUARANTEE'}


def admission_block(row, in_pool, duplicate):
    """Return the first hard constraint; never substitute a missing boolean."""
    if duplicate:
        return 'NATIVE_20_SESSION_DUPLICATE'
    if in_pool:
        return 'ALREADY_IN_NATIVE_PIPELINE'
    if row.get('pharmaceutical_biotech_excluded') is not False:
        return 'BIO_EXCLUDED_OR_UNKNOWN'
    if row.get('overheated') is not False:
        return 'NATIVE_HEAT_OR_UNKNOWN'
    if row.get('trade_approved') is not False:
        return 'UNEXPECTED_NATIVE_APPROVAL_STATE'
    if row.get('opportunity_scope') is not True:
        m=row.get('metrics') or {}
        value,rs=m.get('value20'),m.get('rs')
        if not isinstance(value,(int,float)) or value<1_000_000_000:
            return 'NATIVE_LIQUIDITY_OR_UNKNOWN'
        if not isinstance(rs,(int,float)) or rs<=0:
            return 'NATIVE_20_SESSION_RELATIVE_STRENGTH'
        return 'OTHER_NATIVE_SCOPE_NOT_MET'
    return None


def independent_components(att, strength, staged, movement):
    """Descriptive opportunity census before native scope masks a finding."""
    if att.get('data')!='OBSERVED':
        return ()
    pressure=(att.get('flag') in ATTENTION or
              bool(staged and staged.get('stage') in EARLY_STAGES))
    price=bool(strength and strength.get('positive_and_top_quartile'))
    emerging=bool(movement and movement.get('transition_pass'))
    flags=[]
    if pressure:
        flags.append('TURNOVER')
    if price:
        flags.append('ESTABLISHED_PRICE')
    if emerging and not price:
        flags.append('EMERGING_PRICE')
    return tuple(flags)


def raw_native_coverage(attention, native_markets, direction, staged, transitions):
    """Keep observable raw-only names out of eligible scope without hiding their count."""
    counts={m:Counter() for m in ('KOSPI','KOSDAQ')}
    for code,market in native_markets.items():
        counts[market]['NATIVE_SNAPSHOT_ROWS']+=1
        if code not in attention:
            counts[market]['NATIVE_WITHOUT_VALID_CURRENT_PRICE_ROW']+=1
    for code,(market,close,a) in attention.items():
        m=counts[market]
        m['VALID_RAW_CURRENT_ROWS']+=1
        if code in native_markets:
            if native_markets[code]!=market:
                raise ValueError('RAW_NATIVE_MARKET_IDENTITY_MISMATCH')
            m['NATIVE_RAW_INTERSECTION']+=1
            continue
        m['RAW_ONLY_NO_NATIVE_ADMISSION']+=1
        if a.get('data')=='OBSERVED':
            m['RAW_ONLY_COMPARABLE_HISTORY']+=1
        s=staged.get(code)
        t=transitions.get(code)
        if any(p and p[:2]!=(market,close) for p in (s,t)):
            raise ValueError('RAW_ONLY_SIGNAL_IDENTITY_MISMATCH')
        if component(a,direction.get(code),s[2] if s else None,t[2] if t else None):
            m['RAW_ONLY_SAME_SESSION_SIGNAL_NOT_A_CANDIDATE']+=1
    return {m:dict(c) for m,c in counts.items()}


def route_recovery(days,bars,code,geometry,retained,displacement_evidence=None):
    recovery=first_recovery(days,bars,code,geometry)
    if recovery is None or (retained is not None and
            recovery['support_retested_asof']<retained['turnover_observed_asof']):
        return None
    if displacement_evidence is not None:
        unusual=displacement_evidence.get('unusual_share_sessions')
        # These are end-of-day measurements. A same-day intraday retest
        # cannot be said to follow the first observed turnover pulse.
        latest=list(days[-3:])
        if (not isinstance(unusual,list) or len(unusual)<2 or
                unusual!=[day for day in latest if day in unusual] or
                unusual[-1]!=latest[-1] or unusual[0]>=recovery['support_retested_asof']):
            return None
        return recovery|{'first_unusual_turnover_session':unusual[0]}
    return recovery


def compressed_band(row, days, bars, evidence):
    previous=row.get('representative_plan') or {}
    if (previous.get('valid') is True or INVALID_PLAN.intersection(
            (row.get('reasons') or []) + (previous.get('reasons') or []))):
        return None
    stop,lo,close=(evidence[k] for k in ('support_low','old_ceiling','current_close'))
    cut=days.index(evidence['base_first'])
    high=[level for p in (row.get('structure') or {}).get('pivots',[])
          if (mapped:=safe_pivot(p,'H',days,row['code'],bars))
          for _,usable,level in [mapped] if usable<cut and level>close]
    if not high:
        return None
    return finish_band(audit_band(lo,close,stop),min(high),close,
                       REPAIR_ROUTE,days[-1],days[-1])


def lead_fixed_band(r, days, bars, close):
    previous=r.get('representative_plan') or {}
    if INVALID_PLAN.intersection((r.get('reasons') or [])+(previous.get('reasons') or [])):
        return None
    band=assess_geometry(r,days,bars,close)
    if band and band['entry_state']=='IN_BAND_AT_SNAPSHOT_NOT_FILL':
        return band
    return None


def paid_candidate(code, geometry, relative, attention, paid):
    """A technical research alternative, not an approved order or a new pool."""
    return {'code':code,'source':'RESEARCH_TECHNICAL_SHORTLIST_PENDING_INDEPENDENT_FINANCE',
            'route':PAID_PRICE_ROUTE,'research_plan':geometry,
            'finance_state':'NOT_ADJUDICATED_IN_NATIVE_POOL',
            'relative_5d_pp':relative['relative_to_median_5d_pp'],
            'turnover_share_multiple':attention['market_share_5d_vs_prior20_multiple'],
            'paid_price_lead_evidence':paid}


def run(prices,native,native_sha):
    return _run_verified_panel(load_archives(prices),native,native_sha)


def _run_verified_panel(panel,native,native_sha):
    # Internal call only: panel is the in-memory result of scanner.load_archives.
    digest_check(native,native_sha)
    with ZipFile(native) as z:
        dec=json.loads(z.read('candidate_decisions.json'))
        pool=json.loads(z.read('qualified_chart_pool.json'))
        dup=json.loads(z.read('duplicate_signal_audit.json'))
        selection=json.loads(z.read('financial_selection_research.json'))
    asof=dec['asof']
    status,count=native_status(native,asof)
    if (pool.get('asof')!=asof or dec.get('operational_status')!=status or
            dec.get('schema')!='C3_CANDIDATE_DECISIONS_V1' or pool.get('schema')!='C3_NEXTGEN_OPERATING_V2'):
        raise ValueError('NATIVE_SNAPSHOT_SCHEMA_OR_ASOF_MISMATCH')
    decisions=indexed(dec['candidates'])
    native_codes=indexed(pool['candidates'])
    if not decisions.keys()<=native_codes.keys():
        raise ValueError('NATIVE_POOL_DECISION_MISMATCH')
    blocked=dup.get('blocked_codes')
    if dup.get('sessions')!=20 or not isinstance(blocked,list) or any(
            not isinstance(x,str) or not CODE.fullmatch(x) for x in blocked):
        raise ValueError('NATIVE_DUPLICATE_EVIDENCE_INVALID')
    selected=indexed(selection['selected'])
    original=[{'code':code,'source':'UNCHANGED_NATIVE_TOP5','research_plan':None} for code in selected]
    if (selection.get('asof')!=asof or selection.get('operational_status')!=status or
            set(selected)!={code for code,d in decisions.items() if d.get('top5') is True} or
            len(original)!=count or any(decisions[code].get('financial_verdict')!='PASS' for code in selected)):
        raise ValueError('NATIVE_TOP5_RECEIPT_MISMATCH')
    frame,calendar,bars,provenance=panel
    attention=metrics_for_date(frame,calendar,asof)
    _,direction=benchmark_window(frame,calendar,asof)
    staged,_=observe_stages(frame,calendar,asof)
    transitions=rank_transitions(frame,calendar,asof)
    dispersed=displacement(frame,calendar,asof)
    days=calendar[calendar.index(asof)-59:calendar.index(asof)+1]
    if len(days)!=60:
        raise ValueError('NEEDS_FULL_NATIVE_60_SESSION_WINDOW')
    attention_history={d:(attention if d==asof else metrics_for_date(frame,calendar,d))
                       for d in days[-(RETENTION_SESSIONS+1):]}
    panel_slice=frame[frame.day.isin(days[-25:])]
    turnover_by_key={(d,m,k):int(v) for d,m,k,v in
                     panel_slice[['day','market','code','turn']].itertuples(index=False,name=None)}
    market_turnover={m:grp.groupby('day').turn.sum().to_dict()
                     for m,grp in panel_slice.groupby('market')}
    paid_averages,paid_source=observed_averages(native,days,bars,turnover_by_key)
    extras=[]
    watch_geometry=[]
    counts=Counter()
    funnel=Counter()
    component_counts=Counter()
    seen={}
    first_pullback_inputs=[]
    with ZipFile(native) as z, z.open('nextgen_full_market.jsonl') as rows:
        for line in rows:
            if len(line)>2_000_000:
                raise ValueError('NATIVE_MARKET_LINE_TOO_LARGE')
            r=json.loads(line)
            code=r['code']
            if code in seen or r.get('asof')!=asof or not CODE.fullmatch(code):
                raise ValueError('NATIVE_MARKET_ASOF_OR_IDENTITY_MISMATCH')
            if r.get('market') not in ('KOSPI','KOSDAQ'):
                raise ValueError('UNKNOWN_NATIVE_MARKET')
            seen[code]=r['market']
            # The new independent route does not alter the legacy shortlist.
            first_pullback_inputs.append({k:r.get(k) for k in (
                'code','name','market','metrics','pharmaceutical_biotech_excluded','overheated',
                'trade_approved','opportunity_scope','representative_plan','reasons')})
            gate=admission_block(r,code in native_codes,code in blocked)
            if gate is None:
                counts['ADDITIONAL_NATIVE_SCOPE']+=1
            point=attention.get(code)
            if not point or point[:2]!=(r['market'],(r.get('metrics') or {}).get('close')):
                if gate is None:
                    counts['PRICE_IDENTITY_OR_HISTORY_UNAVAILABLE']+=1
                continue
            market,close,a=point
            relative=direction.get(code)
            s=staged.get(code,(None,None,None))
            if s[2] is not None and (s[:2]!=(market,close) or s[2].get('known_asof')!=asof):
                raise ValueError('SHADOW_STAGED_IDENTITY_MISMATCH')
            move=transitions.get(code)
            if move and move[:2]!=(market,close):
                raise ValueError('SHADOW_RANK_IDENTITY_MISMATCH')
            movement=move[2] if move else None
            flags=independent_components(a,relative,s[2],movement)
            if flags:
                for f in flags:
                    component_counts[f]+=1
                key='+'.join(flags)
                if gate is not None:
                    funnel[(key,gate)]+=1
            if (gate in (None,'NATIVE_20_SESSION_RELATIVE_STRENGTH')
                    and a.get('data')=='OBSERVED' and a.get('flag')!='PRICE_ALREADY_EXPANDED'):
                turnover={d:turnover_by_key.get((d,market,code)) for d in days[-25:]}
                totals=market_turnover.get(market,{})
                watch=shelf_observe(days,bars,code,turnover,totals,relative,watch_only=True)
                p=r.get('representative_plan') or {}
                if (watch and watch[0]=='WATCH_SETUP_ONLY' and
                        not p.get('valid') and not INVALID_PLAN.intersection(
                            (r.get('reasons') or [])+(p.get('reasons') or []))):
                    evidence=watch[1]
                    band=finish_band(audit_band(evidence['lo'],evidence['hi'],evidence['stop']),
                        evidence['r1'],close,SHELF_ROUTE,evidence['support_first_usable_on'],asof)
                    if band and band['entry_state']=='IN_BAND_AT_SNAPSHOT_NOT_FILL':
                        counts['RESEARCH_WATCH_STRUCTURE_NO_CONFIRMED_INTERSECTION']+=1
                        watch_geometry.append({'code':code,'market':market,
                            'state':'WATCH_ONLY_NO_ENTRY_NO_FINANCE',
                            'price_structure_reference':band,
                            'trade_approved':False,'expires_asof_next_update':True})
                evo=compressed_setup(days,bars,code,turnover,totals,relative)
                if evo:
                    counts['COMPRESSED_REPAIR_SIGNAL']+=1
                    if gate=='NATIVE_20_SESSION_RELATIVE_STRENGTH':
                        counts['COMPRESSED_REPAIR_OUTSIDE_NATIVE_RS20']+=1
                    new_band=compressed_band(r,days,bars,evo)
                    if new_band is None:
                        counts['COMPRESSED_REPAIR_NO_SAFE_BAND']+=1
                    else:
                        counts['COMPRESSED_REPAIR_SAFE_BAND']+=1
                        counts['SHORTLIST_'+REPAIR_ROUTE]+=1
                        extras.append({'code':code,'source':'RESEARCH_TECHNICAL_SHORTLIST_PENDING_INDEPENDENT_FINANCE',
                            'route':REPAIR_ROUTE,'research_plan':new_band,
                            'finance_state':'NOT_ADJUDICATED_IN_NATIVE_POOL',
                            'relative_5d_pp':relative['relative_to_median_5d_pp'],
                            'turnover_share_multiple':evo['turnover_share_multiple']})
                        continue
            # Add the independent timing route to the same per-symbol decision.
            # Keep valid native geometry and require the close inside the bounded
            # band; rejected or missing geometry can never become a price plan.
            paid=None
            paid_band=None
            if gate in (None,'NATIVE_20_SESSION_RELATIVE_STRENGTH') and paid_averages:
                px_values={d:turnover_by_key.get((d,market,code),0) for d in days[-24:]}
                paid=paid_price_evidence(r,days,bars,paid_averages,px_values,relative,a,gate)
                if paid:
                    counts['PAID_PRICE_LEAD_OBSERVATION']+=1
                    paid_band=lead_fixed_band(r,days,bars,close)
                    if paid_band is None:
                        counts['PAID_PRICE_LEAD_NO_APPROACHABLE_FIXED_BAND']+=1
            if gate is not None:
                if paid_band:
                    counts['SHORTLIST_'+PAID_PRICE_ROUTE]+=1
                    extras.append(paid_candidate(code,paid_band,relative,a,paid))
                continue
            if a.get('flag') in ATTENTION:
                counts['SHARE_PICKUP_IN_ADDITIONAL_SCOPE']+=1
            if s[2] is not None and s[2]['stage'] in EARLY_STAGES:
                counts['TIMED_PICKUP_IN_ADDITIONAL_SCOPE']+=1
            if relative and relative['positive_and_top_quartile']:
                counts['TOP_QUARTILE_IN_ADDITIONAL_SCOPE']+=1
            if movement and movement['transition_pass']:
                counts['EMERGING_RANK_IN_ADDITIONAL_SCOPE']+=1
            route=component(a,relative,s[2],movement)
            retained=None
            if route is None:
                retained=retained_observation(days,bars,code,market,attention_history)
                if retained is not None:
                    counts['RETAINED_TURNOVER_IN_ADDITIONAL_SCOPE']+=1
                    flags=flags+('RETAINED_TURNOVER',)
                    component_counts['RETAINED_TURNOVER']+=1
                    key='+'.join(flags)
                    route=sequential_route(retained,relative,s[2],movement)
            displacement_evidence=None
            if route is None and code in dispersed and dispersed[code][:2]==(market,close):
                alternate=sequential_route(dispersed[code][2],relative,s[2],movement)
                if (a.get('data')=='OBSERVED' and a.get('flag')!='PRICE_ALREADY_EXPANDED'
                        and a['prior20_median_daily_turnover_krw']>=2_000_000_000):
                    flags=flags+('DISPERSED_SHARE_PICKUP',)
                    component_counts['DISPERSED_SHARE_PICKUP']+=1
                    key='+'.join(flags)
                    counts['DISPERSED_SHARE_IN_ADDITIONAL_SCOPE']+=1
                    if alternate:
                        route='LIQUID_PEER_SHARE_DISPLACEMENT_AND_PRICE'
                        displacement_evidence=dispersed[code][2]
                        retained=None
            geometry=assess_geometry(r,days,bars,close)
            if geometry is not None:
                counts['SAFE_APPROACHABLE_BAND_IN_ADDITIONAL_SCOPE']+=1
                counts['BAND_ONLY_'+geometry['band_basis']]+=1
            if not route:
                if paid_band:
                    counts['SHORTLIST_'+PAID_PRICE_ROUTE]+=1
                    extras.append(paid_candidate(code,paid_band,relative,a,paid))
                    continue
                if flags:
                    funnel[(key,'INDEPENDENT_SIGNAL_INTERSECTION_NOT_MET')]+=1
                continue
            counts['ADDITIONAL_SIGNAL_PASSED']+=1
            if geometry is None:
                funnel[(key,'NO_SAFE_APPROACHABLE_CONFIRMED_BAND')]+=1
                counts['NO_SAFE_APPROACHABLE_CONFIRMED_BAND']+=1
                continue
            recovery=None
            if (route=='EMERGING_RELATIVE_RANK_AFTER_TURNOVER' or retained is not None
                    or displacement_evidence is not None):
                recovery=route_recovery(days,bars,code,geometry,retained,displacement_evidence)
                if recovery is None:
                    counts['EMERGING_ROUTE_NO_CONFIRMED_FIRST_RECOVERY']+=1
                    funnel[(key,'NO_CONFIRMED_FIRST_RECOVERY')]+=1
                    if paid_band:
                        counts['SHORTLIST_'+PAID_PRICE_ROUTE]+=1
                        extras.append(paid_candidate(code,paid_band,relative,a,paid))
                    continue
            if flags:
                funnel[(key,'RESEARCH_BAND_PENDING_INDEPENDENT_FINANCE')]+=1
            counts[geometry['band_basis']]+=1
            counts['SHORTLIST_'+route]+=1
            extras.append({'code':code,'source':'RESEARCH_TECHNICAL_SHORTLIST_PENDING_INDEPENDENT_FINANCE',
                           'route':route,'research_plan':geometry,'finance_state':'NOT_ADJUDICATED_IN_NATIVE_POOL',
                           'relative_5d_pp':relative['relative_to_median_5d_pp'],
                           'emerging_rank_and_recovery':
                              (movement or {})|recovery if recovery is not None else None,
                           'retained_turnover_evidence':retained,
                           'market_share_dispersion_evidence':displacement_evidence,
                           'turnover_share_multiple':a['market_share_5d_vs_prior20_multiple']})
    if not native_codes.keys()<=seen.keys() or not seen:
        raise ValueError('INCOMPLETE_NATIVE_MARKET_ARCHIVE')
    first_pullback=first_pullback_scan(frame,days,bars,first_pullback_inputs,native_codes,blocked)
    extras=prioritize(merge_frozen_cohort(extras,first_pullback['candidates'],direction,attention,asof))
    shortlist_codes={r['code'] for r in extras}
    watches=sorted((r for r in watch_geometry if r['code'] not in shortlist_codes),
                   key=lambda r:(-r['price_structure_reference']['headroom_to_resistance_pct_from_upper'],
                                r['price_structure_reference']['planned_risk_pct_at_upper'],r['code']))
    digest_check(native,native_sha)
    return {'schema':SCHEMA,'asof':asof,'native_status':status,'production_top5_unchanged':count,
            'observed_market_rows':len(seen),'diagnostics':dict(counts),
            'paid_price_source_coverage':paid_source,
            'first_pullback_research_only':first_pullback,
            'raw_native_coverage':raw_native_coverage(attention,seen,direction,staged,transitions),
            'opportunity_gate_audit':{'component_counts':dict(component_counts),
                'first_blocker_by_component_combination':{
                    ' / '.join(k):v for k,v in sorted(funnel.items())},
                'role':'RESEARCH_DIAGNOSTIC_NO_NEW_CANDIDATE_ADMISSION'}, 
            'research_shortlist_size':len(extras),'rows':original+extras[:5],
            'research_full_cohort':extras,
            'research_watch_only_count':len(watches),'research_watch_only':watches[:5],
            'price_sources':provenance,'native_sha256':native_sha,'trade_approved':False,
            'live_selection_changed':False,'delivery_enabled':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',nargs=2,action='append',required=True)
    p.add_argument('--native',type=Path,required=True)
    p.add_argument('--native-sha',required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    result=run([(Path(f),h) for f,h in a.archive],a.native,a.native_sha)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
