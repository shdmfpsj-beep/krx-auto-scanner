"""Offline shadow comparison. Never changes NEXTGEN decisions or delivers orders."""
import argparse
from collections import Counter
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

from evidence_pin import verify_native_evidence
from scanner import CODE, digest_check

OPTIONAL = frozenset({
    'interest_bearing_debt_excluding_leases', 'net_debt_excluding_leases',
    'interest_expense', 'inventory', 'previous_inventory', 'receivables', 'previous_receivables',
    'capex', 'fcf', 'recent_ocf', 'ocf',
})
DIGEST = re.compile(r'[a-f0-9]{64}')

def number(v):
    if type(v) is int:
        return v
    if isinstance(v, str) and re.fullmatch(r'-?\d+', v.replace(',', '')):
        return int(v.replace(',', ''))
    return None

def day(s):
    if not isinstance(s,str) or not re.fullmatch(r'\d{8}|\d{4}-\d{2}-\d{2}',s):
        raise ValueError('INVALID_FILING_DATE')
    return date.fromisoformat(s)

def payload_hash(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,
        separators=(',',':')).encode()).hexdigest()

def issued_capital(entry, ticker_row, part, asof, cutoff):
    """Read exact OpenDART statement vintage, not an inferred share count or market cap."""
    if not isinstance(entry,dict):
        return None
    r=ticker_row
    approved=(r.get('decision_basis') or {})
    sig=approved.get(part+'_sha256')
    receipt=r.get('annual_receipt_no' if part=='annual' else 'interim_receipt_no')
    filing=r.get('filing_date' if part=='annual' else 'interim_filing_date')
    ident=entry.get('identity') or {}
    params=ident.get('params') or {}
    payload=entry.get('payload') or {}
    if (approved.get('source_validated') is not True or not isinstance(sig,str)
            or not DIGEST.fullmatch(sig) or sig!=entry.get('sha256')
            or payload_hash(payload)!=sig or payload.get('status')!='000'
            or ident.get('endpoint')!='fnlttSinglAcntAll.json'
            or not isinstance(receipt,str) or not re.fullmatch(r'\d{14}',receipt)
            or ident.get('receipt')!=receipt or params.get('corp_code')!=r.get('corp_code')
            or params.get('fs_div')!=r.get('statement_division')
            or r.get('statement_division') not in ('CFS','OFS')
            or (params.get('reprt_code')=='11011')!=(part=='annual')):
        return None
    if params.get('reprt_code') not in ('11011','11012','11013','11014'):
        return None
    try:
        seen=datetime.fromisoformat(entry['observed_at'])
        filing_date=day(filing)
        if (seen.tzinfo is None or cutoff.tzinfo is None or seen>cutoff
                or filing_date>=day(asof) or day(receipt[:8])!=filing_date):
            return None
    except (TypeError,ValueError,KeyError):
        return None
    if not isinstance(payload.get('list'),list):
        return None
    rows=[x for x in payload['list'] if x.get('sj_div')=='BS'
          and x.get('account_id')=='ifrs-full_IssuedCapital']
    if (len(rows)!=1 or rows[0].get('rcept_no')!=receipt
            or rows[0].get('currency')!='KRW'):
        return None
    a=number(rows[0].get('thstrm_amount'))
    return a if a is not None and a>0 else None

