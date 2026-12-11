"""Export only receipt-bound public statement rows, not the DART cache or keys."""
import json
from datetime import date, datetime
from pathlib import Path
import re
from work_krx_financial_resume import digest, atomic

ACCOUNTS = {
    'BS': {'ifrs-full_IssuedCapital','ifrs-full_Equity'},
    'IS': {'ifrs-full_Revenue', 'ifrs-full_ProfitLoss', 'dart_OperatingIncomeLoss',
           'ifrs-full_BasicEarningsLossPerShare'},
    'CIS': {'ifrs-full_Revenue', 'ifrs-full_ProfitLoss', 'dart_OperatingIncomeLoss',
            'ifrs-full_BasicEarningsLossPerShare'},
}
FIELDS = ('rcept_no','sj_div','account_id','currency','thstrm_amount','thstrm_add_amount',
          'frmtrm_amount','frmtrm_q_amount','frmtrm_add_amount','bfefrmtrm_amount')
NUM = re.compile(r'[-+]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?')

def statement(record, row, part, asof, cutoff):
    if not isinstance(record,dict):return None
    basis=row.get('decision_basis') or {}
    sig=basis.get(part+'_sha256')
    ident=record.get('identity') or {}
    if not isinstance(ident,dict):return None
    params=ident.get('params') or {}
    payload=record.get('payload') or {}
    if not all(isinstance(x,dict) for x in (basis,ident,params,payload)):return None
    annual=part=='annual'
    receipt=row.get('annual_receipt_no' if annual else 'interim_receipt_no')
    filing=row.get('filing_date' if annual else 'interim_filing_date')
    if (basis.get('source_validated') is not True or not isinstance(sig,str)
            or not re.fullmatch(r'[0-9a-f]{64}',sig) or record.get('sha256')!=sig
            or digest(payload)!=sig or payload.get('status')!='000'
            or ident.get('endpoint')!='fnlttSinglAcntAll.json'
            or not isinstance(receipt,str) or not re.fullmatch(r'\d{14}',receipt)
            or ident.get('receipt')!=receipt or params.get('corp_code')!=row.get('corp_code')
            or params.get('fs_div')!=row.get('statement_division')
            or params.get('fs_div') not in ('CFS','OFS')
            or params.get('reprt_code') not in ('11011','11012','11013','11014')
            or (params['reprt_code']=='11011')!=annual):
        return None
    try:
        observed=datetime.fromisoformat(record['observed_at'])
        if (observed.utcoffset() is None or cutoff.utcoffset() is None or observed>cutoff
                or date.fromisoformat(filing)!=date.fromisoformat(receipt[:8])
                or date.fromisoformat(filing)>=date.fromisoformat(asof)):
            return None
    except (ValueError, TypeError, KeyError):
        return None
    if not isinstance(payload.get('list'),list):
        return None
    rows=[]
    for item in payload['list']:
        if (not isinstance(item,dict) or item.get('rcept_no')!=receipt or item.get('currency')!='KRW'
                or item.get('account_id') not in ACCOUNTS.get(item.get('sj_div'),set())):
            continue
        reduced={k:item[k] for k in FIELDS[:4]}
        for k in FIELDS[4:]:
            v=item.get(k)
            if isinstance(v,str) and NUM.fullmatch(v):
                reduced[k]=v.replace(',','')
        rows.append(reduced)
    capital=[r for r in rows if r['account_id']=='ifrs-full_IssuedCapital' and r['sj_div']=='BS']
    cap=capital[0].get('thstrm_amount') if len(capital)==1 else None
    return dict(receipt=receipt,source_sha256=sig,observed_at=observed.isoformat(),
                filing_date=filing,corp_code=params['corp_code'],statement_division=params['fs_div'],
                report_code=params['reprt_code'],source_row_count=len(payload['list']),
                rows=rows,issued_capital_krw=int(cap) if cap and re.fullmatch(r'[1-9]\d*',cap) else None)

# OpenDART's published response schema: preserve full statement payload only when
# every field is public and the original digest can be independently recomputed.
PUBLIC_FIELDS=frozenset('rcept_no reprt_code bsns_year corp_code sj_div sj_nm account_id account_nm account_detail thstrm_nm thstrm_amount thstrm_add_amount frmtrm_nm frmtrm_amount frmtrm_q_nm frmtrm_q_amount frmtrm_add_amount bfefrmtrm_nm bfefrmtrm_amount ord currency'.split())
PARAMS=frozenset(('corp_code','bsns_year','reprt_code','fs_div'))

