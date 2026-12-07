"""Read only: classify the next-session bar against a frozen research band."""
import argparse
import json
from datetime import datetime, time
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from evidence_pin import verify_native_evidence
from pivot_timing_audit import audit_band, next_session_observation
from scanner import digest_check, load_archives, valid_day


def origin(view, receipt, code):
    day=view.get('comparison',{}).get('asof')
    if (not isinstance(day,str) or not valid_day(day) or receipt.get('asof')!=day or
        view['comparison'].get('status')!='VERIFIED_ARCHIVED_COMPARISON' or
        any(view.get(k) is not False for k in ('trade_approved','delivery_enabled','live_selection_changed'))):
        raise ValueError('NOT_A_PINNED_RESEARCH_COMPARISON')
    policy=receipt['session_policy']
    expected=policy['entry_session']
    try:
        expiry=datetime.fromisoformat(policy['entry_valid_until'])
        expiry_kst=(expiry.astimezone(ZoneInfo('Asia/Seoul'))
                    if expiry.utcoffset() is not None else None)
    except (KeyError,TypeError,ValueError,OverflowError) as err:
        raise ValueError('ORIGIN_SESSION_POLICY_MISMATCH') from err
    # A regular full-day bar cannot witness a partial or extended entry window.
    # Special session hours require a separate, independently timed source.
    if (policy.get('asof')!=day or not valid_day(expected) or expected<=day
            or expiry_kst is None or expiry_kst.strftime('%Y%m%d')!=expected
            or expiry_kst.time()!=time(15,30)):
        raise ValueError('ORIGIN_SESSION_POLICY_MISMATCH')
    plans=[p for p in view['research_entry_plans'] if p.get('code')==code]
    if len(plans)!=1 or plans[0].get('trade_approved') is not False or plans[0].get('outside_band')!='PASS':
        raise ValueError('MISSING_UNIQUE_NONAPPROVED_PLAN')
    p=plans[0]
    b=audit_band(p['entry_low'],p['entry_high'],p['structural_stop_close_rule'])
    return day,expected,b


def evaluate(view, receipt, code, original, following=None):
    day,expected,band=origin(view,receipt,code)
    prior=verify_native_evidence(*original,day)
    fixed={'asof':day,'expected_observation_session':expected,
           'origin_regular_only_certified':prior['regular_session_certified'],
           'result_is_not_fill':True,'trade_approved':False,'delivery_enabled':False}
    if following is None:
        return fixed|{'state':'AWAITING_EXACT_NEXT_SESSION_SOURCE'}
    after=verify_native_evidence(*following,expected)
    if not after['regular_session_certified']:
        return fixed|{'state':'LATER_ARCHIVE_REGULAR_SCOPE_UNCERTIFIED'}
    prev_frame,prev_calendar,prev_bars,_=load_archives([original])
    next_frame,next_calendar,next_bars,_=load_archives([following])
    # In addition to the receipt date, enforce adjacency on the later
    # exchange session sequence rather than substituting a convenient bar.
    if prev_calendar[-1]!=day or next_calendar[-2:]!=[day,expected]:
        return fixed|{'state':'LATER_MARKET_CALENDAR_MISMATCH'}
    previous=prev_bars.get((day,code))
    witness=next_bars.get((day,code))
    if previous is None or previous!=witness:
        return fixed|{'state':'ORIGIN_BAR_DIVERGES_IN_LATER_ARCHIVE'}
    if not after['corporate_actions_certified']:
        return fixed|{'state':'LATER_CORPORATE_ACTION_COVERAGE_UNCERTIFIED'}
    return fixed|{'state':next_session_observation(band,previous,next_bars.get((expected,code)))}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trial',nargs=2,required=True)
    p.add_argument('--origin',nargs=2,required=True)
    p.add_argument('--following',nargs=2)
    p.add_argument('--code',required=True)
    a=p.parse_args()
    pin=lambda x:(Path(x[0]),x[1]) if x else None
    trial=pin(a.trial); start=pin(a.origin)
    digest_check(*trial)
    digest_check(*start)
    with ZipFile(start[0]) as z:
        receipt=json.loads(z.read('receipt.json'))
    print(json.dumps(evaluate(json.loads(trial[0].read_text()),receipt,a.code,start,pin(a.following)),
                     sort_keys=True))