def cash_risk(row, capital, listing_state=None):
    """Separate financial-statement clearance from unverified market restrictions.

    Listing state is an independently normalized same-session KRX finding.
    The archived KRX daily board prices are not such a finding.
    """
    a=row.get('risk_assessment') or {}
    m=row.get('recent_metrics') or {}
    triage=set(a.get('mandatory_missing') or [])
    blocked=set(a.get('hard_failures') or [])
    soft=triage & OPTIONAL
    pending=triage - soft
    if listing_state=='RESTRICTED':
        blocked.add('KRX_RESTRICTION')
    if (row.get('audit') or {}).get('state')=='FAIL':
        blocked.add('MODIFIED_AUDIT_OR_GOING_CONCERN_RISK')
    note=row.get('note_normalization') or {}
    aud=note.get('audit') or {}
    if aud.get('state')=='FAIL':
        blocked.add('MODIFIED_AUDIT_OR_GOING_CONCERN_RISK')
    if not (note.get('state')=='VALIDATED_ORIGINAL_NOTE_EVIDENCE'
            and all((note.get('identity') or {}).get(k)==row.get(v) for k,v in (
                ('receipt_no','annual_receipt_no'),('ticker','ticker'),
                ('corp_code','corp_code'),('division','statement_division')))
            and aud.get('state')=='PASS' and (row.get('audit') or {}).get('state')=='PASS'):
        pending.add('AUDIT_AND_GOING_CONCERN_UNVERIFIED')
    if (row.get('disclosure_version') or {}).get('attachment_review_required') is True:
        pending.add('AMENDMENT_MATERIALITY_UNVERIFIED')
    for period, eq, debt, cap in (
        ('ANNUAL',number(row.get('equity_krw')),number(row.get('liabilities_krw')),capital[0]),
        ('RECENT',number(m.get('equity')),number(m.get('liabilities')),capital[1]),
    ):
        if eq is None or type(cap) is not int or cap<=0:
            pending.add(period+'_CAPITAL_EVIDENCE_MISSING')
        if eq is not None and (eq<=0 or (cap and 2*eq<=cap)):
            blocked.add(period+'_SEVERE_CAPITAL_IMPAIRMENT')
        if debt is None or debt<0 or eq is None:
            pending.add(period+'_GROSS_LEVERAGE_UNVERIFIED')
        elif eq>0 and debt>3*eq and row.get('sector_profile') not in ('UNKNOWN','FINANCIAL_SPECIAL_MODEL_REQUIRED'):
            blocked.add(period+'_GROSS_LEVERAGE_OVER_EXISTING_CAP')
    if row.get('sector_profile') in (None,'UNKNOWN','FINANCIAL_SPECIAL_MODEL_REQUIRED'):
        pending.add('BASIC_SECTOR_SOLVENCY_EVIDENCE_MISSING')
    if row.get('sector_profile')=='EXCLUDED_PHARMA_BIO':
        blocked.add('PHARMA_BIO_EXCLUDED')
    cur, debt, cash=(number(m.get(k)) for k in ('current_assets','current_liabilities','cash'))
    if any(v is None or v<0 for v in (cur,debt,cash)):
        pending.add('RECENT_LIQUIDITY_UNVERIFIED')
    elif cur<debt:
        pending.add('RECENT_LIQUIDITY_RISK_REVIEW')
    op, prev, recent=(number(row.get('operating_profit_krw')),
                      number((row.get('annual_trend') or {}).get('previous_operating_profit')),
                      number(m.get('operating_profit')))
    if op is None or recent is None or (op<=0 and recent<=0 and prev is None):
        pending.add('LOSS_TREND_UNVERIFIED')
    elif op<=0 and recent<=0 and prev<=0:
        blocked.add('PERSISTENT_OPERATING_LOSSES')
    elif recent<=0:
        pending.add('CURRENT_OPERATING_LOSS_REVIEW')
    if row.get('financial_verdict')=='REJECTED_FINANCIAL_RISK' and not blocked:
        pending.add('EXISTING_HARD_REJECTION_NOT_RECONCILED')
    core=not pending and not blocked
    if listing_state not in ('CLEAR','RESTRICTED'):
        pending.add('KRX_RESTRICTION_STATUS_UNVERIFIED')
    status='FAIL' if blocked else 'REVIEW_REQUIRED' if pending else 'CORE_PASS'
    return {'status':status,'accounting_cleared':core,'pending':sorted(pending),
            'blocked':sorted(blocked),'optional_missing':sorted(soft),'trade_approved':False}

# Exact WORK b754d880 metric-only demotions. Unrecognized flags stay gating.
RESEARCH_LEASE_AND_INTEREST_FLAGS = frozenset({
    'interest_bearing_debt_excluding_leases','net_debt_excluding_leases','interest_expense',
    'interest_coverage','INTEREST_COVERAGE_BELOW_ONE_REVIEW','INTEREST_COVERAGE_ROUNDING_REVIEW',
    'DEBT_SERVICE_MITIGANTS_REVIEW','EBITDA_AND_NET_DEBT_EXCLUDE_LEASE_ADJUSTMENTS',
})

