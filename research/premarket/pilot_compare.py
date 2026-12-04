"""Produce a compact no-delivery comparison from a verified research handoff."""

import argparse
import json
from pathlib import Path

from discovery_handoff import ROLE, run
from scanner import CODE

NATIVE='UNCHANGED_NATIVE_TOP5'
EXTRA='RESEARCH_TECHNICAL_SHORTLIST_PENDING_INDEPENDENT_FINANCE'


def mobile_summary(handoff):
    if handoff.get('schema')!=ROLE or any(handoff.get(k) is not False for k in (
            'live_selection_changed','delivery_enabled','trade_approved')):
        raise ValueError('NOT_A_SAFE_RESEARCH_HANDOFF')
    date=handoff['requested_asof']
    state=handoff['state']
    out={'asof':date,'mode':'READ_ONLY_RESEARCH_COMPARISON','native_top5_count':None,
         'additional_technical_count':None,'additional_trade_approved_count':None}
    if state in ('PRICE_ONLY_AGGREGATE_NOT_ADJUDICATED','HOLD_RESEARCH_INPUT'):
        return out|{'status':state,'primary_limitation':handoff['reason']}
    if state!='NATIVE_JOINED_RESEARCH_ONLY':
        raise ValueError('UNKNOWN_RESEARCH_HANDOFF_STATE')
    r=handoff['result']
    if r['asof']!=date or any(r.get(k) is not False for k in (
            'live_selection_changed','delivery_enabled','trade_approved')):
        raise ValueError('NOT_MATCHING_READ_ONLY_NATIVE_RESEARCH')
    native=r['production_top5_unchanged']
    technical=r['research_shortlist_size']
    if (type(native) is not int or not 0<=native<=5 or type(technical) is not int or technical<0
            or handoff['research_shortlist_size']!=technical):
        raise ValueError('INVALID_RESEARCH_COMPARISON_COUNTS')
    known=set()
    eligible=[]
    native_seen=0
    for row in r['rows']:
        code=row['code']
        if not CODE.fullmatch(code) or code in known:
            raise ValueError('DUPLICATE_OR_INVALID_COMPARISON_CODE')
        known.add(code)
        if row['source']==NATIVE and row.get('research_plan') is None and not eligible:
            native_seen+=1
        elif row['source']==EXTRA and row.get('finance_state')=='NOT_ADJUDICATED_IN_NATIVE_POOL':
            eligible.append({'code':code,'stage':'TECHNICAL_ONLY_INDEPENDENT_FINANCE_REQUIRED'})
        else:
            raise ValueError('UNADJUDICATED_ROW_NOT_CLEARLY_LABELLED')
    if native_seen!=native or len(eligible)!=min(technical,5):
        raise ValueError('RESEARCH_COMPARISON_COUNTS_DO_NOT_RECONCILE')
    diag=r['diagnostics']
    return out|{'status':'VERIFIED_ARCHIVED_COMPARISON','native_top5_count':native,
                'additional_technical_count':technical,'additional_trade_approved_count':0,
                'new_names_at_signal_intersection':diag.get('ADDITIONAL_SIGNAL_PASSED',0),
                'blocked_at_geometry':diag.get('NO_SAFE_APPROACHABLE_CONFIRMED_BAND',0),
                'research_review_only':eligible}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--native',nargs=2,metavar=('ZIP','SHA256'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    h=run([(Path(f),sha) for f,sha in a.archive],a.asof,
          (Path(a.native[0]),a.native[1]) if a.native else None)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(mobile_summary(h),f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
