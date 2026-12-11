"""Export only receipt-bound public statement rows, not the DART cache or keys."""
import json
from datetime import date, datetime
from pathlib import Path
import re
from work_krx_financial_resume import digest, atomic

ACCOUNTS = {
    'BS': {'ifrs-full_IssuedCapital'},
    'IS': {'ifrs-full_Revenue', 'ifrs-full_ProfitLoss', 'dart_OperatingIncomeLoss',
           'ifrs-full_BasicEarningsLossPerShare'},
    'CIS': {'ifrs-full_Revenue', 'ifrs-full_ProfitLoss', 'dart_OperatingIncomeLoss',
            'ifrs-full_BasicEarningsLossPerShare'},
}
FIELDS = ('rcept_no','sj_div','account_id','currency','thstrm_amount','thstrm_add_amount',
          'frmtrm_amount','frmtrm_q_amount','frmtrm_add_amount','bfefrmtrm_amount')
NUM = re.compile(r'[-+]?\d+(?:\.\d+)?')

def statement(record, row, part, asof, cutoff):
    basis=row.get('decision_basis') or {}
    sig=basis.get(part+'_sha256')
    ident=record.get('identity') or {}; params=ident.get('params') or {}
    payload=record.get('payload') or {}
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
                reduced[k]=v
        rows.append(reduced)
    capital=[r for r in rows if r['account_id']=='ifrs-full_IssuedCapital' and r['sj_div']=='BS']
    cap=capital[0].get('thstrm_amount') if len(capital)==1 else None
    return dict(receipt=receipt,source_sha256=sig,observed_at=observed.isoformat(),
                filing_date=filing,corp_code=params['corp_code'],statement_division=params['fs_div'],
                report_code=params['reprt_code'],source_row_count=len(payload['list']),
                rows=rows,issued_capital_krw=int(cap) if cap and re.fullmatch(r'[1-9]\d*',cap) else None)

def export(fin, cache, out, cutoff):
    # Only records actually observed in this work run; no API requests.
    wanted={h for r in fin['researched']+fin['excluded']
            for k,h in (r.get('decision_basis') or {}).items() if k in ('annual_sha256','interim_sha256')}
    records={}
    for f in sorted(Path(cache).glob('observations/*/*.json')):
        try:
            rec=json.loads(f.read_text())
            if rec.get('sha256') in wanted:
                records.setdefault(rec['sha256'],[]).append(rec)
        except (OSError,ValueError,TypeError):
            continue
    results=[]
    for row in fin['researched']+fin['excluded']:
        parts={}
        for part in ('annual','interim'):
            sig=(row.get('decision_basis') or {}).get(part+'_sha256')
            evidence=[s for r in records.get(sig,[]) if (s:=statement(r,row,part,fin['asof'],cutoff))]
            parts[part]=max(evidence,key=lambda r:r['observed_at']) if evidence else None
        results.append(dict(code=row['ticker'],**parts))
    result=dict(schema='WORK_DART_REDUCED_PUBLIC_EVIDENCE_V1',asof=fin['asof'],rows=results,
                trade_approved=False,raw_payload_exported=False,independent_raw_verification_required=True)
    atomic(Path(out),result)
    return result