RESEARCH_OPTIONAL_METRIC_FLAGS = frozenset({
    'ANNUAL_GROSS_LEVERAGE_UNVERIFIED','RECENT_GROSS_LEVERAGE_UNVERIFIED',
    'LOSS_TREND_UNVERIFIED','CURRENT_OPERATING_LOSS_REVIEW','RECENT_LIQUIDITY_UNVERIFIED',
    'LOSS_PERSISTENCE_OR_TURNAROUND_EVIDENCE','LOSS_RECOVERY_CONTEXT_REVIEW',
    'roe','roic','roe_pct','roic_pct','per','pbr','PER','PBR','ROE','ROIC',
})
RESEARCH_METRIC_ONLY_VETOES = frozenset({
    'ANNUAL_GROSS_LEVERAGE_OVER_EXISTING_CAP','RECENT_GROSS_LEVERAGE_OVER_EXISTING_CAP',
    'EXISTING_LEVERAGE_CEILING_300PCT','RECENT_EXISTING_LEVERAGE_CEILING_300PCT',
    'PERSISTENT_OPERATING_LOSSES','TWO_ANNUAL_LOSSES_AND_CURRENT_YTD_LOSS',
})


def research_minimal_risk(old, source_validated, archived_verdict, *, archived_hard_failures=None):
    """Only downgrade named metrics; keep official risks and unresolved source gates."""
    pending=set(old['pending'])
    blocked=set(old['blocked'])
    warnings=(pending & RESEARCH_OPTIONAL_METRIC_FLAGS)|(blocked & RESEARCH_METRIC_ONLY_VETOES)
    pending-=RESEARCH_OPTIONAL_METRIC_FLAGS|RESEARCH_LEASE_AND_INTEREST_FLAGS
    blocked-=RESEARCH_METRIC_ONLY_VETOES|RESEARCH_LEASE_AND_INTEREST_FLAGS
    archived_rejection=archived_verdict=='REJECTED_FINANCIAL_RISK'
    reconciled=(archived_rejection and source_validated is True and isinstance(archived_hard_failures,list)
                and bool(archived_hard_failures) and all(isinstance(v,str) and
                v in RESEARCH_METRIC_ONLY_VETOES|RESEARCH_LEASE_AND_INTEREST_FLAGS for v in archived_hard_failures))
    if archived_rejection and not blocked and not reconciled:
        pending.add('PRIOR_HARD_RISK_RECONCILIATION_REQUIRED')
    elif reconciled:
        pending.discard('EXISTING_HARD_REJECTION_NOT_RECONCILED')
    if source_validated is not True:
        pending.add('OFFICIAL_FINANCIAL_SOURCE_UNVERIFIED')
    return old|{'status':'FAIL' if blocked else 'REVIEW_REQUIRED' if pending else 'CORE_PASS',
        'accounting_cleared':not blocked and not (pending-{'KRX_RESTRICTION_STATUS_UNVERIFIED'}),
        'pending':sorted(pending),'blocked':sorted(blocked),
        'optional_missing':sorted((set(old['optional_missing'])|warnings)-RESEARCH_LEASE_AND_INTEREST_FLAGS),
        'prior_core_status':old['status'],'research_archived_veto_reconciled':reconciled,'risk_policy':'WORK_MINIMAL_RISK_SHADOW_V1',
        'trade_approved':False}


def read(z,name,limit=12_000_000):
    members=[i for i in z.infolist() if i.filename==name]
    if len(members)!=1 or members[0].file_size>limit:
        raise ValueError('BAD_ARCHIVED_MEMBER')
    return json.loads(z.read(members[0]))

def indexed(rows,key):
    v={}
    for r in rows:
        k=r[key]
        if not isinstance(k,str) or not CODE.fullmatch(k) or k in v:
            raise ValueError('INVALID_OR_DUPLICATE_ISSUER')
        v[k]=r
    return v

LISTING_FLAGS = ('halted','management_designated','severe_trading_restriction')


