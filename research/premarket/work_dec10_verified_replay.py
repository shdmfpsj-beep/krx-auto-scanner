"""Attach the pinned WORK major-account handoff to the no-send historical replay."""
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

DAY='20261210'
RAW='af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50'
PROOF='26ad93271b8ebd961a27f29b979ee31b86eee079ff46e178aa186ec21ee8b90d'
HANDOFF='3a7ab3d8593cf36e45ef3a4720fd26cee11c97d0ba80e97eb11d5ed8e1e8c64d'
FIELDS={
 'sales':('IS',{'매출액','수익(매출액)','영업수익','수익'}),
 'operating_profit':('IS',{'영업이익','영업이익(손실)','영업손익'}),
 'net_income':('IS',{'당기순이익','당기순이익(손실)','분기순이익','분기순이익(손실)','반기순이익','반기순이익(손실)'}),
 'equity':('BS',{'자본총계'}),
 'issued_capital':('BS',{'자본금'}),
}

def check(ok,reason):
    if not ok:
        raise ValueError(reason)

def digest(obj):
    return sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def number(x):
    if isinstance(x,str) and re.fullmatch(r'-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)',x):
        return int(x.replace(',',''))
    return None

def yoy(now,prev):
    return round(100*(now-prev)/prev,3) if prev is not None and prev>0 and now is not None else None

