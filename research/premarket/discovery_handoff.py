"""Run private NEXTGEN research only on an explicit market date and pinned inputs."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from combined_discovery import _run_verified_panel as combine
from discovery_coverage import snapshot
from research_replay import native_status
from scanner import digest_check, load_archives, valid_day

ROLE='NEXTGEN_OFFLINE_RESEARCH_HANDOFF_V1'
NATIVE_COMBINED_INPUTS={'execution_outcome.json','candidate_decisions.json',
    'nextgen_full_market.jsonl','qualified_chart_pool.json','duplicate_signal_audit.json',
    'financial_selection_research.json'}


def hold(result, why):
    return result|{'state':'HOLD_RESEARCH_INPUT','reason':why,'research_shortlist_size':None}


def run(price_specs, asof, native_spec=None):
    if not valid_day(asof):
        raise ValueError('INVALID_REQUESTED_MARKET_DATE')
    panel=load_archives(price_specs)
    frame, calendar, bars, provenance=panel
    result={'schema':ROLE,'requested_asof':asof,'latest_observed_market_date':calendar[-1],
            'price_sources':provenance,'live_selection_changed':False,'delivery_enabled':False,
            'trade_approved':False}
    if asof not in calendar:
        return hold(result,'REQUESTED_DATE_MISSING_NO_SUBSTITUTION')
    i=calendar.index(asof)
    if i<40:
        return hold(result,'REQUESTED_DATE_INSUFFICIENT_HISTORY')
    if native_spec is not None:
        native, native_sha=native_spec
        digest_check(native,native_sha)
        with ZipFile(native) as z:
            if len(z.namelist())!=len(set(z.namelist())):
                raise ValueError('NATIVE_ARCHIVE_HAS_DUPLICATES')
            execution=json.loads(z.read('execution_outcome.json'))
            native_inputs_complete=NATIVE_COMBINED_INPUTS.issubset(z.namelist())
        if execution.get('asof')!=asof:
            why='NATIVE_DATE_MISMATCH'
        elif not native_inputs_complete:
            why='MISSING_NATIVE_MARKET_OR_DECISION_INPUTS'
        else:
            try:
                native_status(native,asof)
            except ValueError as error:
                if str(error)!='NEEDS_MATCHING_COMPLETED_CASH_OR_TOP5_ARCHIVE':
                    raise
                why='NATIVE_RECEIPT_NOT_COMPLETED_CASH_OR_TOP5'
            else:
                if i<59:
                    return hold(result,'NEEDS_FULL_NATIVE_60_SESSION_WINDOW')
                combined=combine(panel,native,native_sha)
                if combined['asof']!=asof:
                    raise ValueError('RESEARCH_RESULT_ASOF_MISMATCH')
                return result|{'state':'NATIVE_JOINED_RESEARCH_ONLY','result':combined,
                               'research_shortlist_size':combined['research_shortlist_size']}
    else:
        why='NO_SAME_DATE_NATIVE_RECEIPT'
    # No stale, unverified, or unsupported native record gets to write prices,
    # rank stocks, or imply admission. Only an aggregate observation is exported.
    aggregate=snapshot(frame,calendar,bars,asof)
    return result|{'state':'PRICE_ONLY_AGGREGATE_NOT_ADJUDICATED','reason':why,
                   'aggregate':aggregate,'research_shortlist_size':None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',action='append',nargs=2,required=True)
    p.add_argument('--asof',required=True)
    p.add_argument('--native',nargs=2,metavar=('ZIP','SHA256'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    result=run([(Path(f),h) for f,h in a.archive],a.asof,
               (Path(a.native[0]),a.native[1]) if a.native else None)
    with a.out.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
