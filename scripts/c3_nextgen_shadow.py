"""Verified raw full-market NG SHADOW execution. Never runs a live workflow.

The legacy workflow calculation is re-executed unchanged on raw KRX responses.
Recorded official financial responses are re-evaluated, not copied verdicts.
Results are comparisons only; no operating record or network sender is called.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
from pathlib import Path
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from unittest.mock import patch
import zipfile

from c3_source_archive import archive_payloads, ENDPOINTS
from c3_balanced_validation import embedded, recent_signals
from c3_balanced_financials import collect_balanced, SnapshotCache, digest
from c3_top5_financial_selection import (select, financial_review_candidates,
                                        attach_support_evidence, INDEPENDENT_POLICY, REVIEW_SCOPE)
from c3_nextgen_engine import analyze_market, VERSION
from c3_nextgen_adapter import (require_isolated_output, write, proposals, preserve_plan,
                                render, delivery_dry_run, integration_mode)
from c3_watch5_delivery import choose, choose_reference

REPO = Path(__file__).resolve().parents[1]


def hashes(paths):
    return {str(f.relative_to(REPO)): hashlib.sha256(f.read_bytes()).hexdigest()
            for p in paths for f in ([p] if p.is_file() else p.rglob('*')) if f.is_file()}


def normalize_payloads(payloads, days):
    data = defaultdict(dict); names = {}; excluded = Counter()
    for day in days:
        for market, endpoint in ENDPOINTS.items():
            for r in payloads[(day, endpoint)]:
                code = r['ISU_CD']; key = (market, code); names[key] = r['ISU_NM']
                values = [float(str(r[k]).replace(',', '')) for k in
                          ('TDD_OPNPRC', 'TDD_HGPRC', 'TDD_LWPRC', 'TDD_CLSPRC', 'ACC_TRDVOL', 'ACC_TRDVAL')]
                if min(values) <= 0:
                    excluded['ZERO_TURNOVER_ROW'] += 1
                    continue
                data[key][day] = dict(zip(('open', 'high', 'low', 'close', 'volume', 'value'), values), date=day)
    result = []; invalid = {}
    for key in names:
        if len(data[key]) != 60:
            invalid[key] = 'INCOMPLETE_POSITIVE_60_SESSION_SERIES'; continue
        bars = [data[key][d] for d in days]
        if any(abs(bars[i]['close']/bars[i-1]['close']-1) > .35 for i in range(1, 60)):
            invalid[key] = 'PRICE_DISCONTINUITY_ABOVE_35PCT_UNCERTIFIED'; continue
        result.append(dict(market=key[0], code=key[1], name=names[key], bars=bars))
    latest = [(m, r['ISU_CD'], r['ISU_NM']) for m, endpoint in ENDPOINTS.items()
              for r in payloads[(days[-1], endpoint)]]
    if len({code for _, code, _ in latest}) != len(latest):
        raise ValueError('NG_DUPLICATE_CROSS_MARKET_CODE')
    return result, invalid, latest, dict(excluded)


def legacy_rescan(archive, sha, asof, provenance, root, font_dir=None):
    work = root/'legacy'; work.mkdir()
    prefix = ('import c3_source_archive,json,zipfile,hashlib,urllib.request,time\n'
              f'_binary=open({str(archive)!r},"rb").read()\n'
              f'assert hashlib.sha256(_binary).hexdigest()=={sha!r}\n'
              f'_payloads,_files,_check=c3_source_archive.archive_payloads(_binary,{sha!r},{asof!r})\n'
              f'c3_source_archive.collect_source=lambda *a,**kw:(_payloads,{provenance!r})\n'
              'time.sleep=lambda *a,**kw:None\n'
              'urllib.request.urlopen=lambda *a,**kw:(_ for _ in ()).throw(AssertionError("NG_RESCAN_NETWORK_FORBIDDEN"))\n')
    code = prefix+embedded('Collect KRX sessions and render one classic image per stock')
    env = {k: v for k, v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN', 'API_KEY', 'AUTH_KEY'))}
    env.update(PYTHONPATH=str(REPO/'scripts')+os.pathsep+env.get('PYTHONPATH', ''),
               GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REF_NAME='nextgen-shadow',
               C3_MANUAL_ASOF=asof, C3_MANUAL_LIVE_DELIVERY='false', C3_TEST_SEND_TELEGRAM='false',
               C3_FINANCIAL_MODEL='balanced', C3_APPROVAL_POLICY=INDEPENDENT_POLICY,
               GITHUB_RUN_ID='NEXTGEN_OFFLINE_SHADOW')
    if font_dir:
        env['C3_FONT_DIR'] = str(font_dir)
    p = subprocess.run([sys.executable, '-c', code], cwd=work, env=env,
                       capture_output=True, text=True, timeout=180)
    (root/'legacy_rescan.log').write_text(p.stdout+p.stderr)
    if p.returncode:
        raise ValueError('NG_LEGACY_RAW_RESCAN_FAILED')
    src = work/'output/c3_top5'
    return src, [json.loads((src/(name+'.json')).read_text()) for name in
                 ('receipt', 'entry_geometry_audit', 'qualified_chart_pool')]


def replay_financial(archive, geometry, pool, root, asof):
    observations = {}; mapping = None; records_checked = 0
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if name.startswith('financial_cache/documents/') and not name.endswith('/'):
                target = root/'recorded_financial_cache/documents'/Path(name).name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))
            if name == 'financial_cache/listed_corp_codes.json':
                mapping = json.loads(z.read(name))['mapping']
            if not name.startswith('financial_cache/observations/') or not name.endswith('.json'):
                continue
            row = json.loads(z.read(name))
            if 'payload' not in row:
                continue
            if digest(row['payload']) != row['sha256']:
                raise ValueError('NG_RECORDED_FINANCIAL_SHA_MISMATCH')
            identity = row['identity']
            key = json.dumps([identity['endpoint'], identity['params']], sort_keys=True)
            old = observations.get(key)
            if old is None or row['observed_at'] > old['observed_at']:
                observations[key] = row
            records_checked += 1
    if mapping is None:
        raise ValueError('NG_RECORDED_ISSUER_MAPPING_MISSING')
    def recorded(endpoint, params, key):
        row = observations.get(json.dumps([endpoint, params], sort_keys=True))
        if row is None:
            raise ValueError('NG_RECORDED_FINANCIAL_RESPONSE_MISSING')
        return deepcopy(row['payload'])
    def no_document(*args, **kwargs):
        raise ValueError('RECORDED_DOCUMENT_MISSING')
    def forbidden(*args, **kwargs):
        raise AssertionError('NG_FINANCIAL_NETWORK_FORBIDDEN')
    stocks = [dict(ticker=c['code'], name=c['name']) for c in financial_review_candidates(geometry)]
    with patch('urllib.request.urlopen', forbidden), patch.dict(os.environ, {'GITHUB_RUN_ID': 'NEXTGEN_OFFLINE_SHADOW'}):
        financial = collect_balanced(datetime.strptime(asof, '%Y%m%d').date(), stocks, 'R'*40,
            datetime.now().date(), SnapshotCache(root/'recorded_financial_cache'), request=recorded,
            get_corps=lambda key: mapping, document_fetch=no_document)
    financial.update(aggregate_policy=INDEPENDENT_POLICY, request_scope=REVIEW_SCOPE,
                     observation_mode='RECORDED_OFFICIAL_RESPONSES_REEVALUATED_NO_NEW_API',
                     verified_archived_response_count=records_checked,
                     newly_queried_financial_api=False)
    selection = select(attach_support_evidence(geometry, pool), financial)
    write(root/'financial_pool_gate.json', financial)
    write(root/'legacy_financial_selection.json', selection)
    return financial, selection


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False, sort_keys=True) if isinstance(v, (dict, list)) else v
                             for k, v in row.items()})


def run(archive, expected_sha, asof, output, artifact_id=None, run_id=None, font_dir=None, make_images=True,
        allow_financial_hold=False):
    started = time.monotonic()
    archive = Path(archive).resolve(); output = require_isolated_output(output, archive)
    font_dir = Path(font_dir).resolve() if font_dir else None
    if output.exists():
        raise ValueError('NG_NEW_OUTPUT_DIRECTORY_REQUIRED')
    output.mkdir(parents=True)
    protected = [REPO/'receipts', REPO/'reports/c3_paper/paper_ledger.json']
    before = hashes(protected)
    state = dict(schema='C3_NEXTGEN_EXECUTION_V1', algorithm_version=VERSION, asof=asof,
                 mode='SHADOW', status='RUNNING', stage='SOURCE', orders_enabled=False,
                 telegram_photos_sent=0, main_changed=False, operating_records_changed=False,
                 technical_started=False, financial_started=False, images_started=False,
                 first_error=None, live_algorithm_activated=False, actual_profitability_verified=False)
    state['implementation_files_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((REPO/'scripts').glob('c3_nextgen_*.py'))}
    state['source_commit_sha'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    state['uncommitted_implementation'] = bool(subprocess.check_output(
        ['git', 'status', '--porcelain', '--']+[str(REPO/'scripts'/n) for n in state['implementation_files_sha256']],
        cwd=REPO, text=True).strip())
    try:
        binary = archive.read_bytes()
        payloads, raw_files, verification = archive_payloads(binary, expected_sha, asof)
        days = sorted({d for d, e in payloads})
        provenance = dict(source='VERIFIED_SAME_SESSION_ARCHIVE', asof=asof,
                          original_run_id=run_id, artifact_id=artifact_id, sha256=expected_sha,
                          verification=verification)
        write(output/'source_verification.json', dict(**provenance, raw_response_count=len(payloads),
            raw_file_hashes={name: hashlib.sha256(raw).hexdigest() for name, raw in raw_files.items()}))
        series, invalid, latest, raw_excluded = normalize_payloads(payloads, days)
        state.update(stage='TECHNICAL', technical_started=True)
        legacy_root, (receipt, geometry, pool) = legacy_rescan(archive, expected_sha, asof, provenance, output, font_dir)
        if receipt.get('source_integrity', {}).get('session_count') != 60:
            raise ValueError('NG_LEGACY_SOURCE_NOT_COMPLETE')
        sessions = days
        blocked = recent_signals(asof, sessions, REPO/'receipts/c3_top5_daily', REPO/'reports/c3_paper/paper_ledger.json')
        unblocked_geometry = {**geometry, 'candidates': [r for r in geometry['candidates'] if r['code'] not in blocked]}
        analyses = analyze_market(series, expected_sha)
        legacy_codes = {r['code'] for r in geometry['candidates']}
        computed_codes = {r['code'] for r in analyses if r['metrics']['legacy_candidate']
                          and not r['pharmaceutical_biotech_excluded']}
        if legacy_codes != computed_codes:
            raise ValueError('NG_LEGACY_UNIVERSE_PARITY_FAILED')
        by_old = {r['code']: r for r in geometry['candidates']}
        for a in analyses:
            if a['code'] in by_old and a['metrics']['score'] != by_old[a['code']]['score']:
                raise ValueError('NG_LEGACY_SCORE_PARITY_FAILED')
        state.update(stage='FINANCIAL', financial_started=True)
        financial, legacy_selection = replay_financial(archive, unblocked_geometry, pool, output, asof)
        old_pool = {r['code']: r for r in pool['candidates']}
        old_report = dict(asof=asof, candidates=[dict(old_pool[c['code']],
            asof_close=old_pool[c['code']]['close'], status=c['entry_status'],
            composite_score=old_pool[c['code']]['opportunity_score'],
            financial_verdict=legacy_selection['financial_verdicts'].get(c['code']),
            top5=c['code'] in {r['code'] for r in legacy_selection['selected']})
            for c in unblocked_geometry['candidates']])
        old_watch = choose(old_report, legacy_selection, set(blocked))
        old_references = choose_reference(old_report, legacy_selection, unblocked_geometry, financial,
                                          set(blocked) | {r['code'] for r in old_watch})
        write(output/'legacy_channel_selection.json', dict(asof=asof,
            top5=[r['code'] for r in legacy_selection['selected']],
            watch5=[r['code'] for r in old_watch], references=[r['code'] for r in old_references],
            source='RECOMPUTED_RAW_AND_RECORDED_FINANCIAL_RESPONSES', actual_telegram_sent=0))
        proposal = proposals(analyses, financial, legacy_selection, asof, pool['entry_valid_until'], blocked)
        write(output/'shadow_selection.json', proposal)
        diagnostic_hold=(allow_financial_hold and proposal['selection']['operational_status']=='HOLD_FINANCIAL_UNVERIFIED')
        if proposal['selection']['operational_status'] not in ('TOP5_READY', 'CASH_NO_ELIGIBLE') and not diagnostic_hold:
            raise ValueError('NG_FINANCIAL_OR_APPROVAL_'+proposal['selection']['operational_status'])
        state['financial_hold_retained_as_diagnostic_only']=diagnostic_hold
        state['operational_status']=proposal['selection']['operational_status']
        verdicts = proposal['financial_verdicts']
        compare = []; prices = []; by_new = {a['code']: a for a in analyses}
        for market, code, name in latest:
            a = by_new.get(code); old = by_old.get(code, {}); plan = a['representative_plan'] if a else None
            row = dict(market=market, code=code, name=name, asof=asof, valid_data=a is not None,
                       legacy_candidate=code in legacy_codes,
                       legacy_top5=code in {r['code'] for r in legacy_selection['selected']},
                       nextgen_formal_candidate=a['formal_scope_candidate'] if a else False,
                       research_only=a['research_observation_only'] if a else False,
                       financial_verdict=verdicts.get(code, 'NOT_REVIEWED'),
                       rs20pp=a['metrics']['rs']*100 if a else None,
                       rvol=a['metrics']['rvol'] if a else None,
                       value20=a['metrics']['value20'] if a else None,
                       structure=a['structure']['latest']['direction'] if a else None,
                       pattern=plan['pattern'] if plan else None,
                       new_state=plan['state'] if plan else None,
                       old_entry_low=old.get('entry_low'), old_entry_high=old.get('entry_high'),
                       old_stop=old.get('stop_ref'), old_r1=old.get('r1_ref'), old_r2=old.get('r2_ref'),
                       new_entry_low=plan['geometry']['entry_low'] if plan else None,
                       new_entry_high=plan['geometry']['entry_high'] if plan else None,
                       new_stop=plan['geometry']['stop'] if plan else None,
                       new_r1=plan['targets']['r1'] if plan else None,
                       new_r2=plan['targets']['r2'] if plan else None,
                       new_risk_pct=plan['risk_pct'] if plan else None,
                       new_geometry_valid=plan['valid'] if plan else False,
                       new_hypothesis=plan['hypothesis'] if plan else None,
                       new_invalidation=plan['original_plan']['initial_invalidation'] if plan else None,
                       new_atr_at_plan=plan['original_plan']['initial_atr'] if plan else None,
                       new_attempted_low=plan['geometry'].get('attempted_low') if plan else None,
                       new_attempted_high=plan['geometry'].get('attempted_high') if plan else None,
                       support_role=plan['support']['role'] if plan else None,
                       support_reason=plan['support']['rationale'] if plan else None,
                       failed_legacy_filters=a['metrics']['failed_legacy_filters'] if a else [],
                       reasons=a['reasons'] if a else [invalid.get((market, code), 'NO_COMPLETE_VALID_SERIES')],
                       duplicate_20_session_block=code in blocked, shadow_only=True)
            compare.append(row)
            if a and (code in legacy_codes or plan is not None):
                prices.append(row)
            if plan and plan.get('valid'):
                preserve_plan(output, plan)
        write_csv(output/'full_market_selection_comparison.csv', compare)
        write_csv(output/'entry_stop_target_comparison.csv', prices)
        write_csv(output/'all_candidates_and_rejections.csv', compare)
        # Full per-symbol causal traces are retained for every existing candidate
        # and every fresh new structure candidate. Other rows keep compact facts.
        with (output/'full_market_analysis.jsonl').open('x') as stream:
            for a in analyses:
                detail = a['code'] in legacy_codes or a['new_structure_candidate']
                value = {k: v for k, v in a.items() if k not in ('bars', 'structure', 'pullback_trace', 'plans')}
                value['structure'] = a['structure'] if detail else a['structure']['latest']
                if detail:
                    value.update(pullback_trace=a['pullback_trace'], plans=a['plans'])
                stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False)+'\n')
        state.update(stage='IMAGES', images_started=make_images)
        images = render(output, analyses, proposal, financial, asof, pool['entry_valid_until'], font_dir) if make_images else []
        dry = delivery_dry_run(output, images, proposal, pool['entry_valid_until'])
        counts = Counter(verdicts.values())
        fresh_plans = [p for a in analyses for p in a['plans'] if p['trigger'] >= 56 and 'geometry' in p]
        summary = dict(asof=asof, source=provenance, sessions=60, raw_market_symbols=len(latest),
            valid_data_symbols=len(series), raw_excluded_rows=raw_excluded,
            legacy_technical_candidates=len(legacy_codes),
            nextgen_technical_candidates=sum(a['formal_scope_candidate'] for a in analyses),
            major_uptrend_structures=sum(a['structure']['latest']['direction']=='UPTREND' for a in analyses),
            fresh_pattern_symbols=sum(any(p['trigger'] >= 56 for p in a['plans']) for a in analyses),
            fresh_pattern_events_before_price={p: sum(any(q['pattern']==p and q['trigger'] >= 56
                for q in a['plans']) for a in analyses) for p in ('P1','P2','P3','P4','P5')},
            valid_new_structures_all_filters=sum(a['new_structure_candidate'] for a in analyses),
            research_filter_excluded=sum(a['research_observation_only'] for a in analyses),
            pattern_candidates={p: sum(a['pattern_counts'][p] > 0 for a in analyses) for p in ('P1','P2','P3','P4','P5')},
            structure_invalidated=sum(max([e['t'] for e in a['structure']['events'] if e['name']=='CHOCH_DOWN']+[-1])
                > max([e['t'] for e in a['structure']['events'] if e['name']=='BOS_UP']+[-1]) for a in analyses),
            major_downtrend_structures=sum(a['structure']['latest']['direction']=='DOWNTREND' for a in analyses),
            invalidation_definition='Observed CHoCH_DOWN after the last BOS_UP; initial downtrends are not counted as a broken observed uptrend',
            entry_plan_invalid=sum(any(not p['valid'] for p in a['plans']
                                      if p['trigger'] >= 56 and 'geometry' in p) for a in analyses),
            entry_geometry_invalid=sum(any(not p['geometry']['valid'] for p in a['plans']
                                          if p['trigger'] >= 56 and 'geometry' in p) for a in analyses),
            structural_risk_before_cap_above5=sum(any(p['geometry'].get('structural_risk_before_cap', 0) > .05
                for p in a['plans'] if p['trigger'] >= 56 and 'geometry' in p) for a in analyses),
            chase_or_distance_rejected=sum(any('FAR' in reason or 'CHASE' in reason for reason in a['reasons']) for a in analyses),
            low_rvol_structure_observations=sum(a['low_rvol_observation'] for a in analyses),
            low_rvol_valid_patterns=sum(a['low_rvol_valid_pattern'] for a in analyses),
            uptrend_rejected_by_legacy_filters=sum(a['structure']['latest']['direction']=='UPTREND'
                and not a['metrics']['legacy_candidate'] for a in analyses),
            low_risk_below_1_5pct=sum(any(p['geometry'].get('risk') is not None
                and p['geometry']['risk'] < .015 for p in a['plans']
                if p['trigger'] >= 56 and 'geometry' in p) for a in analyses),
            financial_reviewed=len(verdicts), financial_counts={k: counts.get(k, 0) for k in
                ('PASS', 'REJECTED_FINANCIAL_RISK', 'REVIEW_REQUIRED', 'ERROR')},
            financial_source='RECORDED_OFFICIAL_RESPONSES_REEVALUATED_NO_NEW_API',
            legacy_status=legacy_selection['operational_status'],
            shadow_status=proposal['selection']['operational_status'],
            legacy_top5=[r['code'] for r in legacy_selection['selected']],
            legacy_watch5=[r['code'] for r in old_watch],
            legacy_financial_references=[r['code'] for r in old_references],
            nextgen_top5_proposal=[r['code'] for r in proposal['top5']],
            nextgen_watch5_proposal=[r['code'] for r in proposal['watch5']],
            nextgen_financial_references=[r['code'] for r in proposal['references']],
            images=len(images), dry_run=dry, formal_universe_expanded=False,
            alternative_ranking_activated=False, legacy_universe_and_scores_identical=True,
            all_valid_series_analyzed=True, actual_profitability_verified=False)
        write(output/'shadow_summary.json', summary)
        state.update(status='COMPLETED', stage='COMPLETE', shadow_operational_status=summary['shadow_status'],
                     whole_market_executed=True, raw_market_symbols=len(latest), valid_data_symbols=len(series),
                     image_count=len(images), network_calls=0, source_archive_unchanged=hashlib.sha256(archive.read_bytes()).hexdigest()==expected_sha)
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) and str(error).startswith(('NG_', 'SOURCE_')) else type(error).__name__
        state.update(status='SOURCE_DATA_ERROR' if state['stage'] == 'SOURCE' else 'ERROR',
                     first_error=reason, failed_stage=state['stage'], stage='STOPPED',
                     exception_type=type(error).__name__, whole_market_executed=False)
    after = hashes(protected)
    state['operating_records_changed'] = before != after
    write(output/'operating_protection.json', dict(before=before, after=after, unchanged=before==after,
                                                   operating_workflow_modified=False, telegram_sent=0))
    if before != after:
        state.update(status='ERROR', first_error=state['first_error'] or 'NG_OPERATING_RECORD_CHANGED')
    state['elapsed_seconds'] = round(time.monotonic()-started, 3)
    write(output/'execution_result.json', state)
    return state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--asof', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--artifact-id', type=int)
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--font-dir', type=Path)
    parser.add_argument('--no-images', action='store_true')
    parser.add_argument('--allow-financial-hold', action='store_true',help='Finish comparison only; preserve HOLD, never approve or send')
    args = parser.parse_args()
    integration_mode('SHADOW')
    result = run(args.archive, args.sha256, args.asof, args.out, args.artifact_id,
                 args.run_id, args.font_dir, not args.no_images,args.allow_financial_hold)
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result['status'] == 'COMPLETED' else 1)


if __name__ == '__main__':
    main()
