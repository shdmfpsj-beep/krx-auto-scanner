"""Repeat only the pinned 12/10 research comparison with the new policy; no API calls."""
import argparse,collections,json
from pathlib import Path
from work_ultimate_compare import load, scan, growth, ASOF, RAW_SHA, PROOF_SHA, NATIVE
from c3_nextgen_operating import build, normalize_payloads
from ultimate_shadow_score import score as old_score, WEIGHTS as OLD_WEIGHTS
from ultimate_minrisk_policy import minimal_risk, reweight, price_class, final_class, grouped_ranks, WEIGHTS
from swing_core_finance import cash_risk

DOTS='89cce0fefe6207782e8fc2aa3310026bd12dd3d5'
def run(raw,proof,out):
    payloads,view,panel,pool,geom,fin,selection,audit=load(raw,proof)
    series,_,latest,_=normalize_payloads(payloads,panel[1])
    rebuilt,analyses,ng=build(series,pool['source_id'],pool['entry_valid_until'])
    old={r['code']:r for r in pool['candidates']};new={r['code']:r for r in rebuilt['candidates']}
    keys=('entry_status','entry_low','entry_high','stop_ref','risk_pct','r1_ref','r2_ref','close')
    if old.keys()!=new.keys() or any(any(old[c].get(k)!=new[c].get(k) for k in keys) for c in old):
        raise ValueError('NEXTGEN_REPRODUCTION_MISMATCH')
    duplicate=set(old)-{r['code'] for r in geom['candidates']}
    finrows={r['ticker']:r for r in fin['researched']+fin['excluded']}
    if set(finrows)!=set(old)-duplicate:raise ValueError('FINANCE_COHORT_MISMATCH')
    extras,watch,funnel,paid,raw_count=scan(panel,view,analyses,set(old),duplicate)
    by={x['code']:x for x in analyses};rows=[]
    for code,p in old.items():
        f=finrows.get(code);core=minimal_risk(f,(None,None),None) if f else None
        prior=cash_risk(f,(None,None),None) if f else None
        # Exact receipts provide descriptive growth; no standalone quarter or dated
        # sector linkage is present in the archived WORK statement projection.
        score=old_score(dict(band=[p['entry_low'],p['entry_high']],stop=p['stop_ref'],r1=p['r1_ref'],
              close=int(p['close']),price_state=p['entry_status'],growth={}),by[code]['metrics'],None)
        rows.append(dict(code=code,name=p['name'],native_state=p['entry_status'],native_finance=f['financial_verdict'] if f else None,
            prior_core=prior,new_core=core,price_state=price_class(p,core,code in duplicate),
            new_state=final_class(price_class(p,core,code in duplicate),core),
            entry=[p['entry_low'],p['entry_high']],stop=p['stop_ref'],risk=p['risk_pct'],r1=p['r1_ref'],r2=p['r2_ref'],
            close=p['close'],growth_observations=growth(f) if f else {},old_score=score,new_score=reweight(score),
            valid_until=pool['entry_valid_until'],historical_only=True,trade_approved=False))
    eligible=[r for r in rows if r['new_state'] in ('TOP_A_ELIGIBLE','TOP_B_ELIGIBLE')]
    # Additional independent candidates lack matching issuer/duplicate evidence in this
    # archive; preserve as individual REVIEW instead of manufacturing approval.
    independent=[dict(**x,state='REVIEW',duplicate_state='UNVERIFIED',finance_state='UNVERIFIED',trade_approved=False) for x in extras]
    counts=collections.Counter(r['new_state'] for r in rows)
    missing=collections.Counter(k for r in rows if r['new_core'] for k in r['new_core']['pending'])
    native=collections.Counter(r['native_finance'] for r in rows if r['native_finance'])
    result=dict(asof=ASOF,dots_commit=DOTS,nextgen_commit=NATIVE,raw_sha256=RAW_SHA,proof_sha256=PROOF_SHA,
        market_symbols=len(latest),full_history=len(analyses),raw_slots=120,technical_candidates=len(rows),
        raw_attention_symbols=raw_count,prior_weights=OLD_WEIGHTS,new_weights=WEIGHTS,
        native_finance_counts=dict(native),prior_core_counts=dict(collections.Counter(r['prior_core']['status'] for r in rows if r['prior_core'])),
        minimal_core_counts=dict(collections.Counter(r['new_core']['status'] for r in rows if r['new_core'])),
        minimal_core_pending=dict(missing),technical_price_counts=dict(collections.Counter(r['price_state'] for r in rows)),price_class_counts=dict(counts),top_a_eligible=counts['TOP_A_ELIGIBLE'],
        top_b_eligible=counts['TOP_B_ELIGIBLE'],research_top5_count=None if len(eligible)>5 else len(eligible),
        rank_groups=grouped_ranks(rows),rows=rows,independent_review=independent,independent_watch=[dict(**x,finance_state='UNVERIFIED',trade_approved=False) for x in watch],route_funnel=funnel,
        rank_scope='SAME_EVIDENCE_ONLY_NO_100_POINT_RESCALE',
        data_gap='NO_DATED_KRX_RESTRICTION_OR_RAW_CAPITAL_OR_STANDALONE_QUARTER_OR_SECTOR_PROOF',
        status='RESEARCH_HOLD_DATA_INCOMPLETE' if not eligible and (counts['REVIEW'] or independent) else 'RESEARCH_ONLY',
        new_krx_requests=0,new_dart_requests=0,telegram_sends=0,production_applied=False,trade_approved=False)
    out.mkdir(parents=True,exist_ok=False)
    (out/'comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','rank_groups','independent_watch','independent_review')},ensure_ascii=False))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--proof',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.raw,a.proof,a.out)
