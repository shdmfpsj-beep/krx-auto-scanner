"""Synthetic tests of pinned WORK classify/preview logic; no calls to senders or networks."""
import ast
from collections import Counter, defaultdict
from datetime import datetime
import re
import sys
from math import isfinite
from pathlib import Path


def extract(path, names, namespace):
    def wanted(n):
        return (isinstance(n,ast.FunctionDef) and n.name in names
                or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets))
    nodes=[n for n in ast.parse(path.read_text()).body if wanted(n)]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),namespace)
    return namespace


def run(work, scores):
    score=extract(scores,{'score','finite','positive_fraction','growth_basis','reweight','with_finance',
                          'WEIGHTS','PROPOSED_WEIGHTS'},{'isfinite':isfinite,'re':re})
    core={'audit_opinion','capital_impairment','delisting_risk','going_concern','insolvency'}
    # Switches represent fixed, synthetic adjudications; no validations are monkeypatched in production.
    gate=extract(work/'work_krx_classify.py',{'classify'},score|dict(
        timestamp=datetime.fromisoformat, Counter=Counter,defaultdict=defaultdict,CORE=core,
        valid_prices=lambda row,close:'ENTRY_READY',geometry_key=lambda *_:'fixture',
        excluded_business=lambda *_:False,remaining_core=lambda *_:{},READY={'ENTRY_READY','NEAR_ENTRY'},
        NO_SEND={'telegram_sends':0}))['classify']
    day='20261211'
    expiry='2026-12-14T15:30:00+09:00'
    proof=dict(regular_session_certified=True,corporate_actions_certified=True,duplicate_scope_verified=True)

    def evaluate(sectors, flags=proof, bad=None):
        rows=[]; scan={}; raw={}; listing={}; packets={}
        for i,sector in enumerate(sectors):
            c=f'{i+1:06d}'; hi=10000
            rows.append(dict(code=c,origin='NEXTGEN',band=[9750,hi],stop=9600,r1=11000,r2=None,reasons=[],
                             work_finance=dict(local_flags=[],statement=None,finance=dict(points=None,weight=0,evidence=())),
                             sector_evidence=sector))
            scan[c]=dict(asof=day,market='KOSPI',overheated=False,pharmaceutical_biotech_excluded=False,
                         metrics=dict(atr14=200,value20=1_900_000_000-100_000_000*i,rvol=1.25,rs=.04))
            raw[c]=('KOSPI',hi);listing[c]='CLEAR'
            packets[c]=dict(geometry_sha256='fixture',core={k:dict(state='CLEAR') for k in core})
        if bad:
            listing[bad]='MISSING'
        return gate(rows,scan,raw,set(),listing,packets,flags,day,'fixture',expiry,'2026-12-13T10:00:00+09:00')

    unknown=evaluate([None]*6)
    separate=evaluate([None]*5+[True])
    hold=evaluate([None],proof|{'regular_session_certified':False})
    local=evaluate([None]*3,bad='000001')
    assert [(r['code'],r['ranking_score']['components']['sector']) for r in unknown['top']]==[(f'{i:06d}',None) for i in range(1,6)]
    assert [r['code'] for r in separate['top']]==[r['code'] for r in unknown['top']]
    assert separate['watch'][0]['ranking_score']['components']['sector']==15
    assert hold['decision']=='HOLD' and not hold['top']
    assert [r['code'] for r in local['review']]==['000001'] and len(local['top'])==2
    assert all(not x['telegram_sends'] for q in (unknown,separate,hold,local) for x in q['candidate_disposition'])

    # Isolate the cross-engine geometry/status check in the read-only preview function.
    checks=[]
    preview=extract(work/'work_krx_preview_gate.py',{'preview'},dict(re=re,
        approved_manual_delivery=lambda *_:True,market_state=lambda *_:[],
        valid_entry=lambda _:True,verify_png=lambda *_:Path('synthetic.png')))['preview']
    r=dict(top5=True,code='000001',rank=1,entry_valid_until=expiry,financial_eligibility='PASS',composite_score=1,
           name='synthetic',entry_low=98,entry_high=100,stop_ref=96,risk_pct=4,r1_ref=120,r2_ref=None,asof_close=103,
           status='NEAR_ENTRY',image_sha256='synthetic')
    report=dict(asof=day,entry_valid_until=expiry,selected_codes=[r['code']],candidates=[r])
    u=r|dict(**{'class':'TOP_B'},core_pass=True,duplicate_clear_20d=True)
    request=dict(asof=day,top=[u],verified_panel=True,regular_session_certified=True)
    assert preview(None,report,request,{},None,{}, {})['telegram_sends']==0
    r['status']='WATCH'
    try:
        preview(None,report,request,{},None,{}, {})
    except ValueError as err:
        assert str(err)=='GEOMETRY'
        checks.append('Native WATCH is not accepted merely because ULTIMATE calls it TOP B.')
    else:
        raise AssertionError('Expected class mismatch')
    return {'fixture_only':True,'passed':[
        'missing sector permits technical cohort ranking',
        'sector-only evidence does not displace candidates in another evidence cohort',
        'missing shared market evidence holds all',
        'missing issuer evidence isolates that issuer',
        'matching native status returns only no-send preview',
        *checks]}


if __name__=='__main__':
    import json
    print(json.dumps(run(*(Path(p) for p in sys.argv[1:])),indent=2))
