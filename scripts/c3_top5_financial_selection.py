#!/usr/bin/env python3
"""TOP5: executable entries, dated financial risk gate and existing quality ranks."""
import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

ACCEPTED = {"FINANCIAL_RESEARCH_GATE_PASSED",
            "PARTIAL_OR_FAILED_FINANCIAL_GATE",
            "NEXT_DAY_FINANCIAL_RESEARCH_NOT_PIT_CERTIFIED",
            "HISTORICAL_DISCLOSURE_DATE_FILTERED_RESEARCH_ONLY"}
FINANCIAL_CANDIDATE_LIMIT = 30
REVIEW_SCOPE = 'TECHNICAL_INTEREST_POOL_V1'
APPROVAL_POLICY = 'EXECUTABLE_FINANCIAL_APPROVAL_V1'
INDEPENDENT_POLICY = 'INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2'
ANNUAL_POINTS = {"ANNUAL_GROWTH_AND_MARGIN_OBSERVED": 16,
                 "ANNUAL_POSITIVE_MIXED": 11, "ANNUAL_RISK_OR_SLOWDOWN": 5}
INTERIM_POINTS = {"INTERIM_SALES_AND_PROFIT_GROWTH_OBSERVED": 14,
                  "INTERIM_MIXED": 9, "INTERIM_PROFIT_OR_SALES_WEAKENING": 4}

def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def entry_state(low, high, close):
    if not all(finite(v) and v > 0 for v in (low, high, close)) or low >= high:
        return "WATCH"
    if low <= close <= high:
        return "ENTRY_READY"
    return "NEAR_ENTRY" if close > high and (close-high)/close*100 <= 2.0 else "WATCH"

def valid_entry(c, allow_watch=False):
    """Recompute from executable prices; rounded risk labels are never authority."""
    if not isinstance(c, dict) or not c.get("geometry_validated"):
        return False
    if "status" in c and "entry_status" in c and c["status"] != c["entry_status"]:
        return False
    low, high, stop, close, risk, r1 = (c.get(k) for k in
        ("entry_low", "entry_high", "stop_ref", "close", "risk_pct", "r1_ref"))
    if not all(finite(v) and v > 0 for v in (low, high, stop, close, risk, r1)):
        return False
    def tick(p):
        return (1 if p < 2000 else 5 if p < 5000 else 10 if p < 20000 else
                50 if p < 50000 else 100 if p < 200000 else 500 if p < 500000 else 1000)
    r2 = c.get("r2_ref")
    prices = [low, high, stop, r1] + ([r2] if r2 is not None else [])
    if not all(finite(p) and p > 0 and p % tick(p) == 0 for p in prices):
        return False
    if not (stop < low < high and stop < close and r1 > max(high, close)):
        return False
    if r2 is not None and r2 <= r1:
        return False
    actual_risk = (high-stop)/high*100
    return (1.5 <= actual_risk <= 5 and abs(actual_risk-risk) <= .011 and
            c.get("status", c.get("entry_status")) == entry_state(low, high, close) and
            entry_state(low, high, close) in (("ENTRY_READY", "NEAR_ENTRY", "WATCH")
                                              if allow_watch else ("ENTRY_READY", "NEAR_ENTRY")))

def requested_candidates(geometry):
    # Legacy executable-entry scope remains available for compatibility.
    candidates = [c for c in geometry.get("candidates", []) if valid_entry(c)]
    candidates.sort(key=lambda c: (0 if c["status"] == "ENTRY_READY" else 1,
        -float(c.get("opportunity_score") or 0), -float(c.get("score") or 0), c["code"]))
    return candidates[:FINANCIAL_CANDIDATE_LIMIT]

def financial_review_candidates(geometry):
    """Review technical interest independently of whether an entry exists today.

    Keep the existing API budget and prefer actionable entries before WATCH.
    Geometry failures still cannot enter TOP5 after a financial PASS.
    """
    candidates = list(geometry.get('candidates', []))
    candidates.sort(key=lambda c: (0 if valid_entry(c) and c.get('entry_status')=='ENTRY_READY'
        else 1 if valid_entry(c) else 2, -float(c.get('opportunity_score') or 0),
        -float(c.get('score') or 0), c['code']))
    return candidates[:FINANCIAL_CANDIDATE_LIMIT]

def financial_points(item):
    """Reuse the existing report's /30 annual + interim evidence score."""
    if not isinstance(item, dict):
        return None
    if item.get("financial_model") == "BALANCED_QUALITY_TIMING_V1":
        q = item.get("quality_100", {})
        score = q.get("score")
        return round(score * .3, 4) if finite(score) and 0 <= score <= 100 and q.get("comparison_signature") else None
    annual = ANNUAL_POINTS.get(item.get("financial_quality"))
    interim = INTERIM_POINTS.get(item.get("interim_quality"))
    return annual + interim if annual is not None and interim is not None else None