def _findings_with_receipts(report, asof):
    """Check scoped references, not the truth of an upstream normalizer's attestation."""
    result={}
    for code,row in indexed(report['rows'],'code').items():
        flags={}
        for kind, evidence in (row.get('evidence') or {}).items():
            if kind not in LISTING_FLAGS or not isinstance(evidence,dict):
                raise ValueError('UNKNOWN_RESTRICTION_EVIDENCE')
            url=urlsplit(evidence.get('official_url') or '')
            raw=evidence.get('raw_response_sha256')
            if (evidence.get('code')!=code or evidence.get('asof')!=asof
                    or type(evidence.get('restricted')) is not bool
                    or evidence.get('query_status')!='EXACT_DAY_EXPLICIT_STATUS'
                    or url.scheme!='https' or url.hostname not in ('data.krx.co.kr','kind.krx.co.kr')
                    or url.username is not None or url.password is not None
                    or not isinstance(raw,str) or not DIGEST.fullmatch(raw)):
                raise ValueError('UNVERIFIED_DATED_CATEGORY_RECEIPT')
            flags[kind]=evidence['restricted']
        if any(flags.values()):
            result[code]='RESTRICTED'
        elif set(flags)==set(LISTING_FLAGS):
            result[code]='CLEAR'
    return result


def listing_evidence(path, sha, asof):
    """A successful price result or a missing status is never clearance."""
    digest_check(path,sha)
    body=json.loads(path.read_text(encoding='utf-8'))
    schema=body.get('schema')
    if (schema not in ('KRX_LISTING_STATUS_RESEARCH_V1','KRX_LISTING_STATUS_RESEARCH_V2')
            or body.get('asof')!=asof
            or body.get('source')!='KRX_OFFICIAL_DATED_LISTING_RESTRICTION_SNAPSHOT'
            or body.get('scope_verified') is not True):
        raise ValueError('UNVERIFIED_DATED_KRX_LISTING_STATUS')
    if schema=='KRX_LISTING_STATUS_RESEARCH_V2':
        return _findings_with_receipts(body,asof)
    # Legacy assertions lack category receipts; preserve positive vetoes only.
    return {k:'RESTRICTED' for k,r in indexed(body['rows'],'code').items()
            if any(r.get(flag) is True for flag in LISTING_FLAGS)}

def same_archived_financial_verdict(published, raw, delivery):
    """Accept only the explicitly corroborated historical QUALIFIED -> PASS mapping."""
    if published == raw.get('financial_verdict'):
        return True
    return (published == 'PASS' and delivery == 'PASS'
            and raw.get('financial_verdict') == 'QUALIFIED'
            and raw.get('financial_decision') == 'PASS'
            and raw.get('financial_evidence_complete') is True
            and raw.get('financial_risk_gate_pass') is True
            and raw.get('exclusion_reasons') == [])


def compare(path, sha, asof, completed_at, listing=None, *, use_research_minimal_risk=False):
    verify_native_evidence(path,sha,asof)
    with ZipFile(path) as z:
        gate=read(z,'financial_pool_gate.json')
        verdict=read(z,'candidate_decisions.json')
        selected=read(z,'financial_selection_research.json')
        execution=read(z,'execution_outcome.json')
        if any(r.get('asof')!=asof for r in (gate,verdict,selected,execution)):
            raise ValueError('FINANCE_DATE_MISMATCH')
        native=indexed(verdict['candidates'],'code')
        results=indexed(gate['researched']+gate['excluded'],'ticker')
        eligible=selected.get('approval_required_codes')
        if (native.keys()!=results.keys() or not isinstance(eligible,list)
                or not set(eligible)<=native.keys()):
            raise ValueError('FINANCE_COHORT_OR_NATIVE_TECH_SCOPE_MISMATCH')
        wanted={h for r in results.values() for key,h in (r.get('decision_basis') or {}).items()
                if key in ('annual_sha256','interim_sha256')}
        cache={}
        for name in z.namelist():
            if not re.fullmatch(r'financial_cache/[a-f0-9]{64}\.json',name):
                continue
            entry=read(z,name)
            sig=entry.get('sha256')
            if sig not in wanted:
                continue
            if sig in cache and cache[sig]!=entry:
                raise ValueError('AMBIGUOUS_DART_VINTAGE')
            cache[sig]=entry
        cutoff=datetime.fromisoformat(completed_at)
        start=datetime.fromisoformat(gate['collection_time_utc'])
        expiry=datetime.fromisoformat(read(z,'receipt.json')['entry_valid_until'])
        if not all(t.tzinfo is not None for t in (cutoff,start,expiry)) or not start<=cutoff<expiry:
            raise ValueError('NATIVE_COMPLETION_CUTOFF_MISMATCH')
        changes=[]
        delivery_verdicts=selected.get('financial_verdicts')
        for k,r in results.items():
            delivery=delivery_verdicts.get(k) if isinstance(delivery_verdicts,dict) else None
            if not same_archived_financial_verdict(native[k]['financial_verdict'],r,delivery):
                raise ValueError('FINANCIAL_VERDICT_SCOPE_MISMATCH')
            caps=tuple(issued_capital(cache.get((r.get('decision_basis') or {}).get(key+'_sha256')),
                r,key,asof,cutoff) for key in ('annual','interim'))
            a=cash_risk(r,caps,(listing or {}).get(k))
            if use_research_minimal_risk:
                a=research_minimal_risk(a,(r.get('decision_basis') or {}).get('source_validated'),
                                        native[k]['financial_verdict'],
                                        archived_hard_failures=(r.get('risk_assessment') or {}).get('hard_failures'))
            changes.append(a|{'code':k,'name':native[k]['name'],
                'old_status':native[k]['financial_verdict'],'technical_eligible':k in eligible})
    digest_check(path,sha)
    by_status=Counter(r['status'] for r in changes)
    original=Counter(r['old_status'] for r in changes)
    original_groups={k:len(execution['delivery_channels'][k]['images']) for k in ('top5','watch5','review')}
    return {'schema':'ULTIMATE_CORE_FINANCE_RESEARCH_V1','asof':asof,
        'original_counts':dict(original),'shadow_counts':dict(by_status),
        'accounting_cleared':sum(r['accounting_cleared'] for r in changes),
        'technical_eligible':len(eligible),'new_finance_pass':sum(r['status']=='CORE_PASS' and r['old_status']!='PASS' for r in changes),
        'old_delivery_counts':original_groups,'unchanged_delivery_counts':original_groups,
        'research_review_count':by_status['REVIEW_REQUIRED'],'rows':changes,'trade_approved':False}

