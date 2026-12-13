"""Replay the changed gates on the immutable Dec 11 decision, without rerunning discovery."""
import json
from pathlib import Path
from datetime import datetime
from collections import Counter
from work_krx_dated import HOME,panel_dates,checked,DECISION,REVIEWED,reviewed,apply_peer,attach_halt
from work_krx_classify import classify,delivery,geometry_key
from work_krx_snapshot import load_snapshot,attach
from work_krx_provenance import audit_details
from work_krx_preview_gate import preview
from ultimate_shadow_score import PROPOSED_WEIGHTS

def replay(panel,analysis,decision):
    d=checked(decision,DECISION)
    day,pin,expiry=d['asof'],d['source_sha256'],d['archive_expiry']
    days=panel_dates(panel,pin,day)
    t=checked(HOME/f'work_krx_dated_{day}.json',REVIEWED[day])
    now=datetime.fromisoformat('2026-12-14T03:32:00+09:00')
    saved,peers=reviewed(day,pin,days,now)
    scope=saved['price_scope']
    proof=dict(d['proof'],regular_session_certified=scope['asof_ohlc'])
    native=checked(analysis/'pool.json','f987a186000d2f0132c3849adacbd62a6a5461c7c9d103d0485934c7fe2320a7')
    pool={x['code']:x for x in native['candidates']}
    issuers=checked(analysis/'issuer.json','1f4ef1c41d9b5abc601de35965d39aa2344b43d15b670376f1c493169a4b9b65')
    by={x['ticker']:x for x in issuers['researched']+issuers['excluded']}
    findings=checked(HOME/'WORK_EVIDENCE_20261211.json','b7ffdc60f6523d8226c58415c7c874a27b66c1fd0848221531bffe4ef127be92')
    records={x['code']:x['findings'] for x in findings['rows']}
    snapshot=load_snapshot(day)
    raw={r['ISU_CD']:(r['MKT_NM'],int(r['TDD_CLSPRC'])) for p in panel.glob('*_bydd_trd_'+day+'.json')
         for r in json.loads(p.read_bytes())['OutBlock_1']}
    scan={}
    rows=[]
    prior={x['code']:x for x in d['candidate_disposition']}
    for c,old in prior.items():
        x=dict(old)
        if c in pool:
            p=pool[c]
            x.update(band=[p['entry_low'],p['entry_high']],nextgen_entry_status=p['entry_status'])
        if x['geometry_sha256']!=geometry_key(x,day,pin,expiry) or raw[c][1]!=x['close']:
            raise ValueError('PLAN '+c)
        scan[c]=dict(asof=day,market=raw[c][0],metrics=dict(atr14=x['atr14']),
            overheated='OVERHEAT_OR_UNVERIFIED' in x['veto_reasons'],
            pharmaceutical_biotech_excluded='PHARMA_BIO_OR_SCREEN_UNVERIFIED' in x['veto_reasons'])
        x['reasons']=[v for v in x['reasons'] if v not in x['veto_reasons']+x['core_risk_reasons']
                      and v!='MARKET_OR_DUPLICATE_SCOPE_UNVERIFIED']
        f=x['work_finance']
        x['issuer_findings']=records.get(c) or dict(audit=audit_details(by.get(c,{}),f,day),
                                                   capital=f.get('period_equity',{}))
        x['issuer_findings']['capital_screen']={k:f.get(k) for k in ('capital_krw','equity_krw','local_flags')}
        attach(x,snapshot,day,pin,now)
        attach_halt(x,day,pin,raw[c][0],now)
        x['sector_peer_quality']=apply_peer(x,raw[c][0],peers)
        rows.append(x)
    result=classify(rows,scan,raw,set(d['duplicate_scope']['blocked_codes']),{},{},proof,day,pin,expiry,now.isoformat())
    if result['top'] or result['decision']!='HOLD':raise ValueError('REPLAY_CANNOT_AUTHORIZE')
    contract=delivery(result,day,pin,proof)
    contract['price_scope']=scope
    try:
        preview(None,dict(asof=day),contract,{},now,(),{})
    except ValueError as e:
        if str(e)!='MARKET_SCOPE':raise
        blocked=str(e)
    else:raise ValueError('PREFLIGHT_OPEN')
    out=[]
    for x in result['candidate_disposition']:
        c=x['code']
        old=prior[c]
        if x['price_state']!=old['price_state']:raise ValueError('PRICE_STATE '+c)
        g=x['sector_peer_quality']
        # Frozen historical technical inputs. Only sector coverage changes, no replay ranking.
        before=old['research_score']
        pts=x['research_score']['components']['sector']
        components=dict(before['components'],sector=pts)
        out.append(dict(code=c,name=x['name'],before=old['bucket'],after=x['bucket'],
            price_state=x['price_state'],nextgen=x.get('nextgen_entry_status'),weekly=x['weekly_context'],
            reasons=x['reasons'],core=x['risk_scope'],findings=x['issuer_findings'],sector=g,
            prior_points=before['observed_points'],prior_weight=before['observed_weight'],
            components=components,points=round(sum(a for a in components.values() if a is not None),3),
            weight=before['observed_weight']+(PROPOSED_WEIGHTS['sector'] if pts is not None else 0),
            sector_rank_input=x['score_input']['sector'],ranked=x['ranking_applied'],finance_basis=x['work_finance']['ranking_basis']))
    return dict(contract=contract,preflight_block=blocked,before=d['disposition_counts'],
                after=result['disposition_counts'],rows=out)

if __name__=='__main__':
    import sys
    obj=replay(*map(Path,sys.argv[1:4]))
    Path(sys.argv[4]).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(obj['contract'],obj['after'],obj['preflight_block'])
    print(Counter(x['components']['sector'] for x in obj['rows']))