def classify(item, asof=None):
    """Financial risk is the hard gate; earnings growth/slowdown is a score."""
    if not isinstance(item, dict):
        return "REVIEW_INSUFFICIENT_EVIDENCE"
    if item.get('financial_model')=='BALANCED_QUALITY_TIMING_V1' and item.get('financial_verdict'):
        verdict=item['financial_verdict']
        if verdict=='ERROR' or item.get('financial_evidence_state') in ('API_ERROR','VALIDATION_ERROR'):
            return 'ERROR_FINANCIAL_EVIDENCE'
        if verdict=='QUALIFIED' and asof:
            try:
                day=datetime.strptime(asof,'%Y%m%d').date()
                if any(datetime.strptime(item[key],'%Y-%m-%d').date()>day for key in ('filing_date','interim_filing_date')):
                    return 'ERROR_FINANCIAL_EVIDENCE'
            except (ValueError,KeyError,TypeError):
                return 'ERROR_FINANCIAL_EVIDENCE'
        if verdict=='REJECTED_FINANCIAL_RISK':
            from c3_balanced_financials import rejection_proven
            return 'REJECTED_FINANCIAL_RISK' if rejection_proven(item,asof) else 'ERROR_FINANCIAL_EVIDENCE'
        if verdict=='REVIEW_REQUIRED':
            return 'REVIEW_INSUFFICIENT_EVIDENCE'
        if verdict!='QUALIFIED':
            return 'ERROR_FINANCIAL_EVIDENCE'
    # An exclusion is meaningful only after its underlying evidence is valid.
    # Missing/API-failed statements must never become ordinary financial CASH.
    if item.get("financial_evidence_complete") is not True:
        return "REVIEW_INSUFFICIENT_EVIDENCE"
    if item.get("financial_model") == "BALANCED_QUALITY_TIMING_V1":
        risk = item.get("risk_assessment", {})
        if risk.get("state") not in ("PASS", "FAIL") or risk.get("mandatory_missing"):
            return "REVIEW_INSUFFICIENT_EVIDENCE"
        if (risk.get("state") == "PASS") != bool(item.get("financial_risk_gate_pass")):
            return "REVIEW_INSUFFICIENT_EVIDENCE"
    if item.get("annual_status") != "DATED_ANNUAL_RESEARCH_ONLY" or not item.get("filing_date"):
        return "REVIEW_INSUFFICIENT_EVIDENCE"
    if item.get("interim_status") != "DATED_INTERIM_YTD_RESEARCH_ONLY" or not item.get("interim_filing_date"):
        return "REVIEW_INSUFFICIENT_EVIDENCE"
    if financial_points(item) is None:
        return "REVIEW_INSUFFICIENT_EVIDENCE"
    if asof:
        try:
            day = datetime.strptime(asof, "%Y%m%d").date()
            if any(datetime.strptime(item[k], "%Y-%m-%d").date() > day
                   for k in ("filing_date", "interim_filing_date")):
                return "REVIEW_INSUFFICIENT_EVIDENCE"
        except (ValueError, TypeError):
            return "REVIEW_INSUFFICIENT_EVIDENCE"
    if not item.get("financial_risk_gate_pass") or item.get("exclusion_reasons"):
        return "REVIEW_FAILED_FINANCIAL_GATE"
    return "QUALIFIED_BASIC_FINANCIAL_RISK"

def attach_support_evidence(geometry, pool):
    """Attach original candles only for a missing-support decision; never alter prices."""
    if geometry.get('schema')=='C3_NEXTGEN_OPERATING_V2':
        from c3_nextgen_operating import attach_and_verify
        return attach_and_verify(geometry,pool)
    if geometry.get('asof')!=pool.get('asof'):
        raise ValueError('SUPPORT_SOURCE_DATE_MISMATCH')
    sources={c['code']:c for c in pool.get('candidates',[])}
    if len(sources)!=len(pool.get('candidates',[])):
        raise ValueError('SUPPORT_SOURCE_DUPLICATE_CODE')
    rows=[]
    for candidate in geometry.get('candidates',[]):
        row=dict(candidate)
        if 'NO_NEARBY_CONFIRMED_SUPPORT' in row.get('rejection_reasons',[]) and row['code'] in sources:
            row['support_search_bars']=sources[row['code']].get('bars')
        rows.append(row)
    return {**geometry,'candidates':rows}


