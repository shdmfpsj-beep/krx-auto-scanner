"""Offline research replay with unchanged Chat classifier and verified growth sidecar.

Put this script beside existing research modules at Chat 421ad01e03b04d835c3f53efa29a07392d47a89a.
Use scripts/ from NEXTGEN d61f0912dba95361e2ab8a04149a0114b6c8c1d9 as nextgen_dir.
Usage: python this_script.py raw.zip technical.zip guarded.json nextgen_dir output.json
Inputs: Actions artifacts 17200497416, 17206736553 and DOTS guarded acd8c47 JSON.
Missing evidence is explicit; engine has no live signals, and verified growth is displayed
separately without redoing arithmetic or including it in an operating score.
"""
import argparse, hashlib, json, sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def req(ok,label):
    if not ok:
        raise ValueError(label)
def main():
    p=argparse.ArgumentParser()
    for key in ('raw','technical','guarded','nextgen_dir','output'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    # Dependencies for native scan are separate from the existing classifier.
    sys.path.append(str(a.nextgen_dir.resolve()))
    from c3_nextgen_shadow import normalize_payloads
    from c3_nextgen_operating import build
    from work_krx_classify import classify
    from work_fixed_score_adapter import WEIGHTS
    raw_sha='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
    tech_sha='74e5b760517d91ef526684adb7d72c279f974808d00bbc1aa235f4012f1099d3'
    guarded_sha='8e966b7bc68ef5f788955b17f95a5259ac682a2bb806f27ad5757d7370a22d5f'
    req([sha(x) for x in (a.raw,a.technical,a.guarded)]==[raw_sha,tech_sha,guarded_sha], 'input hashes')
    day,expiry,decision_time='20261217','2026-12-18T15:30:00+09:00','2026-12-19T00:38:24+09:00'
    g=json.loads(a.guarded.read_bytes())
    req(g['decision']=='HOLD' and g['research_only'] is True and g['fresh_entry_count']==0, 'guard scope')
    with ZipFile(a.raw) as z:
        m=json.loads(z.read('krx_source_manifest.json'))
        d=m['session_dates']
        req(len(set(d))==60 and d==sorted(d) and d[-1]==day,'dates')
        P={(t,e):json.loads(z.read(f'krx_live_attempt/{e}_{t}.json'))['OutBlock_1']
           for t in d for e in ('stk_bydd_trd','ksq_bydd_trd')}
    raw={r['ISU_CD']:(r['MKT_NM'],int(r['TDD_CLSPRC'].replace(',','')))
         for (t,e),v in P.items() if t==day for r in v}
    req(len(raw)==2771,'market scope')
    series,_,last,_=normalize_payloads(P,d)
    ids={(m,c) for m,c,_ in last}
    _,analysis,_=build([x for x in series if (x['market'],x['code']) in ids],
        'RESEARCH_CHAT_ARTIFACT_17200497416',expiry)
    scan={x['code']:x for x in analysis}
    req(len(scan)==2528,'scan coverage')
    with ZipFile(a.technical) as z:
        pool=json.loads(z.read('qualified_chart_pool.json'))
    req(pool['asof']==day and len(pool['candidates'])==12,'technical pool scope')
    for x in pool['candidates']:
        req(x['code'] in scan and x['close']==scan[x['code']]['metrics']['close']==raw[x['code']][1], 'technical pool close')
    rmap={row['code']:row for row in g['rows']}
    req(len(rmap)==len(g['rows'])==31,'code coverage')
    rows=[]
    for c,row in sorted(rmap.items()):
        req(row['close']==raw[c][1]==scan[c]['metrics']['close'] and row['sector_score'] is None and
            all(row[x] is None for x in ('entry','stop','r1','r2')), 'guarded row scope')
        rows.append(dict(code=c,name=row['name'],close=row['close'],band=None,stop=None,r1=None,r2=None,
           route=None,signal_date=day,reasons=[],growth={},sector_evidence=None,core_state='UNKNOWN',
           issuer_findings={},kind_company_source={},work_finance=dict(local_flags=[],finance=dict(weight=0),statement=None),
           legacy_observation_only=True))
    proof=dict(regular_session_certified=False,duplicate_scope_verified=False)
    result=classify(rows,scan,raw,set(),{}, {},proof,day,raw_sha,expiry,decision_time,evidence_cutoff='2026-12-17T15:30:00+09:00')
    req(result['decision']=='HOLD' and not result['signal_active'] and not result['source_complete'] and not result['top'],
        'classification unsafe')
    selected=[]
    for v in result['candidate_disposition']:
        c=v['code']; ref=rmap[c]
        req(v['entry_valid_until'] is None and all(v[k] is None for k in ('band','stop','r1','r2'))
            and all(v.get(k) is not True for k in ('trade_approved','delivery_authorized','orders_enabled')),
            'row approval or price')
        req(v['research_score']['components']['sector'] is None and v['research_score']['components']['growth'] is None,'unverified score')
        selected.append(dict(code=c,name=v['name'],close=v['close'],bucket=v['bucket'],reasons=v['reasons'],
            engine_ranking_score=v['ranking_score'],verified_growth_reference=ref['growth_score'],
            historical_reference_only=ref['historical_reference_only'],entry=None,trade_approved=False))
    req(len(selected)==31 and sum(x['verified_growth_reference'] is not None for x in selected)==27,'result coverage')
    out=dict(schema='DOTS_DEC17_EXISTING_CLASSIFIER_DRY_REPLAY_V1',asof=day,decision_time=decision_time,
        market_source=17200497416,technical_artifact=17206736553,guarded_input_sha256=guarded_sha,
        classifier_commit='421ad01e03b04d835c3f53efa29a07392d47a89a',weights=WEIGHTS,
        decision='HOLD',classification_executed=True,run_kind='OFFLINE_DOTS_RESEARCH_ONLY',
        sector_score_status='DATA_PENDING',regular_session_certified=False,duplicate_scope_verified=False,
        official_financial_risk_packets_available=False,official_kind_company_source_supplied=False,known_duplicate_codes_not_supplied=True,
        disposition_counts=result['disposition_counts'],top_count=len(result['top']),trade_approved=False,
        delivery_authorized=False,rows=selected)
    a.output.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(result['decision'],result['disposition_counts'],sha(a.output))

if __name__=='__main__':
    main()
