"""ULTIMATE v0.1: offline additive candidate discovery, entry, and local finance review."""
import argparse
import json
from pathlib import Path
from discovery_handoff import run
from finance_review_prep import prepare
from pilot_compare import EXTRA, mobile_summary
from watch_followup import run as run_followup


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


def join_archived_watch_study(view, study):
    """Expose milestones without merging later closes into the earlier selection."""
    comparison=view['comparison']
    if (comparison['status']!='VERIFIED_ARCHIVED_COMPARISON' or
            study.get('schema')!='ULTIMATE_WATCH_FOLLOWUP_V1' or
            study.get('origin')!=comparison['asof'] or
            any(study.get(k) is not False for k in
                ('trade_approved','delivery_enabled','live_selection_changed'))):
        raise ValueError('WATCH_STUDY_NOT_TIED_TO_VERIFIED_ORIGIN')
    seen={r['code']:r['market'] for r in view['research_watch_only']}
    marks={r['code']:r['market'] for r in study['rows']}
    if len(marks)!=len(study['rows']) or seen!=marks:
        raise ValueError('WATCH_STUDY_ORIGIN_CODES_DIVERGE')
    dated=study['asof']
    count=study['verified_followup_sessions']
    if type(count) is not int or not 1<=count<=5 or dated<=study['origin']:
        raise ValueError('WATCH_STUDY_NOT_DISTINCT_LATER_SESSION')
    for r in study['rows']:
        if r.get('trade_approved') is not False:
            raise ValueError('WATCH_STUDY_ROW_NOT_READ_ONLY')
    return view|{'later_watch_study':{
        'origin':study['origin'],'checked_through':dated,
        'sessions_verified':count,'role':'LATER_READ_ONLY_NOT_SELECTION_INPUT',
        'rows':[{'code':r['code'],'state':r['state'],
            'consists_of_later_evidence':True,'used_in_origin_selection':False}
            for r in study['rows']],
        'awaiting_further_archives':study['awaiting_further_archives'],
        'selection_modified':False,'trade_approved':False}}


def evaluate(asof, archives, native=None, follow=()):
    if follow and native is None:
        raise ValueError('FOLLOWUP_REQUIRES_SAME_DATE_NATIVE_ARCHIVE')
    view=package(run(archives,asof,native))
    if not follow or view['comparison']['status']!='VERIFIED_ARCHIVED_COMPARISON':
        return view
    return join_archived_watch_study(view,run_followup(native,follow))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--asof',required=True)
    parser.add_argument('--archive',action='append',nargs=2,required=True,metavar=('ZIP','SHA256'))
    parser.add_argument('--native',nargs=2,metavar=('ZIP','SHA256'))
    parser.add_argument('--follow',action='append',nargs=2,default=[],metavar=('ZIP','SHA256'))
    parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    pin=lambda spec:(Path(spec[0]),spec[1])
    if a.follow and not a.native:
        parser.error('--follow requires --native')
    view=evaluate(a.asof,[pin(spec) for spec in a.archive],
                  pin(a.native) if a.native else None,[pin(spec) for spec in a.follow])
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(view,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