def approval_scope(c, asof=None):
    """Prove today's non-entry from prices; an uncomputed chart is not CASH.

    This never changes a range, stop or proximity threshold. Rejected-stop
    evidence is the existing executable structural stop, retained for audit.
    """
    if isinstance(c,dict) and c.get('nextgen_schema')=='C3_NEXTGEN_OPERATING_V2':
        if c.get('nextgen_recomputed') is not True:
            return dict(required=False,verified=False,reason='NG_ORIGINAL_CANDLES_NOT_RECOMPUTED')
        if valid_entry(c):return dict(required=True,verified=True,reason='NG_EXECUTABLE_ENTRY')
        if c.get('structure_watch_verified') and c.get('entry_status')=='WATCH':
            return dict(required=False,verified=True,reason='NG_STRUCTURE_WATCH_NOT_BUY_APPROVAL')
    if valid_entry(c):return dict(required=True,verified=True,reason='EXECUTABLE_ENTRY')
    if valid_entry(c,allow_watch=True):
        return dict(required=False,verified=True,reason='WATCH_OUTSIDE_EXISTING_ENTRY_GATE')
    result=dict(required=False,verified=False,reason='TECHNICAL_DISQUALIFICATION_UNVERIFIED')
    if not isinstance(c,dict) or not finite(c.get('close')) or c['close']<=0:return result
    if c.get('geometry_validated') is not False or c.get('status') not in ('PASS_RISK_GEOMETRY','REJECTED'):
        return result
    reasons=c.get('rejection_reasons',[])
    bars=c.get('support_search_bars')
    if ('NO_NEARBY_CONFIRMED_SUPPORT' in reasons and isinstance(bars,list) and len(bars)==60
        and asof and finite(c.get('atr14')) and c['atr14']>0
        and c.get('pivot_support') is None and all(c.get(k) is None for k in ('entry_low','entry_high','stop_ref'))):
        try:
            dates=[b['date'] for b in bars]
            if dates!=sorted(set(dates)) or dates[-1]!=asof:raise ValueError('SUPPORT_BAR_DATE')
            for bar in bars:
                datetime.strptime(bar['date'],'%Y%m%d')
                if not all(finite(bar.get(k)) and bar[k]>0 for k in ('open','high','low','close','volume')):
                    raise ValueError('SUPPORT_BAR_VALUE')
                if not bar['low']<=min(bar['open'],bar['close'])<=max(bar['open'],bar['close'])<=bar['high']:
                    raise ValueError('SUPPORT_OHLC_ORDER')
            if bars[-1]['close']!=c['close']:raise ValueError('SUPPORT_CLOSE_MISMATCH')
            from c3_entry_geometry import audit_archived_zone
            proof=audit_archived_zone(c,bars)
            if proof['pivot_support'] is None and proof['rejection_reason']=='NO_NEARBY_CONFIRMED_SUPPORT':
                return dict(required=False,verified=True,reason='NO_SUPPORT_RECOMPUTED_FROM_60_VALID_BARS',
                    ma20=proof['ma20'],atr14=proof['atr14'],source_session_count=60,
                    source_bars_sha256=hashlib.sha256(json.dumps(bars,sort_keys=True,separators=(',',':')).encode()).hexdigest())
        except (ValueError,KeyError,TypeError,IndexError):
            pass
    low=c.get('attempted_entry_low',c.get('entry_low'))
    high=c.get('attempted_entry_high',c.get('entry_high'))
    if ('EMPTY_ENTRY_INTERSECTION' in reasons or 'NO_EXECUTABLE_TICK_INTERVAL' in reasons) and all(
        finite(p) and p>0 for p in (low,high)) and low>=high:
        return dict(required=False,verified=True,reason='EMPTY_EXECUTABLE_ENTRY_INTERVAL',low=low,high=high)
    # Prove the existing ATR distance rejection without promoting it to WATCH.
    if reasons == ['ENTRY_TOO_FAR_FROM_CLOSE']:
        atr=c.get('atr14')
        stop=c.get('rejected_structural_stop_ref')
        close=c['close']
        if all(finite(p) and p>0 for p in (low,high,stop,atr)) and stop<low<high<close:
            def tick(p):
                return (1 if p < 2000 else 5 if p < 5000 else 10 if p < 20000 else
                        50 if p < 50000 else 100 if p < 200000 else 500 if p < 500000 else 1000)
            risk=(high-stop)/high*100
            if (all(p%tick(p)==0 for p in (low,high,stop)) and
                finite(c.get('risk_pct')) and 1.5<=risk<=5 and
                abs(risk-c['risk_pct'])<=.011 and high<close-1.5*atr):
                return dict(required=False,verified=True,reason='EXACT_ENTRY_TOO_FAR_FROM_CLOSE',
                            high=high,close=close,atr14=atr,structural_stop=stop,risk_pct=risk)
    low,high=c.get('entry_low'),c.get('entry_high')
    stop=c.get('rejected_structural_stop_ref',c.get('stop_ref'))
    if ('RISK_ABOVE_5PCT' in reasons and all(finite(p) and p>0 for p in (low,high,stop)) and
        stop<low<high and finite(c.get('risk_pct'))):
        from c3_entry_geometry import tick
        risk=(high-stop)/high*100
        if all(p%tick(p)==0 for p in (low,high,stop)) and risk>5 and abs(risk-c['risk_pct'])<=.011:
            return dict(required=False,verified=True,reason='EXACT_STRUCTURAL_RISK_ABOVE_5PCT',
                        high=high,structural_stop=stop,risk_pct=risk)
    return result