def original(record,row,part,asof,cutoff):
    projected=statement(record,row,part,asof,cutoff)
    if projected is None:return None
    ident=record['identity'];params=ident['params'];payload=record['payload']
    if set(params)!=PARAMS or not re.fullmatch(r'\d{4}',str(params['bsns_year'])) or set(payload)-{'status','message','list'}:
        return None
    if not isinstance(payload.get('message',''),str) or len(payload.get('message',''))>200:return None
    if not payload['list'] or not all(isinstance(x,dict) and set(x)<=PUBLIC_FIELDS and
            all(isinstance(v,str) for v in x.values()) and
            all(x.get(k)==v for k,v in [('rcept_no',ident['receipt']),('corp_code',params['corp_code']),('bsns_year',params['bsns_year']),('reprt_code',params['reprt_code'])])
            for x in payload['list']):return None
    if not re.fullmatch(r'\d{8}',str(params['corp_code'])):return None
    return dict(identity=dict(endpoint=ident['endpoint'],receipt=ident['receipt'],params={k:params[k] for k in sorted(PARAMS)}),
                payload=payload,sha256=record['sha256'],observed_at=record['observed_at'])

def cache_records(cache, wanted):
    records={}
    for f in sorted(Path(cache).glob('observations/*/*.json')):
        try:
            rec=json.loads(f.read_text())
            if isinstance(rec,dict) and rec.get('sha256') in wanted:
                records.setdefault(rec['sha256'],[]).append(rec)
        except (OSError,ValueError,TypeError):
            continue
    return records

def preserve(row, asof, cache, sidecar, handoff, cutoff):
    # One issuer, exact selected receipt. Never restore raw data into the native
    # DART cache: this is a read-only evidence handoff, not fresh certification.
    wanted={(row.get('decision_basis') or {}).get(k) for k in ('annual_sha256','interim_sha256')}
    observed=cache_records(cache,wanted)
    existing={}
    if sidecar.is_file():
        try:
            doc=json.loads(sidecar.read_text())
            if doc['asof']==asof and doc['code']==row['ticker'] and isinstance(doc['records'],dict) and digest(doc['records'])==doc['sha256']:
                existing=doc['records']
        except (OSError,ValueError,TypeError,KeyError):pass
    saved={}
    for part in ('annual','interim'):
        sig=(row.get('decision_basis') or {}).get(part+'_sha256')
        candidates=observed.get(sig,[])+([existing[part]] if isinstance(existing.get(part),dict) else [])
        verified=[v for x in candidates if (v:=original(x,row,part,asof,cutoff))]
        if verified:saved[part]=max(verified,key=lambda x:x['observed_at'])
    if saved:
        doc=dict(asof=asof,code=row['ticker'],records=saved,sha256=digest(saved))
        atomic(sidecar,doc);atomic(handoff,doc)
    return len(saved)

def export(fin, cache, out, cutoff, preserved=None):
    # Only actual observations, freshly recorded or receipt-matched preserved; no API requests.
    wanted={h for r in fin['researched']+fin['excluded']
            for k,h in (r.get('decision_basis') or {}).items() if k in ('annual_sha256','interim_sha256')}
    records=cache_records(cache,wanted)
    results=[]
    raw_results=[]
    for row in fin['researched']+fin['excluded']:
        parts={};raw_parts={};saved={}
        if preserved is not None:
            try:
                doc=json.loads((Path(preserved)/(row['ticker']+'.json')).read_text())
                if doc['code']==row['ticker'] and doc['asof']==fin['asof'] and isinstance(doc['records'],dict) and digest(doc['records'])==doc['sha256']:
                    saved=doc['records']
            except (OSError,ValueError,KeyError,TypeError):pass
        for part in ('annual','interim'):
            sig=(row.get('decision_basis') or {}).get(part+'_sha256')
            candidates=records.get(sig,[])+([saved[part]] if isinstance(saved.get(part),dict) else [])
            evidence=[s for r in candidates if (s:=statement(r,row,part,fin['asof'],cutoff))]
            original_evidence=[s for r in candidates if (s:=original(r,row,part,fin['asof'],cutoff))]
            raw_parts[part]=max(original_evidence,key=lambda v:v['observed_at']) if original_evidence else None
            parts[part]=max(evidence,key=lambda r:r['observed_at']) if evidence else None
        results.append(dict(code=row['ticker'],**parts))
        raw_results.append(dict(code=row['ticker'],**raw_parts))
    result=dict(schema='WORK_DART_REDUCED_PUBLIC_EVIDENCE_V1',asof=fin['asof'],rows=results,
                trade_approved=False,raw_payload_exported=any(r['annual'] or r['interim'] for r in raw_results),
                original_statements=raw_results,independent_raw_verification_required=True,
                original_statement_count=sum(bool(r[p]) for r in raw_results for p in ('annual','interim')))
    atomic(Path(out),result)
    return result
