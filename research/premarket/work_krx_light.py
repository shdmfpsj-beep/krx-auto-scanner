"""WORK finance V1. Scores are optional. Observations do not authorize trading."""
import json, re
from datetime import date, datetime
from pathlib import Path
from work_krx_public_evidence import statement

METRICS = ('sales_ytd','op_ytd','sales_q','op_q','positive_margin')
DEBT = {'interest_bearing_debt_excluding_leases','interest_expense'}
WARN = {'EXISTING_LEVERAGE_CEILING_300PCT','RECENT_EXISTING_LEVERAGE_CEILING_300PCT',
        'TWO_ANNUAL_LOSSES_AND_CURRENT_YTD_LOSS'}
RETIRED = DEBT | {'SECTOR_MODEL_REQUIRED','INSURANCE_SPECIAL_MODEL_REQUIRED',
    'RECENT_LIQUIDITY_MITIGANTS_REVIEW','CONTRACT_RECEIVABLES_AND_UNBILLED_WORK',
    'LOSS_PROVISIONS_AND_ORDER_BACKLOG_QUALITY','PF_AND_CONTINGENT_GUARANTEES'}
QUARTER = {'11013':1,'11012':2,'11014':3,'11011':4}

def value(rows, key, field):
    values = {r[field] for r in rows if r['account_id']==key and r.get(field) is not None}
    if len(values)!=1:
        return None
    v = values.pop()
    return int(v) if re.fullmatch(r'[-+]?\d+',v) else None

def amounts(doc, account, previous=None):
    """Current/prior YTD and standalone quarter. No annual totals as Q4."""
    q=QUARTER[doc['report_code']]
    def get(d,k):
        return value(d['rows'],account,k)
    keys=('thstrm_amount','frmtrm_amount') if q==4 else ('thstrm_add_amount','frmtrm_add_amount')
    y=[get(doc,k) for k in keys]
    s=[None,None] if q==4 else [get(doc,k) for k in ('thstrm_amount','frmtrm_q_amount')]
    if q==1:
        y=[None if a is not None and b is not None and a!=b else
           a if a is not None else b for a,b in zip(y,s)]
        s=y.copy()
    if q>1 and previous and QUARTER[previous['report_code']]==q-1 and all(
        doc.get(k) and doc[k]==previous.get(k) for k in ('fiscal_year','corp_code','statement_division','closing_month')):
        for i,k in enumerate(('thstrm_add_amount','frmtrm_add_amount')):
            prev=get(previous,k)
            if s[i] is None and prev is not None and y[i] is not None:
                s[i]=y[i]-prev
    return y+s

def direction(a,b):
    if a is None or b is None:return None
    if b<=0<a:return 'TURN_PROFIT'
    if a<0<=b:return 'TURN_LOSS'
    if a<0 and b<a:return 'LOSS_NARROWED'
    return 'UP' if a>b else 'FLAT' if a==b else 'DOWN'

def points(doc=None, previous=None, financial=False):
    sales=amounts(doc,'ifrs-full_Revenue',previous) if doc and not financial else [None]*4
    op=amounts(doc,'dart_OperatingIncomeLoss',previous) if doc else [None]*4
    def up(pair,profit):
        a,b=pair
        return None if None in pair else int(a>b and (not profit or a>0))
    one=doc and doc['report_code']=='11013'
    v=[up(sales[:2],False),up(op[:2],True),None if one else up(sales[2:],False),
       None if one else up(op[2:],True),None if None in (sales[2],op[2]) else int(sales[2]>0 and op[2]>0)]
    obs=tuple((k,) for k,n in zip(METRICS,v) if n is not None)
    return dict(points=sum(n for n in v if n is not None) if obs else None,weight=len(obs),
        evidence=obs,criteria=dict(zip(METRICS,v)),sales=sales,operating_profit=op,
        profit_changes=[direction(*op[:2]),direction(*op[2:])])

def verified(raw,row,part,day,now):
    rec=raw.get(part)
    doc=statement(rec,row,part,day,now)
    if not doc:return None
    p=rec['identity']['params']
    if not all(r.get('bsns_year')==p['bsns_year'] and r.get('corp_code')==p['corp_code']
               and r.get('rcept_no')==doc['receipt'] and r.get('reprt_code')==p['reprt_code']
               for r in rec['payload']['list']):return None
    body=row['disclosure_version']['selected_body']
    year=str(row['annual_fiscal_year'])
    m=re.search(r'\((\d{4})\.(\d{2})\)',body['report_nm'])
    if not m or m[1]!=year or body['stock_code']!=row['ticker'] or body['corp_code']!=row['corp_code'] or (
            body['rcept_no']!=row['annual_receipt_no'] or int(p['bsns_year'])!=int(year)+(part=='interim')):
        return None
    # Accept the IFRS operating-profit tag used by brokerages. Conflicting tags stay unknown.
    for item in rec['payload']['list']:
        if (item.get('account_id') in ('ifrs-full_EquityAttributableToOwnersOfParent','ifrs-full_NoncontrollingInterests')
                and item.get('sj_div')=='BS' and item.get('currency')=='KRW'):
            doc['rows'].append(item)
        if (item.get('account_id')=='ifrs-full_ProfitLossFromOperatingActivities'
                and item.get('sj_div') in ('IS','CIS') and item.get('currency')=='KRW'):
            doc['rows'].append(dict(item,account_id='dart_OperatingIncomeLoss'))
    return dict(doc,fiscal_year=p['bsns_year'],closing_month=m[2])