def select_approval_scoped(geometry, financial):
    """Observe the full interest pool; require financial PASS only to buy.

    Use the unchanged selector/ranking on the executable subset, preserve every
    observed financial verdict, and retain the former conservative comparison.
    """
    previous={**financial,'aggregate_policy':'ISOLATED_ISSUER_FAILURES_V1'}
    baseline=select(geometry,previous)
    candidates=geometry.get('candidates',[])
    scope={c['code']:approval_scope(c,geometry.get('asof')) for c in candidates if isinstance(c,dict) and c.get('code')}
    required={code for code,s in scope.items() if s['required']}
    unknown=[code for code,s in scope.items() if not s['verified']]
    rows=financial.get('researched',[])+financial.get('excluded',[])
    requested={c['code'] for c in financial_review_candidates(geometry)}
    covered=[r.get('ticker') for r in rows if isinstance(r,dict)]
    coverage_ok=len(covered)==len(set(covered)) and set(covered)==requested
    integrity_error=any(r.get('financial_model')!='BALANCED_QUALITY_TIMING_V1' or
        r.get('financial_evidence_state')=='VALIDATION_ERROR' or
        any(term in str(r.get('error','')) for term in ('MISMATCH','INTEGRITY','CORRUPT','FUTURE','CONFLICT')) or
        r.get('error') in ('TypeError','KeyError','AttributeError','IndexError','NameError','RuntimeError') or
        any(e.get('http_status') in (401,403,429) for e in r.get('source_observations',[])) for r in rows)
    integrity_error=integrity_error or any(baseline.get('financial_classifications',{}).get(r.get('ticker'))==
        'ERROR_FINANCIAL_EVIDENCE' and r.get('financial_verdict')!='ERROR' for r in rows)
    system_error=(baseline.get('shared_system_error') or integrity_error or not coverage_ok or
        financial.get('asof')!=geometry.get('asof') or baseline.get('status')=='ERROR_ENTRY_GEOMETRY')
    effective={**previous,'researched':[r for r in financial.get('researched',[]) if r.get('ticker') in required],
               'excluded':[r for r in financial.get('excluded',[]) if r.get('ticker') in required]}
    classes=baseline.get('financial_classifications',{})
    relevant=[classes.get(code) for code in required]
    effective['status']=('NO_CANDIDATES' if not required else 'ERROR' if 'ERROR_FINANCIAL_EVIDENCE' in relevant
        else 'REVIEW_REQUIRED' if any(x in (None,'REVIEW_INSUFFICIENT_EVIDENCE') for x in relevant)
        else 'PARTIAL_OR_FAILED_FINANCIAL_GATE' if any(x!='QUALIFIED_BASIC_FINANCIAL_RISK' for x in relevant)
        else 'FINANCIAL_RESEARCH_GATE_PASSED')
    result=select({**geometry,'candidates':[c for c in candidates if c['code'] in required]},effective)
    # Root/API/identity failures remain global, including on a rejected chart.
    override=('ERROR' if system_error else 'HOLD_DATA_INCOMPLETE' if unknown else
              'HOLD_FINANCIAL_UNVERIFIED' if required-set(covered) else None)
    if override:
        result.update(operational_status=override,status='ERROR_FINANCIAL_EVIDENCE' if override=='ERROR' else 'REVIEW_REQUIRED',
            decision='ERROR' if override=='ERROR' else 'REVIEW_REQUIRED',selected=[],signals=[],selected_count=0,
            coverage_complete=False)
    for key in ('financial_classifications','financial_verdicts','financial_decision_counts','financial_pass_count',
                'review_count','excluded_count','issuer_error_codes','all_interest_financial_complete',
                'financial_requested_count','financial_unreviewed_candidate_count','financial_interest_budget_deferred_count',
                'financial_budget_deferred_count','watch_count'):
        result[key]=baseline[key]
    pending={code for code,value in classes.items() if value in ('REVIEW_INSUFFICIENT_EVIDENCE','ERROR_FINANCIAL_EVIDENCE')}
    result.update(aggregate_policy=APPROVAL_POLICY,technical_approval_scope=scope,
        approval_required_codes=sorted(required),approval_required_count=len(required),
        approval_financial_complete=not bool((required & pending)|(required-set(covered))) and not system_error and not unknown
            and result.get('operational_status')!='ERROR',
        approval_financial_evidence_status=effective['status'],
        financial_evidence_status=financial.get('status'),financial_observation_coverage_complete=coverage_ok,
        nonblocking_financial_unverified_codes=sorted(pending-required) if not system_error else [],
        technical_scope_unverified_codes=unknown,shared_system_error=bool(system_error),
        comparison_conservative_operational_status=baseline['operational_status'])
    return result


