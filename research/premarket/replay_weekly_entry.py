"""Offline research comparison on the established Dec 10 WORK archives.

This acceptance fixture is never an input to the daily classifier.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
import hashlib
from pathlib import Path
import statistics

import ultimate_final_work_replay as frozen
from ultimate_weekly_context import weekly_context, entry_quality


def compare(a):
    # Re-run whole-market NEXTGEN + ULTIMATE on the same pinned originals.
    if a.baseline:
        evidence=a.baseline.read_bytes()
        if hashlib.sha256(evidence).hexdigest()!='caf01d3a6496067c9a7bb857f6fce72ed94abed47c146b0a6269db08caf93438':
            raise ValueError('LOCKED_BASELINE_DIGEST_MISMATCH')
        baseline=json.loads(evidence)
    else:
        baseline=frozen.run(a)
    payloads, _, panel, *_ = frozen.base.load(a.raw,a.prior)
    frame,days,bars,_=panel
    raw=defaultdict(dict)
    closing={}
    for market,ep in [('KOSPI','stk_bydd_trd'),('KOSDAQ','ksq_bydd_trd')]:
        for day in days:
            for r in payloads[day,ep]:
                c=r['ISU_CD']
                if r['BAS_DD']!=day or r['MKT_NM']!=market or day in raw[c]:
                    raise ValueError('DAY_MARKET_DUPLICATE')
                parse=lambda key: int(str(r[key]).replace(',','')) if str(r[key]).replace(',','').isdigit() else None
                raw[c][day]=parse('ACC_TRDVAL')
                if day==frozen.base.ASOF:
                    closing[c]=(market,parse('TDD_CLSPRC'))
    regime={}
    for code in sorted(closing):
        regime[code]=weekly_context(days,bars,code,frozen.base.ASOF,turnover={(d,code):v for d,v in raw[code].items()})
    out=deepcopy(baseline)
    changes=[]
    for row in out['rows']:
        key=row['code']
        row['close']=closing[key][1]
        row['weekly_context']=regime[key]
        row['entry_quality']=entry_quality(row,regime[key])
        row['sector_peer_quality']={'coverage':'UNVERIFIED_DATED_WHOLE_MARKET_ROSTER',
              'windows':{},'turnover_is_net_flow':False,'extra_score':0}
        d=raw[key]
        recent=[d[k] for k in days[-5:] if k in d]
        prev=[d[k] for k in days[-25:-5] if k in d]
        if len(recent)==5 and len(prev)==20 and all(type(v) is int for v in recent+prev) and sum(prev)>0:
            row['turnover_context']={'mean_last5_krw':statistics.mean(recent),
                'mean_prev20_krw':statistics.mean(prev),
                'change_pct':100*(statistics.mean(recent)/statistics.mean(prev)-1)}
        changes.append({'code':key,'before':row['bucket'],'after':row['bucket'],
                        'risk_reason_before':row['reasons'],'risk_reason_after':row['reasons'],
                        'additional_context':{'weekly':row['weekly_context'],'entry':row['entry_quality']}})
    if sum(out['classification'].values())!=len(changes) or len(closing)!=out['market']:
        raise ValueError('REPORT_UNIVERSE_NOT_RECONCILED')
    out.update(schema='ULTIMATE_WEEKLY_ENTRY_WORK_RESEARCH_V1',market_weekly_states=dict(Counter(
            v['short_weekly_trend'] for v in regime.values())),
            candidate_changes=changes,
            scope='ARCHIVED_ASOF_NOT_A_LIVE_SIGNAL',ranking_overrides=0,new_market_comparisons=0,
            trade_approved=False,telegram_sends=0,production_applied=False)
    (a.out/'weekly_entry.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
    (a.out/'weekly_market.json').write_text(json.dumps(regime,ensure_ascii=False,allow_nan=False)+'\n')
    return out,bars,days


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['raw','prior','accounts','risk','residual','policy','out']:
        p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--baseline',type=Path,help='Reuse only the exact pinned prior result; source archive is still validated.')
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    r,bars,days=compare(a)
    from render_weekly_entry import render
    images=render(r,bars,days,a.out)
    print(json.dumps({k:r[k] for k in ('asof','market','market_weekly_states','classification','top_a','top_b','ranking_overrides','telegram_sends')}|
                     {'png_count':len(images)},ensure_ascii=False))

if __name__=='__main__':
    main()
