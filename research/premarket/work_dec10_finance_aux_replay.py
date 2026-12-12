"""Replay auxiliary finance from the verified WORK 2026-12-10 archive only."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

from ultimate_finance_aux import finance_points
from ultimate_shadow_score import reweight, with_finance

DATE='20261210'
PROOF='26ad93271b8ebd961a27f29b979ee31b86eee079ff46e178aa186ec21ee8b90d'
RAW='af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50'
ACCOUNT_IDS={
    'net_income':('ifrs-full_ProfitLoss','thstrm_amount',{'IS','CIS'}),
    'equity':('ifrs-full_Equity','thstrm_amount',{'BS'}),
    'previous_equity':('ifrs-full_Equity','frmtrm_amount',{'BS'}),
}


def archived_capital(issuer, native, asof):
    """Receipt-normalized historical projection, not independently PIT certified."""
    metrics=issuer.get('metrics') or {}
    basis=issuer.get('decision_basis') or {}
    disclosure=issuer.get('disclosure_version') or {}
    receipt=issuer.get('annual_receipt_no')
    filed=disclosure.get('financial_filing_date')
    year=issuer.get('annual_fiscal_year')
    division=issuer.get('statement_division')
    digest=basis.get('annual_sha256')
    if (basis.get('source_validated') is not True
        or metrics.get('period_basis')!='ANNUAL_FULL_YEAR'
        or division not in ('CFS','OFS') or basis.get('statement_division')!=division
        or type(year) is not int or not re.fullmatch(r'[0-9]{14}',receipt or '')
        or not re.fullmatch(r'[0-9a-f]{64}',digest or '')
        or disclosure.get('financial_receipt')!=receipt
        or not re.fullmatch(r'[0-9]{8}',filed or '') or not str(year) < filed[:4]
        or filed > asof or receipt[:8]!=filed
        or native.get('annual_receipt_no')!=receipt
        or (native.get('annual_filing_date') or '').replace('-','')!=filed):
        return None
    amounts={}
    for key,(aid,field,statements) in ACCOUNT_IDS.items():
        ev=(metrics.get('metric_sources') or {}).get(key) or {}
        accounts=ev.get('accounts')
        if (ev.get('source_type') != 'OPENDART_STATEMENT_API'
            or ev.get('verification_state') != 'API_VALUE_AVAILABLE'
            or ev.get('payload_sha256')!=digest
            or not isinstance(accounts,list) or not accounts):
            return None
        values=set()
        for a in accounts:
            val=a.get('value_krw')
            expected=(issuer['ticker'],issuer['corp_code'],receipt,filed,str(year),division)
            actual=(a.get('ticker'),a.get('corp_code'),a.get('receipt_no'),a.get('filing_date'),a.get('fiscal_year'),a.get('division'))
            if (actual!=expected or a.get('report_code')!='11011' or a.get('unit')!='KRW'
                or a.get('account_id')!=aid or a.get('field')!=field or a.get('statement') not in statements
                or type(val) is not int or not re.fullmatch(r'[-+]?[0-9]+',str(a.get('raw_value')) or '')
                or int(a['raw_value'])!=val):
                return None
            values.add(val)
        if len(values)!=1 or next(iter(values))!=metrics.get(key):return None
        amounts[key]=next(iter(values))
    if min(amounts['equity'],amounts['previous_equity'])<=0:
        return None
    avg=(amounts['equity']+amounts['previous_equity'])/2
    roe=100*amounts['net_income']/avg
    published=metrics.get('roe_pct')
    if type(published) not in (int,float) or not math.isclose(roe,published,rel_tol=1e-8,abs_tol=1e-10):
        return None
    return dict(verified=True,asof=asof,source_sha256=digest,
        accounting_basis='ANNUAL_AVG_TOTAL_EQUITY_'+division,fiscal_year=str(year),
        net_income_total=amounts['net_income'],average_equity_total=avg)


def compare(proof_path, price, final):
    assert (price['asof'],price['raw_sha256'],price['proof_sha256'])==(DATE,RAW,PROOF)
    assert (final['asof'],final['raw_sha256'],final['proof_sha256'])==(DATE,RAW,PROOF)
    assert final['trade_approved'] is False and final['telegram_sends']==0
    assert sha256(proof_path.read_bytes()).hexdigest()==PROOF
    with ZipFile(proof_path) as z:
        ir=json.loads(z.read('analysis/issuer.json'))
        prior=json.loads(z.read('analysis/candidate_decisions.json'))
    assert ir['asof']==prior['asof']==DATE and ir['trade_approved'] is prior['trade_approved'] is False
    native={x['code']:x for x in prior['candidates']}
    issuers={x['ticker']:x for x in ir['researched']+ir['excluded']}
    final_rows={x['code']:x for x in final['financial_results']}
    assert len(native)==17 and native.keys()==issuers.keys()==final_rows.keys()
    assert {r['code'] for r in price['rows']}==set(native)|set(final['dropped_duplicates'])
    rows=[]
    for row in price['rows']:
        code=row['code']
        # The archived projection was observed later; the dated and matched filing
        # can be reconstructed for a diagnostic, not independently PIT ranked.
        cap=archived_capital(issuers[code],native[code],DATE) if code in native else None
        before=reweight(row['price_score_diagnostic'])
        official_aux=finance_points({},None,asof=DATE,verified_inputs=None)
        current=with_finance(row['price_score_diagnostic'],official_aux)
        archival_aux=finance_points({},None,asof=DATE,verified_inputs={'capital':cap}) if cap else official_aux
        supplemental=with_finance(row['price_score_diagnostic'],archival_aux)
        assert (before['observed_points'],before['observed_weight'])==(current['observed_points'],current['observed_weight'])
        roe=round(100*cap['net_income_total']/cap['average_equity_total'],3) if cap else None
        rows.append(dict(code=code,name=row['name'],outcome=final_rows[code]['new_final'] if code in native else 'DUPLICATE_EXCLUDED',
            roe_fy2025_total_equity_proxy_pct=roe,archive_only=cap is not None,
            before_points=before['observed_points'],before_coverage=before['observed_weight'],
            after_points=current['observed_points'],after_coverage=current['observed_weight'],
            archive_auxiliary_points=archival_aux['points'],archive_auxiliary_weight=archival_aux['weight'],
            archive_total_points=supplemental['observed_points'],archive_total_coverage=supplemental['observed_weight'],
            archive_auxiliary_states=archival_aux['states'],trade_approved=False))
    return dict(asof=DATE,raw_sha256=RAW,proof_sha256=PROOF,market_symbols=price['market_symbols'],
        structural_history=price['full_history'],raw_slots=price['payloads'],rows=rows,
        grade_counts=dict(Counter(x['outcome'] for x in rows)),
        official_comparable_roic_per_pbr=0,independent_pit_rank_changes=0,
        archived_roe_records=sum(r['archive_only'] for r in rows),
        independent_pit_financial_points_filled=0,source_observation=ir['financial_observed_on'],
        independently_certified_pit=ir['point_in_time_snapshot_verified'],
        new_krx_requests=0,new_dart_requests=0,telegram_sends=0,trade_approved=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for opt in ('proof','technical','final','out'):p.add_argument('--'+opt,type=Path,required=True)
    a=p.parse_args()
    result=compare(a.proof,json.loads(a.technical.read_bytes()),json.loads(a.final.read_bytes()))
    a.out.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
