"""ULTIMATE v0.1: offline additive candidate discovery, entry, and local finance review."""
import argparse
import json
from pathlib import Path
from discovery_handoff import run
from finance_review_prep import prepare
from pilot_compare import EXTRA, mobile_summary


def package(handoff):
    """Never overwrite native selections or treat a research band as approved."""
    summary = mobile_summary(handoff)
    finance = prepare(handoff)
    result = {'version':'ULTIMATE_RESEARCH_TRIAL_0_1', 'comparison':summary,
              'research_entry_plans':[], 'research_watch_only':[], 'review_state':finance['state'],
              'trade_approved':False,'delivery_enabled':False,'live_selection_changed':False}
    if summary['status']!='VERIFIED_ARCHIVED_COMPARISON':
        return result
    # This output cannot be passed to the finance request or entry path.
    for w in handoff['result'].get('research_watch_only',[]):
        if w.get('state')!='WATCH_ONLY_NO_ENTRY_NO_FINANCE' or w.get('trade_approved') is not False:
            raise ValueError('INVALID_RESEARCH_WATCH')
        b=w['price_structure_reference']
        result['research_watch_only'].append({'code':w['code'],'market':w['market'],
             'state':'WATCH_ONLY_NO_ENTRY_NO_FINANCE','asof_close_in_observed_reaction':True,
             'support_reference':b['structural_stop'],'resistance_reference':b['resistance_reference'],
             'trade_approved':False})
    local_ids={request['code']:request['request_id'] for request in finance['requests']}
    for row in handoff['result']['rows']:
        if row['source']!=EXTRA:
            continue
        plan=row['research_plan']
        result['research_entry_plans'].append({
            'code':row['code'], 'independent_signal':row['route'],
            'observed_market_relative_5d_pp':row['relative_5d_pp'],
            'observed_turnover_share_multiple':row['turnover_share_multiple'],
            'turnover_is_not_net_investor_flow':True,
            'entry_low':plan['entry_low'], 'entry_high':plan['entry_high'],
            'structural_stop_close_rule':plan['structural_stop'],
            'planned_risk_at_band_ceiling_pct':plan['planned_risk_pct_at_upper'],
            'first_resistance':plan['resistance_reference'],
            'headroom_to_first_resistance_pct':plan['headroom_to_resistance_pct_from_upper'],
            'entry_state':plan['entry_state'], 'expiry_policy':plan['expiry_policy'],
            'outside_band':'PASS', 'finance':'PENDING_INDEPENDENT_ISSUER_REVIEW',
            'unsent_local_review_id':local_ids[row['code']], 'trade_approved':False})
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--asof',required=True)
    parser.add_argument('--archive',action='append',nargs=2,required=True,metavar=('ZIP','SHA256'))
    parser.add_argument('--native',nargs=2,metavar=('ZIP','SHA256'))
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    data=run([(Path(f),h) for f,h in a.archive],a.asof,
             (Path(a.native[0]),a.native[1]) if a.native else None)
    view=package(data)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(view,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