def add_mobile_summary(page, report):
    """Append a clearly separate shadow finance section without changing any candidate card."""
    asof=day(report['asof']).isoformat()
    if (report.get('schema')!='ULTIMATE_CORE_FINANCE_RESEARCH_V1'
            or report.get('trade_approved') is not False
            or asof+' 종가 기준' not in page or page.count('</main>')!=1
            or 'id="shadow-finance"' in page):
        raise ValueError('UNMATCHED_RESEARCH_PREVIEW')
    old, new=report['original_counts'],report['shadow_counts']
    finance='<section id="shadow-finance"><h2>간소화 재무 심사 · 연구 비교</h2>'
    finance+=f"<p>재무 확인 보류: {old.get('REVIEW_REQUIRED',0)}건 → {new.get('REVIEW_REQUIRED',0)}건. 신규 재무 통과 {report['new_finance_pass']}건. 중대한 위험 차단 {new.get('FAIL',0)}건.</p>"
    finance+=f"<p>{report['accounting_cleared']}건은 보관 재무자료에서 핵심 위험 검토를 통과했지만, 기준일 거래정지·관리종목 등 KRX 제한 상태가 확인되기 전에는 매수 승인으로 보지 않습니다.</p>"
    finance+=f"<p>기존 기술 기준 매수 적격 {report['technical_eligible']}건. 기존 TOP5·WATCH·REVIEW 전달 목록과 실전 운영은 변경하지 않았습니다.</p></section>"
    return page.replace('</main>',finance+'</main>',1)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--asof',required=True)
    a.add_argument('--native',nargs=2,required=True,metavar=('ZIP','SHA256'))
    a.add_argument('--completed-at',required=True,help='Verified original Actions top5 completion instant')
    a.add_argument('--listing',nargs=2,metavar=('DATED_KRX_JSON','SHA256'))
    a.add_argument('--preview',nargs=3,metavar=('EXACT_DATE_HTML','SHA256','OUTPUT_HTML'))
    a.add_argument('--out',type=Path,required=True)
    p=a.parse_args()
    listings=listing_evidence(Path(p.listing[0]),p.listing[1],p.asof) if p.listing else None
    report=compare(Path(p.native[0]),p.native[1],p.asof,p.completed_at,listings)
    if p.preview:
        src,pin,dest=p.preview
        digest_check(Path(src),pin)
        with Path(dest).open('x',encoding='utf-8') as f:
            f.write(add_mobile_summary(Path(src).read_text(encoding='utf-8'),report))
    with p.out.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)

if __name__=='__main__':
    main()
