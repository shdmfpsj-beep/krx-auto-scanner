"""Research-only paired CFS / existing NEXTGEN audit. Requires pinned raw.zip,
finance-expanded.zip, and pinned NEXTGEN modules + normalizer. No API calls."""
from pathlib import Path
from zipfile import ZipFile
import hashlib,json
from statistics import median
from collections import Counter
from normalizer import normalize_payloads,ENDPOINTS
from c3_nextgen_engine import analyze_symbol,NG_EXCLUDED_TERMS

DAY='20261218'
RAW='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
FIN='fa6622f1d2d9406cdaefd55f1ad47c387008938682bb960fdffccf53762589c1'

def digest(b):return hashlib.sha256(b).hexdigest()
def run():
    for n,s in [('raw.zip',RAW),('finance-expanded.zip',FIN)]:
        assert digest(Path(n).read_bytes())==s
    with ZipFile('finance-expanded.zip') as z:
        assert z.testzip() is None
        f=json.loads(z.read('finance.json'))
    assert (f['asof'],f['source_sha256'],f['universe'],f['existing'])==(DAY,RAW,2772,28)
    assert not f['trade_approved'] and not f['delivery_authorized']
    p={}
    with ZipFile('raw.zip') as z:
        days=json.loads(z.read('krx_source_manifest.json'))['session_dates']
        assert len(days)==60 and days[-1]==DAY
        for m,e in ENDPOINTS.items():
            for d in days:
                n=f'krx_live_attempt/{e}_{d}'
                b=z.read(n+'.json')
                assert digest(b)==json.loads(z.read(n+'.meta.json'))['sha256']
                p[d,e]=json.loads(b)['OutBlock_1']
    s,_,latest,_=normalize_payloads(p,days)
    latest_keys={(m,c) for m,c,_ in latest}
    s=[x for x in s if (x['market'],x['code']) in latest_keys]
    assert len(s)==2530
    med={m:median(x['bars'][-1]['close']/x['bars'][-21]['close']-1 for x in s if x['market']==m) for m in ENDPOINTS}
    out=[]; comparable=0
    for x in sorted(s,key=lambda x:x['code']):
        c=x['code']; name=x['name']; bs=x['bars']; market=x['market']
        if c not in f['rows'] or any(t in name for t in NG_EXCLUDED_TERMS) or c in {'003090','122900','145720'}:continue
        g={}
        for yr in ('2025','2026'):
            v=f['rows'][c].get(yr,{}).get('CFS',{})
            if len(v)!=1:break
            k,a=next(iter(v.items()))
            if k[:8]>=DAY or any(type(a.get(t)) is not int for t in ('sales','op')):break
            g[yr]=dict(receipt=k,**a)
        if len(g)!=2:continue
        comparable+=1
        if not all(g['2026'][k]>g['2025'][k]>0 for k in ('sales','op')):continue
        q=analyze_symbol(bs,market,c,name,med[market],RAW)
        plan=q['representative_plan'] or {}; ref=None
        if plan.get('valid'):
            lo,hi,st=[plan['geometry'][k] for k in ('entry_low','entry_high','stop')]
            r1,r2=[plan['targets'].get(k) for k in ('r1','r2')]
            if r1 and 0<st<lo<=hi<r1 and (hi-st)/hi<=.05:
                close=bs[-1]['close']
                ref=dict(low=lo,high=hi,stop=st,r1=r1,r2=r2,risk_pct=round(100*(hi-st)/hi,4),
                    upside_to_r1_pct_at_upper=round(100*(r1/hi-1),4),
                    close_state='ABOVE' if close>hi else 'BELOW' if close<lo else 'INSIDE',reference_only=True)
        out.append(dict(code=c,name=name,market=market,close=bs[-1]['close'],cfs_ytd=g,
            sales_yoy_pct=round(100*(g['2026']['sales']/g['2025']['sales']-1),4),
            operating_profit_yoy_pct=round(100*(g['2026']['op']/g['2025']['op']-1),4),
            finance_state='SEPARATE_FILINGS_PRELIMINARY',score=None,official_sector_score=None,chart_score=None,
            business_exclusion_verified=False,quarter_standalone_verified=False,restatement_verified=False,
            rs20_pp=round(q['metrics']['rs']*100,4),
            turnover_latest_5_vs_prior_5_pct=round(100*(sum(b['value'] for b in bs[-5:])/sum(b['value'] for b in bs[-10:-5])-1),4),
            turnover_lead_verified=False,formal_scope_candidate=q['formal_scope_candidate'],
            chart_diagnostics=dict(value20_krw=round(q['metrics']['value20']),positive_market_rs=q['metrics']['rs']>0,overheated=q['overheated'],
                new_structure_candidate=q['new_structure_candidate'],opportunity_scope=q['opportunity_scope']),
            nextgen_state=plan.get('state'),nextgen_reasons=q['reasons'],reference_geometry=ref,trade_approved=False))
    assert (comparable,len(out))==(1666,560)
    assert len({x['code'] for x in out})==len(out)
    refs=[r for r in out if r['reference_geometry']]
    report=dict(schema='DOTS_OPEN_DART_EXPANSION_RESEARCH_V1',asof=DAY,source_artifact=17293847010,source_sha256=RAW,
        technical_artifact=17293647445,finance_artifact=17314700242,finance_sha256=FIN,finance_actions=50498493573,
        research_only=True,production_overlay_compatible=False,decision='HOLD',trade_approved=False,delivery_authorized=False,
        weights=dict(structure=35,growth=25,sector=20,turnover=15,relative_strength=5),
        counts=dict(market_valid=len(s),dart_rows=len(f['rows']),comparable_preliminary=comparable,positive_ytd=len(out),
            formal_technical_scope=sum(r['formal_scope_candidate'] for r in out),reference_levels=len(refs),
            reference_close_states=dict(Counter(r['reference_geometry']['close_state'] for r in refs)),
            canonical_score_new=0,sector_score_new=0),
        coverage_notes=['A report code 11014 identifies a fiscal Q3 report, not necessarily a September period end.',
        'Separate-filing YTD positives must not be ranked as growth scores before current-filing comparative periods and corrections are checked.',
        'Industry and actual business exclusions remain unverified; no replacement for the canonical daily overlay.'],rows=out)
    Path('dots_growth_expansion_research_20261218.json').write_text(json.dumps(report,ensure_ascii=False,separators=(',',':'))+'\n')
    print(report['counts'])
    for r in refs:print(r['code'],r['name'],r['formal_scope_candidate'],r['reference_geometry'],r['cfs_ytd']['2026']['receipt'])
if __name__=='__main__':run()

