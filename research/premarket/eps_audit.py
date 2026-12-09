"""Read-only CAN SLIM C/A evidence inventory: archived issuer-pinned basic EPS."""
import argparse
from collections import defaultdict
from datetime import datetime
from hashlib import file_digest
import json
from pathlib import Path
import re
from zipfile import ZipFile

from evidence_pin import verify_native_evidence
from swing_core_finance import day, number, payload_hash, read
from ultimate_reality import KST, native_input

BASIC = {'ifrs-full_BasicEarningsLossPerShare','ifrs_BasicEarningsLossPerShare'}
QUARTER = {'11013','11012','11014'}


def verified_eps(entry, issuer, asof, cutoff, annual):
    basis=issuer.get('decision_basis') or {}
    sig=basis.get('annual_sha256' if annual else 'interim_sha256')
    receipt=issuer.get('annual_receipt_no' if annual else 'interim_receipt_no')
    filed=issuer.get('filing_date' if annual else 'interim_filing_date')
    ident=entry.get('identity') or {}
    params=ident.get('params') or {}
    p=entry.get('payload') or {}
    div=issuer.get('statement_division')
    corp=issuer.get('corp_code')
    per=params.get('reprt_code')
    yr=str(params.get('bsns_year'))
    if (basis.get('source_validated') is not True or not sig or entry.get('sha256')!=sig
            or payload_hash(p)!=sig or p.get('status')!='000' or
            ident.get('endpoint')!='fnlttSinglAcntAll.json' or ident.get('receipt')!=receipt
            or not isinstance(receipt,str) or not re.fullmatch(r'\d{14}',receipt) or not corp
            or params.get('corp_code')!=corp or div not in ('CFS','OFS') or params.get('fs_div')!=div
            or (issuer.get('disclosure_version') or {}).get('attachment_review_required') is True
            or not re.fullmatch(r'[0-9]{4}',yr) or int(yr)<1900
            or (annual and (per!='11011' or str(issuer.get('annual_fiscal_year'))!=yr))
            or (not annual and per not in QUARTER)):
        return None
    try:
        ts=datetime.fromisoformat(entry['observed_at'])
        if (ts.utcoffset() is None or cutoff.utcoffset() is None or not
                day(filed)==day(receipt[:8])<day(asof) or
                not day(filed)<=ts.astimezone(KST).date() or ts>cutoff):
            return None
    except (ValueError,TypeError,KeyError):
        return None
    cols=('bfefrmtrm_amount','frmtrm_amount','thstrm_amount') if annual else ('frmtrm_q_amount','thstrm_amount')
    rows={tuple(number(r.get(col)) for col in cols) for r in p.get('list',[])
          if r.get('account_id') in BASIC and r.get('sj_div') in ('IS','CIS')
          and r.get('rcept_no')==receipt and r.get('currency')=='KRW'
          and r.get('corp_code')==corp and r.get('reprt_code')==per and str(r.get('bsns_year'))==yr}
    if len(rows)!=1:
        return None
    series=rows.pop()
    if any(type(v) is not int for v in series):
        return None
    return {'receipt':receipt,'division':div,'year':int(yr),'period':per,'eps':series,
            'measure':'BASIC_EPS_KRW_AS_REPORTED','payload_sha256':sig}


def card(entries, issuer, asof, when):
    def unique(annual):
        sig=(issuer.get('decision_basis') or {}).get('annual_sha256' if annual else 'interim_sha256')
        for e in entries.get(sig,[]):
            out=verified_eps(e,issuer,asof,when,annual)
            if out is not None:
                return out
        return None
    c,a=unique(False),unique(True)
    yoy=None
    if c and c['eps'][0]>0 and c['eps'][1]>0:
        yoy=round(100*(c['eps'][1]/c['eps'][0]-1),8)
    return {'quarter_yoy_pct':yoy,'quarter_evidence':c,'annual_evidence':a,
            'annual_positive_increasing':all(v>0 for v in a['eps']) and a['eps'][0]<a['eps'][1]<a['eps'][2] if a else None,
            'quarterly_acceleration':'PRIOR_COMPARABLE_QUARTER_NOT_ATTESTED',
            'one_offs':'NOT_VERIFIED','rank_applied':False}


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def run(native,sha,asof,completed,report,receipt):
    r=json.loads(receipt.read_bytes()); q=json.loads(report.read_bytes())
    if not (r['report_sha256']==digest(report) and r['source_artifact_sha256']==q['source_sha256']==sha
            and datetime.fromisoformat(r['source_job_completed_at'])==datetime.fromisoformat(completed)
            and r['session']==q['asof']==asof and r['trade_approved'] is q['trade_approved'] is False):
        raise ValueError('REPORT_SOURCE_MISMATCH')
    verify_native_evidence(native,sha,asof)
    with ZipFile(native) as z:
        native_input(z,asof,completed)
        g=read(z,'financial_pool_gate.json')
        issuers={x['ticker']:x for x in g['researched']+g['excluded']}
        selected={x['code']:x for x in q['review']}
        wanted={v for code in selected for k,v in (issuers.get(code,{}).get('decision_basis') or {}).items()
                if k in ('interim_sha256','annual_sha256') and v}
        cache=defaultdict(list)
        for path in z.namelist():
            if re.fullmatch(r'financial_cache/[a-f0-9]{64}\.json',path):
                x=read(z,path)
                if x.get('sha256') in wanted:
                    cache[x['sha256']].append(x)
    return {'asof':asof,'native_source_run':r['source_run_id'],'trade_approved':False,
            'rows':[{'code':code,'name':x['name']}|card(cache,issuers.get(code,{}),asof,datetime.fromisoformat(completed))
                    for code,x in selected.items()]}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('native',type=Path);p.add_argument('sha');p.add_argument('asof');p.add_argument('completed')
    p.add_argument('report',type=Path);p.add_argument('receipt',type=Path)
    print(json.dumps(run(**vars(p.parse_args())),ensure_ascii=False,indent=2))
