"""WORK scoring fork of DOTS 0b855f6 classify. No legacy financial approval or reranking."""
from collections import Counter, defaultdict
from math import isfinite
from work_krx_minimum import evaluate
from work_classify_contract import (timestamp, KST, evidence_valid, OFFICIAL_DART, valid_prices, excluded_business, geometry_key,
                                 CORE, READY, NO_SEND)
from work_fixed_score_adapter import score, with_finance

def classify(rows,scan,raw,blocked,listing,risk,proof,asof,raw_sha,expiry,decision_time,*,evidence_cutoff=None):
    """One row per issuer through common gates; cap only final display."""
    result=[];seen=set()
    market_verified=(proof.get('regular_session_certified') is True and
                     proof.get('duplicate_scope_verified') is True)
    decided=timestamp(decision_time)
    evidence_cutoff=evidence_cutoff or decided
    active=decided<timestamp(expiry)
    for original in rows:
        r=dict(original)
        r.setdefault('sector_relationship','DIRECT_EARNINGS_EVIDENCE' if r.get('sector_evidence') else 'UNVERIFIED')
        code=r['code']
        if code in seen or code not in scan or code not in raw:
            raise ValueError('MISSING_OR_DUPLICATE_DAILY_CANDIDATE')
        seen.add(code)
        technical=scan[code]; metrics=technical['metrics']
        if technical['asof']!=asof or technical['market']!=raw[code][0]:
            raise ValueError('DAILY_CANDIDATE_SOURCE_SCOPE_MISMATCH')
        value=raw[code][1]
        if (type(value) not in (int,float) or not isfinite(value) or value<=0 or int(value)!=value):
            raise ValueError('INVALID_EXACT_KRX_CLOSE')
        market_close=int(value)
        r['atr14']=metrics.get('atr14')
        state=valid_prices(r,market_close)
        r['geometry_sha256']=geometry_key(original,asof,raw_sha,expiry)
        geometry_ok=state not in ('INVALID_GEOMETRY','UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE',
                                 'NO_CONFIRMED_ENTRY_BAND','STOP_RISK_ABOVE_5PCT')
        if geometry_ok:
            hi=r['band'][1]
            r['risk_pct']=100*(hi-r['stop'])/hi
            if type(r.get('r2')) is not int or not r['r2'] > r['r1']:
                r['r2']=None
            r['gap_above_pct']=100*max(0,market_close-hi)/hi
            atr=r['atr14']
            r['gap_atr']=(max(0,market_close-hi)/atr if type(atr) in (int,float)
                          and isfinite(atr) and atr>0 else None)
        else:
            r.update(band=None,stop=None,r1=None,r2=None,risk_pct=None,gap_above_pct=None,gap_atr=None)
        entry_expiry=expiry if geometry_ok else None
        if not active:
            entry_expiry=None
        r.update(close=market_close,entry_valid_until=entry_expiry,price_state=state,asof=asof,
                 outside_band='PASS',no_pursuit=True,allow_split_entry=False)
        technical_reasons=[] if state in READY else [state]
        veto=[]
        if code in blocked:
            veto.append('DUPLICATE_WITHIN_20_SESSIONS')
        from work_krx_minimum import excluded_product
        product=excluded_product(code,r['name'],asof,technical['market'],evidence_cutoff,r.pop('kind_company_source',None))
        if product:
            veto.append('PHARMA_BIO_OFFICIAL_PRODUCT')
            r.setdefault('issuer_findings',{})['excluded_product']=product
        if technical.get('pharmaceutical_biotech_excluded') is not False or excluded_business(code,asof):
            veto.append('PHARMA_BIO_OR_SCREEN_UNVERIFIED')
        if technical.get('overheated') is not False:
            veto.append('OVERHEAT_OR_UNVERIFIED')
        if listing.get(code)=='RESTRICTED':
            veto.append('OFFICIAL_KRX_RESTRICTION')
        if r.get('core_state')=='FAIL':
            veto.append('EXISTING_CORE_RISK_VETO')
        elif 'HARD_FINANCIAL_OR_LISTING_RISK' in r['reasons']:
            veto.append('EXISTING_CORE_RISK_VETO')
        for field in ('regular_session_certified','duplicate_scope_verified'):
            if proof.get(field) is not True:
                technical_reasons.append('MISSING_'+field.upper())
        if not active:
            technical_reasons.append('EXPIRED_SIGNAL')
        hold=[]
        packet=risk.get(code)
        bound=bool(packet and packet.get('geometry_sha256')==r['geometry_sha256'])
        observations=packet['core'] if bound else {}
        findings=r.get('issuer_findings',{})
        r['panel_hash']=raw_sha
        checks=r['risk_scope']=evaluate(r,listing.get(code),observations,expiry)
        r['market_pending']=[k for k in checks['unresolved'] if k not in (
            'audit_opinion','going_concern','capital_impairment','insolvency')]
        veto.extend('OFFICIAL_'+k.upper() for k in checks['excluded'])
        hold.extend(k.upper()+'_UNVERIFIED' for k in checks['unresolved'])
        actionable_review=bool('REVIEW' in checks['states'].values() or findings.get('packet_error')
            or findings.get('audit',{}).get('opinion')=='CONFLICT_REVIEW'
            or findings.get('periodic_check',{}).get('state')=='ANNUAL_VERSION_REVIEW')
        if r.get('snapshot_conflict'):hold.append('OFFICIAL_EVENT_REQUIRES_RECONCILIATION')
        if findings.get('periodic_check',{}).get('state')=='ANNUAL_VERSION_REVIEW':
            hold.append('ANNUAL_VERSION_REVIEW')
        if findings.get('audit',{}).get('opinion')=='CONFLICT_REVIEW':
            hold.append('AUDIT_CONFLICT')
        if any(p.get('state')=='BELOW_CAPITAL_REVIEW' for p in findings.get('capital',{}).values()):
            hold.append('OWNER_EQUITY_BELOW_CAPITAL')
        r['technical_research_only']=bool(state in READY and active and not veto)
        local=r['work_finance']['local_flags']
        if 'ATTACHMENT_AMENDMENT_CONTENT_REVIEW' in local:
            hold.append('UNRESOLVED_AMENDMENT')
        # A missing optional capital cell cannot overrule a complete independent check.
        equity=r['work_finance'].get('equity_krw')
        capital=r['work_finance'].get('capital_krw')
        if ('CAPITAL_REVIEW' in local and equity is not None and
                (equity<=0 or (capital is not None and equity<capital))
                and 'OWNER_EQUITY_BELOW_CAPITAL' not in hold):
            hold.append('CAPITAL_REVIEW')
        if 'INVALID_RECORD' in str(local):
            hold.append('INCONSISTENT_EVIDENCE')
        actionable_review=actionable_review or bool(set(hold)-{k.upper()+'_UNVERIFIED' for k in checks['unresolved']})
        r['core_pass']=not hold and not veto
        r['duplicate_clear_20d']=proof.get('duplicate_scope_verified') is True and code not in blocked
        r['work_finance']['clearance']='CORE_CLEAR' if r['core_pass'] else (
            'CORE_RISK' if any(x.startswith('OFFICIAL_') for x in veto) else 'CORE_REVIEW')

        if (r.get('legacy_observation_only') or 'OBSERVATION_ONLY_IN_ARCHIVE' in r['reasons']
                or 'LEGACY_FILTER_OBSERVATION_ONLY' in r['reasons']):
            technical_reasons.append('OBSERVATION_ONLY_IN_ARCHIVE')
        technical_reasons.extend(x for x in r['reasons'] if x in (
            'BELOW_EXISTING_20D_LIQUIDITY_FLOOR','NO_INDEPENDENT_MARKET_OR_VOLUME_SUPPORT',
            'NO_CORROBORATING_UPSIDE_EVIDENCE','NO_VERIFIED_TECHNICAL_SCORE'))
        r['technical_reasons']=technical_reasons
        r['core_risk_reasons']=hold
        r['veto_reasons']=veto
        if veto:
            bucket='EXCLUDED'
        elif hold and (state in READY or actionable_review):
            bucket='REVIEW'
        elif not technical_reasons and not hold:
            bucket='TOP A' if state=='ENTRY_READY' else 'TOP B'
        else:
            bucket='WATCH'
        r['reasons']=list(dict.fromkeys(veto+hold+technical_reasons))
        r['bucket']=bucket
        if bucket.startswith('TOP '):
            r['tier']=bucket
        priority=score(r,metrics,r.get('sector_evidence'))
        if r.get('sector_evidence') is False:
            priority['components']['sector']=0
        aux=r['work_finance']['finance']
        r['research_score']=with_finance(priority,aux)
        # DOTS 06775a2: post-date archives cannot reorder historical candidates.
        filing=r['work_finance']['statement']
        receipt=((packet.get('finance_aux') or {}).get('receipt') if bound else None)
        pit=False
        if filing and receipt and filing['report_code'] in ('11011','11012','11013','11014'):
            try:
                pit=bool(evidence_valid(receipt,code,asof,evidence_cutoff,OFFICIAL_DART)
                    and receipt['document_id']==filing['receipt']
                    and receipt['source_sha256']==filing['source_sha256']
                    and timestamp(receipt['observed_at']).astimezone(KST).strftime('%Y%m%d')<=asof)
            except (ValueError,TypeError,KeyError):
                pit=False
        chain=r['work_finance'].get('version_check',{})
        eligible=bool(filing and chain.get('eligible') is True and chain['receipt']==filing['receipt']
                      and chain['statement_hash']==filing['source_sha256'])
        r['work_finance']['point_in_time_snapshot_verified']=pit
        r['work_finance']['ranking_basis']='SNAPSHOT' if pit else 'RECONSTRUCTED_FILING' if eligible else 'REFERENCE_ONLY'
        pit=pit or eligible
        rank_priority=priority
        if r.get('sector_reference_only'):
            rank_priority=dict(priority,components=dict(priority['components'],sector=None))
        r['ranking_score']=with_finance(rank_priority,aux if pit else dict(
            points=None,weight=0,evidence=()))
        r['ranking_applied']=r['bucket'] in ('TOP A','TOP B')
        r['score_input']={axis:dict(research=points,ranking=r['ranking_score']['components'][axis],
              reason=('NO_VERIFIED_'+axis.upper() if points is None else 'REFERENCE_ONLY'
                      if r['ranking_score']['components'][axis] is None else 'ELIGIBLE_INPUT'))
              for axis,points in r['research_score']['components'].items()}
        result.append(r|NO_SEND)
    # No bonus per route. Incomparable coverage is never ranked by partial total.
    top=[r for r in result if r['bucket'].startswith('TOP ')]
    def base(r):
        p=r['research_score']['components']
        return (r['bucket']!='TOP A',-sum(p[k] or 0 for k in
                   ('structure','turnover','relative_strength')),r['code'])
    top.sort(key=base)
    groups=defaultdict(list)
    for i,r in enumerate(top):
        e=r['ranking_score']
        # Comparable scores may reorder the same evidence slots only; lacking
        # an optional metric does not itself block or demote an issuer.
        groups[(r['bucket'],e['evidence'],e['finance']['evidence'])].append(i)
    for positions in groups.values():
        xs=sorted((top[i] for i in positions),key=lambda r:(-r['ranking_score']['observed_points'],base(r)))
        for i,r in zip(positions,xs):
            top[i]=r
    for r in top[5:]:
        r.update(bucket='WATCH',reasons=['BELOW_SHARED_TOP5_CAP'])
        r.pop('tier',None)
    counts=dict(Counter(r['bucket'] for r in result))
    if not market_verified or not active:
        decision='HOLD'
    elif top:
        decision='RESEARCH_TOP'
    elif any(r['bucket']=='REVIEW' and r['price_state'] in READY for r in result):
        decision='HOLD'
    else:
        decision='CASH'
    return {'decision':decision,'top':top[:5],'watch':[r for r in result if r['bucket']=='WATCH'],
            'review':[r for r in result if r['bucket']=='REVIEW'],
            'candidate_disposition':result,'disposition_counts':counts,
            'top_a':counts.get('TOP A',0),'top_b':counts.get('TOP B',0),
            'source_complete':market_verified,'signal_active':active}



def delivery(result,day,pin,proof):
    top=[]
    for r in result['top']:
        top.append(dict(core_pass=r.get('core_pass') is True,
            duplicate_clear_20d=r.get('duplicate_clear_20d') is True,
            minimum=r.get('risk_scope'),evidence=r.get('market_evidence',{}),code=r['code'],name=r['name'],asof_close=r['close'],
            entry_low=r['band'][0],entry_high=r['band'][1],stop_ref=r['stop'],
            r1_ref=r['r1'],r2_ref=r['r2'],risk_pct=r['risk_pct'],
            entry_valid_until=r['entry_valid_until'],weekly_context=r['weekly_context'],research_score=r['research_score'],entry_quality=r['entry_quality'],**{'class':r['bucket'].replace(' ','_')}))
    return dict(asof=day,source_sha256=pin,decision=result['decision'],top=top,
        verified_panel=True,rights_policy='CANDIDATE_ONLY',
        duplicate_scope_verified=proof.get('duplicate_scope_verified') is True,regular_session_certified=proof['regular_session_certified'],
        delivery_authorized=False,**NO_SEND)