def independent_transport_failure(item, rows):
    """Isolate only an observed issuer transport failure with same-endpoint success.

    Authentication/rate limits, unknown exceptions, identity or original-data
    failures are never downgraded into issuer-local missing evidence.
    """
    if item.get('error') not in ('TimeoutError','URLError','ConnectionError','ConnectionResetError'):
        return False
    errors=[e for e in item.get('source_observations',[]) if e.get('state')=='ERROR']
    if not errors or any(e.get('http_status') not in (None,408,500,502,503,504) for e in errors):return False
    for event in errors:
        if not event.get('endpoint'):return False
        if not any(other.get('ticker')!=item.get('ticker') and classify(other)=='QUALIFIED_BASIC_FINANCIAL_RISK' and
            any(e.get('endpoint')==event['endpoint'] and (e.get('state')=='FETCH' and e.get('api_status')=='000'
                or e.get('state')=='HIT' and bool(e.get('sha256'))) for e in other.get('source_observations',[])) for other in rows):
            return False
    return True


def selection_approval_complete(selection):
    if selection.get('aggregate_policy')!=INDEPENDENT_POLICY:return selection.get('coverage_complete') is True
    selected=selection.get('selected',[])
    codes=[c.get('code') for c in selected]
    return (selection.get('selection_approval_complete') is True and selection.get('selected_financial_complete') is True
        and selection.get('financial_observation_coverage_complete') is True and not selection.get('shared_system_error')
        and not selection.get('technical_scope_unverified_codes') and len(codes)==len(set(codes))<=5
        and all(selection.get('financial_verdicts',{}).get(code)=='PASS' for code in codes))


def validate_selection_approval(selection, geometry, financial, pool):
    """A new approval flag is evidence only when reproduced from original inputs."""
    if selection.get('aggregate_policy')!=INDEPENDENT_POLICY:return selection_approval_complete(selection)
    expected=select(attach_support_evidence(geometry,pool),financial)
    if expected!=selection:raise ValueError('INDEPENDENT_SELECTION_SOURCE_MISMATCH')
    return selection_approval_complete(expected)


def select_independently(geometry, financial):
    """Approved issuer-level scope; financial criteria and ranking are unchanged."""
    observed=select_approval_scoped(geometry,{**financial,'aggregate_policy':APPROVAL_POLICY})
    rows=financial.get('researched',[])+financial.get('excluded',[])
    classes=observed.get('financial_classifications',{})
    approved={code for code,value in classes.items() if value=='QUALIFIED_BASIC_FINANCIAL_RISK'}
    errors=[r for r in rows if classes.get(r['ticker'])=='ERROR_FINANCIAL_EVIDENCE']
    unexplained=[r['ticker'] for r in errors if not independent_transport_failure(r,rows)]
    dated_sources_valid=True
    for row in rows:
        for key in ('filing_date','interim_filing_date'):
            if row.get(key):
                try:
                    if datetime.strptime(row[key],'%Y-%m-%d').date()>datetime.strptime(geometry['asof'],'%Y%m%d').date():
                        dated_sources_valid=False
                except (ValueError,TypeError):dated_sources_valid=False
    system_error=bool(observed.get('shared_system_error') or unexplained or not dated_sources_valid)
    data_hold=bool(observed.get('technical_scope_unverified_codes'))
    ng_budget_pending=(geometry.get('schema')=='C3_NEXTGEN_OPERATING_V2'
        and bool(observed.get('financial_budget_deferred_count',0)))
    subset={**geometry,'candidates':[c for c in geometry.get('candidates',[]) if c['code'] in approved]}
    effective={**financial,'aggregate_policy':'ISOLATED_ISSUER_FAILURES_V1',
        'researched':[r for r in financial.get('researched',[]) if r['ticker'] in approved],
        'excluded':[r for r in financial.get('excluded',[]) if r['ticker'] in approved],
        'status':'FINANCIAL_RESEARCH_GATE_PASSED' if approved else 'NO_CANDIDATES'}
    result=select(subset,effective)
    # An unreviewed executable entry prevents an empty-pool CASH conclusion.
    # It does not revoke independently verified PASS issuers already selected.
    if ng_budget_pending and not result.get('selected'):data_hold=True
    if system_error or data_hold:
        result.update(operational_status='ERROR' if system_error else 'HOLD_DATA_INCOMPLETE',
            status='ERROR_FINANCIAL_EVIDENCE' if system_error else 'REVIEW_REQUIRED',
            decision='ERROR' if system_error else 'REVIEW_REQUIRED',selected=[],signals=[],selected_count=0)
    for field in ('financial_classifications','financial_verdicts','financial_decision_counts','financial_pass_count',
        'review_count','excluded_count','issuer_error_codes','all_interest_financial_complete','financial_requested_count',
        'financial_unreviewed_candidate_count','financial_interest_budget_deferred_count','financial_budget_deferred_count',
        'watch_count','technical_approval_scope','approval_required_codes','approval_required_count','approval_financial_complete',
        'financial_evidence_status','financial_observation_coverage_complete','nonblocking_financial_unverified_codes',
        'technical_scope_unverified_codes','coverage_complete'):
        result[field]=observed.get(field)
    selected_ok=not system_error and not data_hold and all(classes.get(c['code'])=='QUALIFIED_BASIC_FINANCIAL_RISK' for c in result['selected'])
    pending={code for code,value in classes.items() if value in ('REVIEW_INSUFFICIENT_EVIDENCE','ERROR_FINANCIAL_EVIDENCE')}
    pending.update(set(observed.get('technical_approval_scope',{}))-set(classes))
    result.update(aggregate_policy=INDEPENDENT_POLICY,selected_financial_complete=selected_ok,
        selection_approval_complete=selected_ok and result.get('operational_status') in ('TOP5_READY','CASH_NO_ELIGIBLE'),
        shared_system_error=system_error,unclassified_issuer_error_codes=unexplained,
        financial_unverified_excluded_codes=sorted(pending),
        financial_exclusion_scope='ISSUER_ONLY_UNLESS_SHARED_SYSTEM_OR_INTEGRITY_FAILURE',
        comparison_whole_approval_operational_status=observed['operational_status'],
        comparison_conservative_operational_status=observed['comparison_conservative_operational_status'])
    return result


