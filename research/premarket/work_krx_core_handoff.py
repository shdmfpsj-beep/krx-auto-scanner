"""Receipt-bound minimal public research handoff; never changes admission/delivery.

Two bounded OpenDART major-account requests (annual and Q3), only when explicitly
enabled. Missing responses remain unknown. Archived observations are not raw
statements or an independent as-of certificate.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
import re
import socket
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

ASOF = '20261210'
FIELDS = {
    'sales': ('IS', {'매출액','수익(매출액)','영업수익','수익'}),
    'operating_profit': ('IS', {'영업이익','영업이익(손실)','영업손익'}),
    'net_income': ('IS', {'당기순이익','당기순이익(손실)','분기순이익','분기순이익(손실)','반기순이익','반기순이익(손실)'}),
    'equity': ('BS', {'자본총계'}),
    'issued_capital': ('BS', {'자본금'}),
}
ACCOUNT_IDS = {'sales':{'ifrs-full_Revenue'},'operating_profit':{'dart_OperatingIncomeLoss'},'net_income':{'ifrs-full_ProfitLoss'},'equity':{'ifrs-full_Equity'}}
ARCHIVE_KEYS = {'sales':'revenue','operating_profit':'operating_profit',
                'net_income':'net_income','equity':'equity'}
PUBLIC = set('rcept_no bsns_year stock_code reprt_code account_nm fs_div fs_nm sj_div sj_nm thstrm_nm thstrm_dt thstrm_amount thstrm_add_amount frmtrm_nm frmtrm_dt frmtrm_amount frmtrm_add_amount bfefrmtrm_nm bfefrmtrm_dt bfefrmtrm_amount ord currency'.split())

def sha(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def integer(v):
    if isinstance(v,str) and re.fullmatch(r'-?\d+',v.replace(',','')):
        return int(v.replace(',',''))
    return None

def identity(row, part):
    receipt=row.get('annual_receipt_no' if part=='annual' else 'interim_receipt_no')
    division=row.get('statement_division')
    year='2025' if part=='annual' else '2026'
    report='11011' if part=='annual' else '11014'
    if not re.fullmatch(r'\d{14}',receipt or '') or receipt[:8]>=ASOF or division not in ('CFS','OFS'):
        return None
    return (row['ticker'], receipt, division, year, report)

def archived(row,part):
    ident=identity(row,part)
    m=row.get('metrics' if part=='annual' else 'recent_metrics') or {}
    basis=row.get('decision_basis') or {}
    sig=basis.get(part+'_sha256')
    if not ident or basis.get('source_validated') is not True or not re.fullmatch('[a-f0-9]{64}',sig or ''):
        return None
    code,receipt,division,year,report=ident
    out={}
    for label,key in ARCHIVE_KEYS.items():
        ev=(m.get('metric_sources') or {}).get(key) or {}
        accounts=ev.get('accounts') or []
        val=m.get(key)
        if ev.get('source_type')!='OPENDART_STATEMENT_API' or ev.get('payload_sha256')!=sig or ev.get('verification_state')!='API_VALUE_AVAILABLE' or not accounts or type(val) is not int:
            continue
        expected_field='thstrm_amount' if part=='annual' or label=='equity' else 'thstrm_add_amount'
        valid=all(a.get('ticker')==code and a.get('corp_code')==row.get('corp_code') and a.get('receipt_no')==receipt
                 and a.get('filing_date')==receipt[:8] and a.get('division')==division and a.get('fiscal_year')==year
                 and a.get('report_code')==report and a.get('unit')=='KRW' and a.get('field')==expected_field
                 and a.get('account_id') in ACCOUNT_IDS[label] and a.get('statement') in ({'BS'} if label=='equity' else {'IS','CIS'})
                 and integer(str(a.get('raw_value','')))==val==a.get('value_krw') for a in accounts)
        if valid: out[label]=val
    return {'receipt':receipt,'filing_date':receipt[:8],'statement_division':division,'period':'FY' if part=='annual' else 'YTD_Q3',
            'values_krw':out,'source_payload_sha256':sig,'source_url':'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+receipt,
            'evidence_state':'ARCHIVED_RECEIPT_BOUND_OBSERVATION_NOT_INDEPENDENT_PIT'}

def normalize(row,part,payload,diagnostics=None):
    ident=identity(row,part)
    if not ident or payload.get('status')!='000' or not isinstance(payload.get('list'),list):
        return None
    code,receipt,division,year,report=ident
    matching=[]
    stats=diagnostics if diagnostics is not None else Counter()
    for a in payload['list']:
        if not isinstance(a,dict): continue
        if a.get('stock_code')!=code:continue
        stats['stock_rows']+=1
        if a.get('rcept_no')!=receipt:stats['receipt_mismatch']+=1;continue
        if a.get('fs_div')!=division:stats['division_mismatch']+=1;continue
        if str(a.get('bsns_year'))!=year or str(a.get('reprt_code'))!=report:stats['period_mismatch']+=1;continue
        if a.get('currency')!='KRW':stats['currency_unverified']+=1;continue
        if a.get('corp_code') not in (None,'',row.get('corp_code')):stats['corp_mismatch']+=1;continue
        # Keep only documented public scalar fields; ignore other transport keys
        # instead of discarding the entire valid row. Never copy an unknown key.
        clean={k:str(v) for k,v in a.items() if k in PUBLIC and type(v) in (str,int)}
        stats['matched_rows']+=1
        matching.append(clean)
    vals={}
    for key,(sj,names) in FIELDS.items():
        field='thstrm_amount' if part=='annual' or sj=='BS' else 'thstrm_add_amount'
        hits={integer(a.get(field)) for a in matching if a.get('sj_div')==sj and a.get('account_nm','').replace(' ','') in names}
        if len(hits)==1 and None not in hits: vals[key]=hits.pop()
    if not vals:return None
    return dict(receipt=receipt,filing_date=receipt[:8],statement_division=division,
        period='FY' if part=='annual' else 'YTD_Q3',values_krw=vals,official_rows=matching,
        rows_sha256=sha(matching),source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+receipt,
        evidence_state='FRESH_OFFICIAL_RECEIPT_MATCH_NOT_INDEPENDENT_PIT',
        latest_amendment_chain_verified=False)

def fetch(part,corps,key):
    if not key or not corps:return {'attempts':0,'status':'NO_KEY_OR_CODES'},{}
    year,report=('2025','11011') if part=='annual' else ('2026','11014')
    url='https://opendart.fss.or.kr/api/fnlttMultiAcnt.json?'+urlencode({
        'crtfc_key':key,'corp_code':','.join(corps),'bsns_year':year,'reprt_code':report})
    try:
        with urlopen(url,timeout=18) as r:
            raw=r.read(8_000_001)
        if len(raw)>8_000_000: return {'attempts':1,'status':'SIZE_LIMIT'},{}
        p=json.loads(raw)
        if not isinstance(p,dict):return {'attempts':1,'status':'INVALID_RESPONSE'},{}
        status=p.get('status')
        return {'attempts':1,'status':status if isinstance(status,str) and re.fullmatch(r'\d{3}',status) else 'INVALID_RESPONSE',
            'observed_at':datetime.now(timezone.utc).isoformat()},p
    except HTTPError as e:
        return {'attempts':1,'status':'HTTP_'+str(e.code)},{}
    except (URLError,TimeoutError,socket.timeout):
        return {'attempts':1,'status':'NETWORK_OR_TIMEOUT'},{}
    except (ValueError,OSError):
        return {'attempts':1,'status':'INVALID_RESPONSE_OR_IO'},{}

def handoff(issuer,manual,payloads,transport):
    assert issuer['asof']==ASOF and issuer['trade_approved'] is False
    items=issuer['researched']+issuer['excluded']
    rows=[]
    for row in items:
        code=row['ticker']; archive={p:archived(row,p) for p in ('annual','interim')}
        diags={p:Counter() for p in ('annual','interim')}
        fresh={p:normalize(row,p,payloads.get(p,{}),diags[p]) for p in ('annual','interim')}
        manual_row=manual if code==manual.get('code') else None
        if manual_row:
            assert manual['asof']==ASOF and manual['trade_approved'] is False and all(identity(row,p)[1]==manual[p]['receipt'] for p in ('annual','interim'))
            for label in ARCHIVE_KEYS:
                old=archive['annual']['values_krw'].get(label)
                if old is not None: assert abs(old-manual['annual'][label]*1_000_000)<1_000_000
            for label in ('sales','operating_profit','net_income'):
                old=archive['interim']['values_krw'].get(label)
                if old is not None:assert old==manual['interim'][label+'_ytd']
            assert abs(archive['interim']['values_krw']['equity']-manual['interim']['equity']*1_000_000)<1_000_000
        rows.append(dict(code=code,name=row['name'],archive=archive,fresh_major_accounts=fresh,
            direct_public_document_observation=manual_row,fresh_match_diagnostics={p:dict(d) for p,d in diags.items()},core_risk_evidence=dict(
               dated_krx_restriction=None,insolvency_event=None,
               status='REVIEW_REQUIRED',
               note='Do not infer clearance from absence or a positive balance sheet.'),
            prior_verdict=row.get('financial_verdict'),trade_approved=False))
    return dict(schema='WORK_CORE_PUBLIC_HANDOFF_V1',asof=ASOF,issuer_count=len(rows),rows=rows,
        archive_period_count=sum(bool(r['archive'][p] and len(r['archive'][p]['values_krw'])==4) for r in rows for p in ('annual','interim')),
        fresh_period_count=sum(bool(r['fresh_major_accounts'][p]) for r in rows for p in ('annual','interim')),
        direct_public_documents=2 if any(r['direct_public_document_observation'] for r in rows) else 0,
        dated_listing_evidence_count=0,transport=transport,
        fresh_response_rows={p:len(payloads.get(p,{}).get('list',[])) if isinstance(payloads.get(p,{}).get('list'),list) else 0 for p in ('annual','interim')},
        krx_requests=0,
        dart_requests=sum(x['attempts'] for x in transport.values()),
        telegram_sends=0,trade_approved=False,production_applied=False)

def main():
    p=argparse.ArgumentParser()
    for q in ('issuer','manual','out'):p.add_argument('--'+q,type=Path,required=True)
    p.add_argument('--fetch',action='store_true')
    a=p.parse_args(); issuer=json.loads(a.issuer.read_bytes()); manual=json.loads(a.manual.read_bytes())
    corps=sorted({r['corp_code'] for r in issuer['researched']+issuer['excluded'] if re.fullmatch(r'\d{8}',r.get('corp_code') or '')})
    key=os.getenv('DART_API_KEY') if a.fetch else None
    transport={}; payloads={}
    for part in ('annual','interim'): transport[part],payloads[part]=fetch(part,corps,key)
    out=handoff(issuer,manual,payloads,transport)
    a.out.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k!='rows'},ensure_ascii=False))

if __name__=='__main__':main()
