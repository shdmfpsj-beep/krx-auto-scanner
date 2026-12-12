"""Date-generic, offline WORK research decision engine; never authorizes trading."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import BadZipFile

from practical_top5 import proximity
from swing_core_finance import day, indexed, listing_evidence
from ultimate_reality import KST, excluded_business, mobile, run as discover
from ultimate_finance_aux import finance_points
from ultimate_weekly_context import entry_quality, weekly_from_native
from ultimate_shadow_score import growth_basis, score, with_finance

CODE = re.compile(r'[0-9A-Z]{6}\Z')
HEX = re.compile(r'[0-9a-f]{64}\Z')
CORE = frozenset({'capital_impairment','audit_opinion','going_concern','insolvency','delisting_risk'})
OFFICIAL_DART = frozenset({'dart.fss.or.kr','opendart.fss.or.kr'})
OFFICIAL_KRX = frozenset({'data.krx.co.kr','kind.krx.co.kr'})
READY = frozenset({'ENTRY_READY','NEAR_ENTRY'})
NO_SEND = {'trade_approved':False,'live_delivery':False,'telegram_sends':0,
           'production_applied':False,'orders_enabled':False,'raw_recollection':False}


def timestamp(value):
    t=datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError('UNZONED_TIMESTAMP')
    return t


def checked_json(path,digest):
    b=path.read_bytes()
    if not HEX.fullmatch(digest) or hashlib.sha256(b).hexdigest()!=digest:
        raise ValueError('WORK_HANDOFF_DIGEST_MISMATCH')
    return json.loads(b)


def geometry_key(row,asof,raw_sha,expiry):
    keys=('code','band','stop','r1','r2','route','signal_date')
    data={'asof':asof,'raw_sha256':raw_sha,'expiry':expiry,**{k:row.get(k) for k in keys}}
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),
                                     allow_nan=False).encode()).hexdigest()


def evidence_valid(ev,code,asof,cutoff,hosts):
    if not isinstance(ev,dict):
        return False
    url=urlsplit(ev.get('official_url') or '')
    return (url.scheme=='https' and url.hostname in hosts and url.username is None
        and url.password is None and ev.get('code')==code and ev.get('asof')==asof
        and ev.get('state') in ('CLEAR','RISK') and HEX.fullmatch(str(ev.get('source_sha256','')))
        and ev.get('vintage')=='POINT_IN_TIME_LATEST_APPLICABLE_WITH_AMENDMENTS'
        and isinstance(ev.get('document_id'),str) and bool(ev['document_id'].strip())
        and timestamp(ev['published_at']).astimezone(KST).date()<=day(asof)
        and timestamp(ev['published_at'])<=timestamp(ev['observed_at'])<=cutoff)


def risk_handoff(path,sha,asof,raw_sha,cutoff):
    """A normalized handoff is a separately authenticated WORK output, not a native receipt."""
    r=checked_json(path,sha)
    if (r.get('schema')!='WORK_DAILY_CORE_RISK_EVIDENCE_V1' or r.get('asof')!=asof
            or r.get('native_archive_sha256')!=raw_sha or r.get('trade_approved') is not False
            or r.get('live_delivery') is not False):
        raise ValueError('WORK_HANDOFF_SCOPE_MISMATCH')
    rows=indexed(r['rows'],'code')
    for code,row in rows.items():
        if (not CODE.fullmatch(code) or row.get('asof')!=asof
            or not HEX.fullmatch(str(row.get('geometry_sha256','')))
            or not set(row['core'])<=CORE
            or any(not evidence_valid(v,code,asof,cutoff,
                           OFFICIAL_KRX if k=='delisting_risk' else OFFICIAL_DART)
                   for k,v in row['core'].items())):
            raise ValueError('WORK_ISSUER_EVIDENCE_SCOPE_MISMATCH')
    return rows,r.get('duplicate_scope')


def duplicate_scope_verified(scope,days,blocked,asof):
    if not isinstance(scope,dict):
        return False
    return (scope.get('policy')=='READ_ONLY_EXISTING_RESERVATIONS_AND_LEDGER'
        and scope.get('asof')==asof and scope.get('calendar_sessions')==days[-21:-1]
        and len(scope['calendar_sessions'])==20
        and scope.get('blocked_codes')==sorted(blocked)
        and all(HEX.fullmatch(str(scope.get(k,''))) for k in
                ('receipt_history_sha256','ledger_snapshot_sha256')))


def valid_prices(row,close):
    band=row.get('band')
    if not isinstance(band,(list,tuple)) or len(band)!=2 or all(v is None for v in band):
        return 'NO_CONFIRMED_ENTRY_BAND'
    lo,hi=band
    disallowed={'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE','NO_VALID_ENTRY_BAND'}
    if row.get('close')!=close or disallowed.intersection(row['reasons']):
        return 'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE'
    return proximity(close,lo,hi,row.get('stop'),row.get('r1'),row.get('atr14'))


def classify(rows,scan,raw,blocked,listing,risk,proof,asof,raw_sha,expiry,decision_time,*,evidence_cutoff=None):
    """One row per issuer through common gates; cap only final display."""
    result=[];seen=set()
    market_verified=(proof.get('regular_session_certified') is True and
                     proof.get('corporate_actions_certified') is True and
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
        if not market_verified:
            technical_reasons.append('MARKET_OR_DUPLICATE_SCOPE_UNVERIFIED')
        if not active:
            technical_reasons.append('EXPIRED_SIGNAL')
        hold=[]
        if listing.get(code)!='CLEAR':
            hold.append('DATED_KRX_LISTING_RESTRICTIONS_UNVERIFIED')
        packet=risk.get(code)
        bound=(packet and packet['geometry_sha256']==geometry_key(original,asof,raw_sha,expiry))
        if bound:
            observations=packet['core']
            veto.extend('OFFICIAL_'+k.upper() for k,e in observations.items() if e['state']=='RISK')
            hold.extend(k.upper()+'_UNVERIFIED' for k in sorted(CORE-observations.keys()))
        else:
            hold.append('WORK_CORE_ISSUER_RISK_EVIDENCE_UNVERIFIED')
        if 'PRIOR_HARD_RISK_RECONCILIATION_REQUIRED' in r['reasons']:
            hold.append('PRIOR_HARD_RISK_RECONCILIATION_REQUIRED')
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
        elif hold and (r.get('origin')=='NEXTGEN' or geometry_ok):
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
        q=r.get('growth') or {}
        inputs={}
        if bound:
            extra=packet.get('finance_aux') or {}
            receipt=extra.get('receipt')
            if receipt and evidence_valid(receipt,code,asof,evidence_cutoff,OFFICIAL_DART):
                # The independently verified auxiliary cohort is score-only, never a veto.
                inputs=extra.get('inputs') or {}
                if not q and growth_basis(extra.get('quarter') or {}):
                    q=extra['quarter']
                    r['growth']=q
        val=inputs.get('valuation') or {}
        if val and (val.get('code')!=code or val.get('price')!=market_close):
            inputs=inputs|{'valuation':None}
        aux=finance_points(q,growth_basis(q),asof=asof,verified_inputs=inputs)
        r['research_score']=with_finance(priority,aux)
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
        e=r['research_score']
        # Comparable scores may reorder the same evidence slots only; lacking
        # an optional metric does not itself block or demote an issuer.
        groups[(r['bucket'],e['evidence'],e['finance']['evidence'])].append(i)
    for positions in groups.values():
        xs=sorted((top[i] for i in positions),key=lambda r:(-r['research_score']['observed_points'],base(r)))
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
    elif counts.get('REVIEW'):
        decision='HOLD'
    else:
        decision='CASH'
    return {'decision':decision,'top':top[:5],'watch':[r for r in result if r['bucket']=='WATCH'],
            'review':[r for r in result if r['bucket']=='REVIEW'],
            'candidate_disposition':result,'disposition_counts':counts,
            'top_a':counts.get('TOP A',0),'top_b':counts.get('TOP B',0),
            'source_complete':market_verified,'signal_active':active}


def execute(a):
    listing=listing_evidence(Path(a.listing[0]),a.listing[1],a.asof) if a.listing else {}
    sector=(Path(a.sector[0]),a.sector[1]) if a.sector else None
    path,pin=Path(a.native[0]),a.native[1]
    cutoff=timestamp(a.completed_at)
    if timestamp(a.decision_at)<cutoff:
        raise ValueError('DECISION_BEFORE_ARCHIVE_COMPLETED')
    issuer,duplicate_scope=risk_handoff(Path(a.risk[0]),a.risk[1],a.asof,pin,cutoff) if a.risk else ({},None)
    context={}
    prior=discover(path,pin,a.asof,a.completed_at,listing,sector,daily_context=context)
    rows=[r|{'origin':'NEXTGEN','route':r.get('pattern')} for r in context['native_rows']]
    rows += [r|{'origin':'INDEPENDENT'} for r in context['independent_rows']]
    sec=context['proof']|{
        'duplicate_scope_verified':duplicate_scope_verified(
            duplicate_scope,context['days'],context['blocked'],a.asof)}
    res=classify(rows,context['scan'],context['raw'],context['blocked'],listing,
                 issuer,sec,a.asof,pin,context['expiry'],a.decision_at,evidence_cutoff=cutoff)
    # Add evidence after the existing ranking: weekly trend and resistance
    # never double-count structure/relative strength or rewrite a plan.
    weekly=weekly_from_native(path,context['days'],[r['code'] for r in rows],a.asof)
    confirmed={r['code']:r for r in prior.get('first_pullback_research_only',{}).get('candidates',[])}
    for r in res['candidate_disposition']:
        r['weekly_context']=weekly[r['code']]
        r['entry_quality']=entry_quality(r,r['weekly_context'],trend_confirmation=confirmed.get(r['code']))
    res['weekly_context_policy']={'mandatory_filter':False,'points_added':0,
        'long_history_unknown_if_insufficient':True,'asof_only':True}
    revised={r['code']:r for r in res['candidate_disposition']}
    market=[]
    for row in prior['candidate_disposition']:
        r=revised.get(row['code'])
        market.append(row if not r else row|{k:r[k] for k in
                          ('bucket','price_state','reasons','technical_reasons','core_risk_reasons','veto_reasons')}
                      |{'prior_research_bucket':row['bucket']})
    res['independent_issuer_queue']=prior['independent_issuer_queue']|{
        'daily_research_top_supported_after_verified_work_handoff':True,
        'eligible_independent_count':sum(r['origin']=='INDEPENDENT' for r in res['top'])}

    res['data_scope']=prior['data_scope']|{'duplicate_scope_verified':sec['duplicate_scope_verified']}
    return prior|res|{'market_disposition':market,
                     'market_disposition_counts':dict(Counter(r['bucket'] for r in market)),'schema':'ULTIMATE_DAILY_WORK_DECISION_V1','asof':a.asof,
                     'source_sha256':pin,'decided_at':a.decision_at,**NO_SEND}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--completed-at',required=True)
    p.add_argument('--decision-at',required=True)
    for name in ('listing','risk','sector'):
        p.add_argument('--'+name,nargs=2)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--mobile',type=Path)
    a=p.parse_args()
    try:
        report=execute(a)
    except (ValueError,OSError,KeyError,TypeError,BadZipFile) as e:
        report={'schema':'ULTIMATE_DAILY_WORK_DECISION_V1','asof':a.asof,'decision':'HOLD',
                'reason':'SOURCE_OR_EVIDENCE_BLOCKED_NOT_CASH','error':str(e).splitlines()[0][:256],
                **NO_SEND}
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False)
    if a.mobile and 'candidate_disposition' in report:
        with a.mobile.open('x',encoding='utf-8') as f:
            f.write(mobile(report|{'decision':{'HOLD':'REVIEW_DATA_PENDING','CASH':'CASH_NO_ELIGIBLE'}.get(report['decision'],report['decision'])}))
    return 2 if 'error' in report else 0


if __name__=='__main__':
    raise SystemExit(main())