def period(box, code, reference, part):
    if box is None:
        return None
    annual=part=='annual'
    report,year,end,basis=('11011',2025,'12.31','FY') if annual else ('11014',2026,'09.30','YTD_Q3')
    receipt=reference[part+'_receipt_no']
    div=reference['statement_division']
    rows=box['official_rows']
    check(re.fullmatch(r'[0-9]{14}',receipt or '') and date.fromisoformat(receipt[:8])<date.fromisoformat(DAY)
          and box['receipt']==receipt and box['filing_date']==receipt[:8] and box['statement_division']==div
          and div in ('CFS','OFS') and box['period']==basis and len(rows)>0 and digest(rows)==box['rows_sha256']
          and box['latest_amendment_chain_verified'] is False
          and box['source_url']=='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+receipt,'BAD_HANDOFF_IDENTITY')
    check(all((a.get('stock_code'),a.get('rcept_no'),a.get('reprt_code'),a.get('bsns_year'),a.get('fs_div'),
               a.get('currency'))==(code,receipt,report,str(year),div,'KRW') for a in rows),'BAD_HANDOFF_ROW')
    current,prior={},{}
    for key,(sj,names) in FIELDS.items():
        matched=[a for a in rows if a.get('sj_div')==sj and a.get('account_nm','').replace(' ','') in names]
        tail='amount' if annual or sj=='BS' else 'add_amount'
        def one(prefix,expected):
            vals={number(a.get(prefix+'_'+tail)) for a in matched if a.get(prefix+'_dt')==expected}
            return vals.pop() if len(vals)==1 else None
        form=lambda y: f'{y}.01.01 ~ {y}.{end}' if sj=='IS' else f'{y}.{end} 현재'
        now=one('thstrm',form(year))
        prev=one('frmtrm',form(year-1)) if sj=='IS' or annual else None
        issued=box['values_krw'].get(key)
        check(issued is None or issued==now,'HANDOFF_CURRENT_VALUE_MISMATCH')
        current[key],prior[key]=now,prev
    a,b=current['sales'],prior['sales']
    x,y=current['operating_profit'],prior['operating_profit']
    check(a is not None and x is not None,'HANDOFF_MISSING_PUBLISHED_SALES_PROFIT')
    margin=round(100*x/a,3) if a>0 else None
    prior_margin=round(100*y/b,3) if b and b>0 and y is not None else None
    eq0,eq1=prior['equity'],current['equity']
    roe=None
    if annual and eq0 and eq0>0 and eq1 and eq1>0 and current['net_income'] is not None:
        roe=round(200*current['net_income']/(eq0+eq1),3)
    cap=current['issued_capital']
    return dict(basis=basis,division=div,receipt=receipt,source_url=box['source_url'],rows_sha256=box['rows_sha256'],
                sales_yoy_pct=yoy(a,b),operating_profit_yoy_pct=yoy(x,y),operating_margin_pct=margin,
                prior_operating_margin_pct=prior_margin,operating_turnaround=(y is not None and y<=0<x),
                annual_roe_total_equity_pct=roe,observed_equity_krw=eq1,observed_issued_capital_krw=cap,
                observed_severe_impairment=(eq1<=0 or eq1*2<=cap) if eq1 is not None and cap and cap>0 else None,
                score_eligible=False, score_reason='OFFICIAL_RECEIPT_ROWS_RETROSPECTIVE_NOT_FULL_ASOF_CHAIN')

def access(close,low,high,stop,r1):
    xs=(close,low,high,stop)
    if not all(type(v) in (int,float) and v>0 and int(v)==v for v in xs):
        return None
    if not 0<stop<low<=high or 20*(high-stop)>high:
        return None
    return {'close_vs_band':'ABOVE_NEEDS_RETRACE' if close>high else 'BELOW_NEEDS_RECONFIRMATION' if close<low else 'IN_BAND_NOT_FILL',
            'retrace_to_band_pct':round(100*(close-high)/close,3) if close>high else None,
            'planned_risk_pct_at_upper':round(100*(high-stop)/high,3),
            'headroom_to_r1_pct_at_upper':round(100*(r1-high)/high,3) if type(r1) in (int,float) else None,
            'historical_only':True,'fill_confirmed':False}

def load(path,expected):
    check(sha256(path.read_bytes()).hexdigest()==expected,'UNEXPECTED_ARCHIVE_SHA256')
    z=ZipFile(path)
    check(len(set(z.namelist()))==len(z.namelist()),'DUPLICATE_ARCHIVE_MEMBER')
    return z

def read(z,k):
    check(z.getinfo(k).file_size < 8_000_000,'OVERSIZE_JSON')
    return json.loads(z.read(k))

def run(raw,prior,handoff,technical,policy):
    check(sha256(raw.read_bytes()).hexdigest()==RAW,'UNVERIFIED_RAW')
    for o in (technical,policy):
        check((o['asof'],o['raw_sha256'],o['proof_sha256'],o['market_symbols'])==(DAY,RAW,PROOF,2770)
              and o['trade_approved'] is False and o['telegram_sends']==0,'UNVERIFIED_COMPARISON')
    with load(prior,PROOF) as p, load(handoff,HANDOFF) as w:
        finance=read(p,'analysis/issuer.json')
        proof=read(w,'replay_summary.json')
        fresh=read(w,'core_public_handoff.json')
        decisions=read(w,'analysis/candidate_decisions.json')
        payloads=[n for n in w.namelist() if re.fullmatch(r'analysis/all_candidate_report/[0-9]+_[0-9]+_all_candidate\.png',n)]
        keys={(q.split('/')[-1].split('_')[1]) for q in payloads}
        check(len(payloads)==len(keys)==19 and proof['analysis']['png_verified']==19,'WORK_PNG_PROOF_MISMATCH')
    check((proof['asof'],proof['source_sha256'],proof['issuer_sha256'],proof['raw_slots_reused'])==(DAY,RAW,PROOF,120)
          and proof['analysis']['raw_market_symbols']==technical['market_symbols']
          and proof['telegram_sends']==0 and proof['trade_approved'] is False
          and proof['production_applied'] is False and proof['analysis']['orders_enabled'] is False,'BAD_WORK_REPLAY')
    check(fresh['schema']=='WORK_CORE_PUBLIC_HANDOFF_V1' and fresh['asof']==DAY and fresh['trade_approved'] is False
          and fresh['telegram_sends']==fresh['krx_requests']==fresh['dated_listing_evidence_count']==0,'BAD_WORK_HANDOFF')
    fi={x['ticker']:x for x in finance['researched']+finance['excluded']}
    hand={x['code']:x for x in fresh['rows']}
    legacy={x['code']:x for x in decisions['candidates']}
    risk={x['code']:x for x in policy['financial_results']}
    check(len(fi)==len(hand)==len(legacy)==len(risk)==17 and fi.keys()==hand.keys()==risk.keys()==legacy.keys()
          and len(fresh['rows'])==17 and keys==set(risk)|set(policy['dropped_duplicates']),'CANDIDATE_COHORT_MISMATCH')
    rows=[]
    for code in sorted(fi):
        f=hand[code]; old=legacy[code]; r=risk[code]
        check(f['trade_approved'] is False and f['core_risk_evidence']['dated_krx_restriction'] is None
              and f['prior_verdict']==old['financial_verdict']==r['old_finance'],'CORE_OR_LEGACY_CONFLICT')
        facts={k:period(f['fresh_major_accounts'][k],code,fi[code],k) for k in ('annual','interim')}
        pending=[]
        for tag in r['remaining_core']:
            basis='annual' if tag.startswith('ANNUAL_') else 'interim'
            # Values are visible, but the authenticated as-of chain is still absent.
            if tag in ('ANNUAL_CAPITAL_EVIDENCE_MISSING','RECENT_CAPITAL_EVIDENCE_MISSING') and facts[basis] and facts[basis]['observed_issued_capital_krw'] is not None:
                tag=tag.replace('EVIDENCE_MISSING','ASOF_AMENDMENT_CHAIN_UNVERIFIED')
            pending.append(tag)
        check('KRX_RESTRICTION_STATUS_UNVERIFIED' in pending and r['new_final']=='REVIEW_REQUIRED','REVIEW_MUST_BE_PRESERVED')
        rows.append(dict(code=code,name=r['name'],nextgen=old['financial_verdict'],ultimate=r['new_final'],
                         remaining_core=pending,finance=facts,finance_points=None,sector_points=None,
                         sector_state='VERIFIED_LEADING_SECTOR_AND_SEGMENT_PROFIT_NOT_AVAILABLE',
                         price_state=r['price_state'],entry=r['entry'],stop=r['stop'],r1=r['r1'],
                         access=access(r['close'],*r['entry'],r['stop'],r['r1']) if r['price_state'] in ('ENTRY_READY','NEAR_ENTRY') else None))
    count=sum(sum(x is not None for x in r['finance'].values()) for r in rows)
    check(count==fresh['fresh_period_count']==32 and sum(all(r['finance'].values()) for r in rows)==16,'HANDOFF_UNEXPECTED_COVERAGE')
    independent=[]
    for row in technical['independent_watch_rows']:
        g=row['geometry']
        # Preserve the scanner's decision, and expose the R1 context rather than
        # changing the entry band or pretending overlap is executable.
        independent.append({k:row[k] for k in ('code','name','route','state')}|{'geometry':g})
    return dict(asof=DAY,raw_sha256=RAW,work_handoff_sha256=HANDOFF,benchmark_market=2770,technical_candidates=19,
                nextgen_finance=dict(Counter(r['nextgen'] for r in rows)),ultimate_finance=dict(Counter(r['ultimate'] for r in rows)),
                top_a=0,top_b=0,duplicates=policy['dropped_duplicates'],independent_watch=independent,
                finance_max=5,review_rows=rows,official_periods=count,no_telegram=True,production_applied=False,
                finance_rank_change_verified=False,trade_approved=False,scope='DATED_HISTORICAL_RESEARCH_NOT_CASH_NOT_FILL')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('raw','prior','handoff','technical','policy','out'):
        p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args()
    inputs={k:json.loads(getattr(a,k).read_bytes()) if k in ('policy','technical') else getattr(a,k)
            for k in ('raw','prior','handoff','technical','policy')}
    a.out.write_text(json.dumps(run(**inputs),ensure_ascii=False,allow_nan=False,indent=2)+'\n')