def select(geometry, financial):
    if financial.get('model')=='BALANCED_QUALITY_TIMING_V1' and financial.get('aggregate_policy')==INDEPENDENT_POLICY:
        return select_independently(geometry,financial)
    if financial.get('model')=='BALANCED_QUALITY_TIMING_V1' and financial.get('aggregate_policy')==APPROVAL_POLICY:
        return select_approval_scoped(geometry,financial)
    asof = geometry.get("asof")
    candidates = geometry.get("candidates", [])
    broad = financial.get('request_scope') == REVIEW_SCOPE
    requested_rows = financial_review_candidates(geometry) if broad else requested_candidates(geometry)
    requested = {c["code"] for c in requested_rows}
    evidence = financial.get("researched", []) + financial.get("excluded", [])
    balanced = financial.get('model')=='BALANCED_QUALITY_TIMING_V1' or any(
        isinstance(x,dict) and x.get('financial_model')=='BALANCED_QUALITY_TIMING_V1' for x in evidence)
    covered = [x.get("ticker") for x in evidence if isinstance(x, dict)]
    coverage_ok = len(covered) == len(set(covered)) and set(covered) == requested
    valid = (financial.get("asof") == asof and (financial.get("status") in ACCEPTED
             or (not requested and financial.get("status") == "NO_CANDIDATES"))
             and coverage_ok)
    classifications = {x["ticker"]: classify(x, asof) for x in evidence} if coverage_ok and financial.get('asof')==asof else {}
    isolated = balanced and financial.get('aggregate_policy')=='ISOLATED_ISSUER_FAILURES_V1'
    shared_codes={'010','011','012','020','800','900','901'}
    shared_error=bool(financial.get('error')) or any(
        str(event.get('api_status')) in shared_codes for item in evidence
        for event in item.get('source_observations',[])) or any(
        any(word in str(item.get('error','')) for word in ('CACHE_INTEGRITY','OBSERVATION_INTEGRITY')) for item in evidence)
    if evidence and all(item.get('financial_evidence_state')=='API_ERROR' for item in evidence):shared_error=True
    review_pending = 'REVIEW_INSUFFICIENT_EVIDENCE' in classifications.values()
    candidate_error = 'ERROR_FINANCIAL_EVIDENCE' in classifications.values()
    valid = valid and not review_pending and not candidate_error
    geometry_error = any(isinstance(c, dict) and c.get("geometry_validated") and
        c.get("status") in ("ENTRY_READY", "NEAR_ENTRY") and not valid_entry(c)
        for c in candidates)
    codes = [c.get('code') for c in candidates if isinstance(c, dict)]
    geometry_error = geometry_error or len(codes) != len(candidates) or len(set(codes)) != len(codes)
    valid = valid and not geometry_error
    qualified = [c for c in requested_rows
                 if valid and valid_entry(c) and classifications.get(c.get("code")) == "QUALIFIED_BASIC_FINANCIAL_RISK"]
    by_ticker = {x["ticker"]: x for x in evidence} if valid else {}
    # Compare the same observed features. General quality gaps must not become
    # a new hard risk veto; reduce to their common feature set where possible.
    signatures = {tuple(by_ticker[c["code"]].get("quality_100", {}).get("comparison_signature", ["LEGACY_30"]))
                  for c in qualified}
    rank_points = {c['code']: financial_points(by_ticker[c['code']]) for c in qualified}
    ranking_coverage = None
    comparability_error = False
    if geometry.get('schema')=='C3_NEXTGEN_OPERATING_V2':
        # Basic risk PASS has already been checked. Financial ranking feature
        # comparability must not veto a technically ranked NG opportunity.
        rank_points={code:(value if finite(value) else 0) for code,value in rank_points.items()}
    if len(signatures) > 1 and geometry.get('schema')!='C3_NEXTGEN_OPERATING_V2':
        common = set.intersection(*(set(s) for s in signatures))
        if not common or any(not common.issubset(by_ticker[c['code']].get('quality_100', {}).get('feature_scores', {})) for c in qualified):
            comparability_error = True
        else:
            ranking_coverage = sorted(common)
            for c in qualified:
                features = by_ticker[c['code']]['quality_100']['feature_scores']
                available = sum(features[name]['weight'] for name in common)
                rank_points[c['code']] = round(sum(features[name]['earned'] for name in common) / available * 30, 4)
    if comparability_error:
        valid = False
        qualified = []
    # Preserve ENTRY_READY priority. Within each state use already-calculated
    # financial quality, then leverage, opportunity and technical strength.
    qualified.sort(key=lambda c: (
        0 if c.get("status") == "ENTRY_READY" else 1,
        -rank_points[c["code"]],
        by_ticker[c["code"]].get("latest_liabilities_to_equity_pct", by_ticker[c["code"]].get("liabilities_to_equity_pct"))
        if finite(by_ticker[c["code"]].get("liabilities_to_equity_pct")) else float("inf"),
        -float(c.get("opportunity_score") or 0),
        -float(c.get("score") or 0), c["code"]))
    if geometry.get('schema')=='C3_NEXTGEN_OPERATING_V2':
        from c3_nextgen_operating import priority
        qualified.sort(key=priority)
    selected = qualified[:5]
    deferred = sum(valid_entry(c) and c['code'] not in requested for c in candidates)
    interest_deferred = max(0, len(candidates)-len(requested)) if broad else 0
    incomplete_cash = valid and ((not selected and deferred > 0) or interest_deferred > 0)
    if incomplete_cash:
        # The existing API budget is unchanged. Unreviewed eligible charts
        # prevent a conclusion that the complete candidate set failed finance.
        valid = False
        selected = []
    unresolved_review = (balanced and (review_pending or isolated and candidate_error) and
                         (not candidate_error or isolated) and not geometry_error and not shared_error and
                         coverage_ok and financial.get('asof')==asof and
                         (financial.get('status')!='ERROR' or isolated))
    unresolved_review = unresolved_review or (broad and incomplete_cash)
    signals = [{"code": c["code"], "signal": "BUY_CONSIDER" if c.get("status") == "ENTRY_READY" else "WAIT_FOR_ENTRY",
                "technical_status": c.get("status"),
                "financial_flag": classifications.get(c["code"])}
               for c in selected]
    operational_status = ('ERROR' if shared_error or (candidate_error and not isolated) or geometry_error or not coverage_ok or
        (financial.get('status') == 'ERROR' and not isolated) else 'HOLD_FINANCIAL_UNVERIFIED'
        if unresolved_review or incomplete_cash else 'ERROR' if not valid else 'TOP5_READY' if selected else 'CASH_NO_ELIGIBLE')
    return {"schema": "C3_TOP5_FINANCE_FIRST_CONDITIONAL_SIGNAL_V3",
            "operational_status": operational_status,
            "financial_request_scope": REVIEW_SCOPE if broad else 'EXECUTABLE_ENTRIES',
            "aggregate_policy": financial.get('aggregate_policy','STRICT_LEGACY_COMPATIBILITY'),
            "issuer_error_codes": [code for code,state in classifications.items() if state=='ERROR_FINANCIAL_EVIDENCE'],
            "shared_system_error": shared_error,
            "all_interest_financial_complete": not review_pending and not candidate_error and coverage_ok,
            "asof": asof, "status": "ERROR_ENTRY_GEOMETRY" if geometry_error else "CONDITIONAL_SIGNALS" if valid else "REVIEW_REQUIRED" if unresolved_review else "ERROR_FINANCIAL_EVIDENCE",
            "financial_evidence_status": "INCOMPARABLE_FINANCIAL_SCORE_COVERAGE" if comparability_error else "INCOMPLETE_FINANCIAL_COVERAGE_BUDGET" if incomplete_cash else financial.get("status"),
            "coverage_complete": coverage_ok and not incomplete_cash,
            "point_in_time_certification_required": False,
            "independent_price_certification_required": False,
            "data_quality_validation_required": True,
            "decision": ("REVIEW_REQUIRED" if unresolved_review else "ERROR" if not valid else "ENTRY_READY" if any(x["signal"] == "BUY_CONSIDER" for x in signals) else ("WAIT_FOR_ENTRY" if selected else "CASH")),
            "trade_approved": False, "user_executes_trades": True,
            "signals": signals,
            "selected": [{"code": c["code"], "name": c.get("name"),
                          "technical_status": c.get("status"),
                          **{k:c.get(k) for k in ('entry_low','entry_high','stop_ref','risk_pct','r1_ref','r2_ref')},
                          **({k:c.get(k) for k in ('plan_id','original_plan','pattern','support_structure',
                              'hypothesis','algorithm_version','source_id')} if c.get('nextgen_schema') else {}),
                          "asof_close": c.get('close'), "entry_valid_until": geometry.get('entry_valid_until'),
                          "financial_quality": by_ticker[c["code"]].get("financial_quality"),
                          "financial_points": financial_points(by_ticker[c["code"]]),
                          **({"financial_ranking_score_100": round(rank_points[c['code']] / .3, 3),
                              "financial_ranking_features": ranking_coverage}
                             if ranking_coverage is not None else {}),
                          **({"financial_model": by_ticker[c["code"]]["financial_model"],
                              "quality_100": by_ticker[c["code"]].get("quality_100"),
                              "risk_flags": by_ticker[c["code"]].get("risk_assessment", {}).get("risk_flags", [])}
                             if by_ticker[c["code"]].get("financial_model") else {}),
                          "financial_flag": classifications.get(c["code"])}
                         for c in selected],
            "financial_classifications": classifications,
            "financial_verdicts": {code: ('PASS' if state=='QUALIFIED_BASIC_FINANCIAL_RISK' else
                'REJECTED_FINANCIAL_RISK' if state in ('REVIEW_FAILED_FINANCIAL_GATE','REJECTED_FINANCIAL_RISK')
                else 'ERROR' if state=='ERROR_FINANCIAL_EVIDENCE' else 'REVIEW_REQUIRED')
                for code,state in classifications.items()},
            "review_count": sum(v.startswith("REVIEW_") for v in classifications.values()),
            "excluded_count": sum(v in ("REVIEW_FAILED_FINANCIAL_GATE","REJECTED_FINANCIAL_RISK") for v in classifications.values()),
            "financial_decision_counts": {'QUALIFIED':sum(v=='QUALIFIED_BASIC_FINANCIAL_RISK' for v in classifications.values()),
                'REJECTED_FINANCIAL_RISK':sum(v in ('REVIEW_FAILED_FINANCIAL_GATE','REJECTED_FINANCIAL_RISK') for v in classifications.values()),
                'REVIEW_REQUIRED':sum(v=='REVIEW_INSUFFICIENT_EVIDENCE' for v in classifications.values()),
                'ERROR':sum(v=='ERROR_FINANCIAL_EVIDENCE' for v in classifications.values())},
            "slowdown_flag_count": sum(bool(x.get("recent_slowdown_flag")) for x in by_ticker.values()),
            "watch_count": sum(not valid_entry(c) and c.get('geometry_validated') is True for c in candidates),
            "financial_pass_count": sum(v=='QUALIFIED_BASIC_FINANCIAL_RISK' for v in classifications.values()),
            "selection_priority": ("ENTRY_PATTERN_SUPPORT_RS_STRENGTH" if geometry.get('schema')=='C3_NEXTGEN_OPERATING_V2'
                                   else "ENTRY_STATE_FINANCIAL_QUALITY_LEVERAGE_OPPORTUNITY_STRENGTH"),
            "financial_request_limit": FINANCIAL_CANDIDATE_LIMIT,
            "financial_requested_count": len(requested),
            "financial_unreviewed_candidate_count": len((set(codes) if broad else requested)-set(covered)),
            "financial_budget_deferred_count": deferred,
            "financial_interest_budget_deferred_count": interest_deferred,
            "historical_pit_certified": bool(financial.get("point_in_time_snapshot_verified")),
            "selected_count": len(selected)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--geometry", type=Path, required=True)
    p.add_argument("--financial", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    geometry=json.loads(a.geometry.read_text())
    pool=a.geometry.parent/'qualified_chart_pool.json'
    if pool.is_file():geometry=attach_support_evidence(geometry,json.loads(pool.read_text()))
    result = select(geometry, json.loads(a.financial.read_text()))
    a.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print("FINANCIAL_SELECTION", result["selected_count"], "decision="+result["decision"])

if __name__ == "__main__":
    main()