def assess(code,row,raw,day,now):
    r=row or {}
    old=r.get('risk_assessment') or {}
    missing=set(old.get('mandatory_missing',[]))
    warnings=set(r.get('exclusion_reasons',[])) & WARN
    flags=set(missing-RETIRED-{'AUDIT_OPINION_AND_GOING_CONCERN_REVIEW'})
    flags.update(set(old.get('hard_failures',[]))-WARN)
    annual=verified(raw,r,'annual',day,now) if raw else None
    recent=verified(raw,r,'interim',day,now) if raw else None
    if (r.get('disclosure_version') or {}).get('attachment_review_required') or 'ATTACHMENT_AMENDMENT_CONTENT_REVIEW' in flags:
        flags.add('ATTACHMENT_AMENDMENT_CONTENT_REVIEW')
        recent=None
    audit=r.get('audit') or {}
    ev=audit.get('original_document_evidence') or {}
    audit_ok=bool(annual and audit.get('state')==ev.get('state')=='PASS' and
        ev.get('ticker')==code and ev.get('corp_code')==r['corp_code'] and ev.get('receipt_no')==annual['receipt']
        and ev.get('division')==annual['statement_division'] and re.fullmatch('[0-9a-f]{64}',ev.get('sha256','')))
    structured=bool(annual and audit.get('state')=='PASS' and
        audit.get('source_receipt_no')==annual['receipt'] and audit.get('opinions') and
        set(audit['opinions'])=={'적정의견'} and audit.get('going_concern_basis')==
        'ALL_CURRENT_STRUCTURED_EMPHASIS_ROWS_SCREENED_FULL_REPORT_NOT_REVIEWED')
    if not (audit_ok or structured):flags.add('AUDIT_AND_GOING_CONCERN_UNCONFIRMED')
    equity=value(recent['rows'],'ifrs-full_Equity','thstrm_amount') if recent else None
    capital=recent.get('issued_capital_krw') if recent else None
    if not capital or equity is None or equity<capital:flags.add('CAPITAL_REVIEW')
    # Capital comparison is a screen; consolidated total equity cannot clear impairment.
    if not row:flags.add('NO_ISSUER_RECORD')
    previous=None
    if raw and raw.get('preceding'):
        # A derived quarter requires its own receipt and the same issuer, fiscal year and basis.
        prior=raw['preceding']
        if prior.get('row',{}).get('ticker')==code and not prior['row'].get('disclosure_version',{}).get('attachment_review_required'):
            previous=verified(prior['raw'],prior['row'],'interim',day,now)
    aux=points(recent,previous,financial=str(r.get('industry_code',''))[:2] in ('64','65','66'))
    from work_krx_provenance import equity_screen
    period_equity={'annual':equity_screen(annual),'interim':equity_screen(recent)}
    if any(x['state']=='BELOW_CAPITAL_REVIEW' for x in period_equity.values()):flags.add('CAPITAL_REVIEW')
    return dict(code=code,period_equity=period_equity,point_in_time_snapshot_verified=False,old=r.get('financial_verdict','NOT_REVIEWED'),old_missing=sorted(missing),
        retired=sorted(missing&RETIRED),debt_only=bool(missing and missing<=DEBT and not warnings),
        warnings=sorted(warnings),local_flags=sorted(flags),audit_original=audit_ok,audit_structured=structured,
        capital_krw=capital,equity_krw=equity,finance=aux,
        statement={k:recent[k] for k in ('receipt','source_sha256','fiscal_year','closing_month',
             'statement_division','corp_code','report_code')} if recent else None,
        assessment='REVIEW' if flags else 'WARNING' if warnings else 'BASIC_CHECKS_ONLY',
        clearance='INDEPENDENT_CORE_PROOF_REQUIRED')

def cohort(folder,by,codes,day,now):
    path=Path(folder)/'public_statement_evidence.json'
    data=json.loads(path.read_bytes()) if path.exists() else {'asof':day,'trade_approved':False}
    if data['asof']!=day or data['trade_approved'] is not False: raise ValueError('STATEMENT_SCOPE')
    records=data.get('original_statements',[])
    raw={r['code']:r for r in records}
    if len(raw)!=len(records):raise ValueError('DUPLICATE_STATEMENT')
    out={}
    for c in sorted(codes):
        try:out[c]=assess(c,by.get(c),raw.get(c),day,now)
        except (KeyError,TypeError,ValueError,AttributeError) as exc:
            out[c]=assess(c,None,None,day,now)
            out[c]['local_flags'].append('INVALID_RECORD_'+type(exc).__name__)
    return out
