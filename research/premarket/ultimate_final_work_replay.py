"""Use the locked December 10 WORK inputs, never rewrite the native branch."""
import argparse
import json
import hashlib
from pathlib import Path
from zipfile import ZipFile
from collections import Counter

import work_frozen_market_replay as base
from ultimate_first_pullback import scan_research
from ultimate_frozen_cohort import attach
from finance_review_prep import review_rows
from direction_context import benchmark_window
from combined_discovery import metrics_for_date
from work_dec10_verified_replay import run as attach_finance
from scanner import valid_day

RISK_SHA='4a8ab087abfac07dd156cf06ce43c766d24a8d16d203e3f42a2c47c63eebb1a9'
RESIDUAL_SHA='7583947ea6c39771dbf3769569cc1515d952908bada7d20bbef0d6fbf36a1a7e'
POLICY_SHA='f47b5aa6cdba5ab0ec1d1d3ada2e8f4d040ba6d72ca85c1bfb05f09981cec51d'

def checked(p,sha):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
        raise ValueError('FROZEN_INPUT_DIGEST_MISMATCH')
    return ZipFile(p)

def get(z,n):
    return json.loads(z.read(n))

def run(args):
    out=args.out
    # Full same-source NEXTGEN reproduction and legacy independent scan, not
    # a fixture that hard-codes selected rows.
    context={}
    prior=base.main(args.raw,args.prior,out/'technical',verified_context=context)
    policy_bytes=args.policy.read_bytes()
    if hashlib.sha256(policy_bytes).hexdigest()!=POLICY_SHA:
        raise ValueError('FROZEN_POLICY_CHECKPOINT_DIGEST_MISMATCH')
    finance=attach_finance(args.raw,args.prior,args.accounts,prior,json.loads(policy_bytes))
    with checked(args.risk,RISK_SHA) as z:
        risk=get(z,'minimum_risk_evidence.json')
    with checked(args.residual,RESIDUAL_SHA) as z:
        residual=get(z,'residual.json')
        replay=get(z,'replay_summary.json')
    codes={r['code'] for r in finance['review_rows']}
    if (risk['asof']!=base.ASOF or residual['asof']!=base.ASOF or replay['asof']!=base.ASOF
            or replay['source_sha256']!=base.RAW_SHA or set(r['code'] for r in risk['rows'])!=codes
            or len(codes)!=17 or risk['core_pass_count'] or risk['official_full_restriction_count']
            or residual['restriction_clearance'] is not False or residual['trade_approved'] is not False
            or replay['telegram_sends'] or replay['trade_approved'] or replay['production_applied']):
        raise ValueError('RISK_AND_REPLAY_SCOPE_NOT_LOCKED')
    panel,pool,archive,codes_native=(context[k] for k in ('panel','pool','analyses','keys'))
    frame,days,bars,_=panel
    first=scan_research(frame,days,bars,archive,codes_native,set(finance['duplicates']))
    _,rel=benchmark_window(frame,days,base.ASOF)
    at=metrics_for_date(frame,days,base.ASOF)
    # Exact frozen baseline observations from the same current run. No bump
    # in points for matching the first-pullback route too.
    old=[x for x in prior['rows'] if x['native']=='OUTSIDE_NATIVE_POOL']
    existing=[{'code':x['code'],'source':'RESEARCH_TECHNICAL_SHORTLIST_PENDING_INDEPENDENT_FINANCE',
        'finance_state':'NOT_ADJUDICATED_IN_NATIVE_POOL','route':x['independent_route'],
        'research_plan':x['geometry']} for x in old]
    full=attach(existing,first['candidates'],rel,at,base.ASOF)
    review_rows({'rows':full[:5],'research_full_cohort':full,'research_shortlist_size':len(full)},full=True)
    if len(codes_native)!=19 or len(archive)!=2521:
        raise ValueError('FROZEN_FULL_MARKET_RECONCILIATION')
    prices={x['code']:x for x in prior['rows'] if x['code'] in codes_native}
    by={r['code']:r for r in finance['review_rows']}
    report_rows=[]
    for code in sorted(prices,key=lambda c:(c!='439260',c)):
        p=prices[code]
        r=by.get(code)
        bucket='REVIEW' if r else 'DUPLICATE_EXCLUDED'
        report_rows.append(dict(code=code,name=p['name'],bucket=bucket,
            technical=p['native'],band=p.get('entry'),stop=p.get('stop'),risk_pct=p.get('risk'),
            r1=p.get('r1'),r2=p.get('r2'),expiry=p['valid_until'],access=r.get('access') if r else None,
            reasons=r['remaining_core'] if r else ['DUPLICATE_WITHIN_20_SESSIONS'],
            route='EXISTING_NEXTGEN_STRUCTURE',historical=True,trade_approved=False))
    for r in prior['independent_watch_rows']:
        if r['code'] not in {e['code'] for e in full}:
            report_rows.append(dict(code=r['code'],name=r['name'],bucket='WATCH',technical='NO_APPROVABLE_ENTRY',
               band=None,stop=None,risk_pct=None,r1=None,r2=None,expiry=None,
               route=r['route'],reasons=['INDEPENDENT_SIGNAL_INTERSECTION_NOT_MET'],
               historical=True,trade_approved=False))
    reviewed_full=set()
    for r in full:
        p=r['research_plan']; code=r['code']; reviewed_full.add(code)
        current=next(x for x in archive if x['code']==code)
        report_rows.append(dict(code=code,name=current['name'],bucket='REVIEW',technical=p['entry_state'],
            band=[p['entry_low'],p['entry_high']],stop=p['structural_stop'],
            risk_pct=p['planned_risk_pct_at_upper'],r1=p['resistance_reference'],r2=None,expiry=pool['entry_valid_until'],
            route=r['route'],reasons=['INDEPENDENT_ISSUER_FINANCIAL_DOSSIER_MISSING',
                  'DATED_KRX_RESTRICTIONS_OR_ACTIONS_MISSING'],historical=True,trade_approved=False))
    if len({r['code'] for r in report_rows})!=len(report_rows):
        raise ValueError('DUPLICATE_FINAL_MOBILE_ROWS')
    report=dict(schema='ULTIMATE_FROZEN_WORK_COMPARISON_V1',asof=base.ASOF,
         market=prior['market_symbols'],market_full_history=prior['full_history'],source_sha256=base.RAW_SHA,
         finance_weight=5,top_a=0,top_b=0,technical_native=prior['nextgen_states'],
         nextgen_top=0,nextgen_finance=finance['nextgen_finance'],classification=dict(Counter(r['bucket'] for r in report_rows)),
         new_independent_codes=sorted(reviewed_full),first_pullback=first,actual_fills_confirmed=0,
         residual=dict(asof=residual['asof'],restriction_clearance=False),
         rows=report_rows,trade_approved=False,telegram_sends=0,production_applied=False,raw_recollection=False)
    (out/'ultimate_final.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ('raw','prior','accounts','risk','residual','policy','out'):
        p.add_argument('--'+a,type=Path,required=True)
    a=p.parse_args()
    r=run(a)
    print(json.dumps({k:v for k,v in r.items() if k!='rows'},ensure_ascii=False))

if __name__=='__main__':
    main()
