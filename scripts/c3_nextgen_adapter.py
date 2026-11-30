"""Legacy-compatible proposal/image objects, immutable plans and NO SEND output.

No Telegram transport or operating-ledger writer is present. A future activation
requires a separately reviewed integration into the existing authorization path.
"""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

from c3_nextgen_engine import VERSION, PATTERN_ORDER
from c3_top5_financial_selection import (classify, select, valid_entry, financial_points,
                                        REVIEW_SCOPE, independent_transport_failure, INDEPENDENT_POLICY)
from c3_watch5_delivery import choose, choose_reference

REPO = Path(__file__).resolve().parents[1]


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    binary = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(binary)


def require_isolated_output(path, source=None):
    path = Path(path).resolve()
    protected = [REPO, REPO/'receipts', REPO/'reports', REPO/'output/c3_top5']
    if path == REPO or any(path == p or p in path.parents for p in protected[1:]):
        raise ValueError('NG_OPERATING_PATH_FORBIDDEN')
    if source:
        source = Path(source).resolve()
        if path == source or source in path.parents or path in source.parents:
            raise ValueError('NG_SOURCE_OUTPUT_OVERLAP')
    return path


def integration_mode(value=None):
    mode = value or 'LEGACY'
    if mode not in ('LEGACY', 'SHADOW'):
        raise ValueError('NG_LIVE_ACTIVATION_REQUIRES_SEPARATE_APPROVAL')
    return mode


def map_candidate(analysis, expiry):
    p = analysis.get('representative_plan')
    if not p or not p.get('valid'):
        return None
    g, m = p['geometry'], analysis['metrics']
    gap = max(0, (m['close']-g['entry_high'])/m['close']*100)
    row = dict(code=analysis['code'], name=analysis['name'], market=analysis['market'],
               close=m['close'], asof_close=m['close'], score=m['score'],
               opportunity_score=round(m['score']-2*gap, 2), composite_score=round(m['score']-2*gap, 2),
               entry_low=g['entry_low'], entry_high=g['entry_high'], stop_ref=g['stop'],
               r1_ref=p['targets']['r1'], r2_ref=p['targets']['r2'], risk_pct=p['risk_pct'],
               entry_status=p['state'], status=p['state'], geometry_validated=True,
               rejection_reasons=[], entry_valid_until=expiry, bars=analysis['bars'],
               ma5=m['ma5'], ma20=m['ma20'], ma60=m['ma60'], atr14=m['atr14'],
               pivot_support=p['support']['low'], rvol=m['rvol'], rs20pp=m['rs']*100,
               return20_pct=m['r20']*100, volume=analysis['bars'][-1]['volume'],
               support=p['support']['low'], plan_id=p['plan_id'], pattern=p['pattern'],
               shadow_only=True, trade_approved=False)
    # Pending/below-range diagnostics cannot satisfy an existing approved class.
    if not valid_entry(row, allow_watch=True):
        return None
    return row


def proposals(analyses, financial, baseline_selection, asof, expiry, blocked):
    if financial.get('asof') != asof:
        raise ValueError('NG_FINANCIAL_DATE_MISMATCH')
    evidence = financial.get('researched', [])+financial.get('excluded', [])
    facts = {r['ticker']: r for r in evidence}
    if len(facts) != len(evidence):
        raise ValueError('NG_FINANCIAL_DUPLICATE_ISSUER')
    states = {'QUALIFIED_BASIC_FINANCIAL_RISK': 'PASS',
              'REVIEW_FAILED_FINANCIAL_GATE': 'REJECTED_FINANCIAL_RISK',
              'REJECTED_FINANCIAL_RISK': 'REJECTED_FINANCIAL_RISK',
              'ERROR_FINANCIAL_EVIDENCE': 'ERROR',
              'REVIEW_INSUFFICIENT_EVIDENCE': 'REVIEW_REQUIRED'}
    verdicts = {code: states[classify(row, asof)] for code, row in facts.items()}
    shared = bool(baseline_selection.get('shared_system_error'))
    for row in evidence:
        for key in ('filing_date', 'interim_filing_date'):
            if row.get(key):
                try:
                    if datetime.strptime(row[key], '%Y-%m-%d').strftime('%Y%m%d') > asof:
                        shared = True
                except (ValueError, TypeError):
                    shared = True
        if verdicts[row['ticker']] == 'ERROR' and not independent_transport_failure(row, evidence):
            shared = True
    if any(str(e.get('api_status')) in ('010', '011', '012', '020', '800', '900', '901')
           for row in evidence for e in row.get('source_observations', [])):
        shared = True
    scope_ok = baseline_selection.get('financial_observation_coverage_complete') is True
    budget_unreviewed = bool(baseline_selection.get('financial_interest_budget_deferred_count', 0))
    technical_unknown = bool(baseline_selection.get('technical_scope_unverified_codes'))
    mapped = []
    for a in analyses:
        if not a['formal_scope_candidate'] or a['code'] in blocked:
            continue
        row = map_candidate(a, expiry)
        if row:
            row.update(financial_verdict=verdicts.get(a['code'], 'REVIEW_REQUIRED'), top5=False)
            mapped.append(row)
    missing = {r['code'] for r in mapped}-facts.keys()
    passed = [r for r in mapped if verdicts.get(r['code']) == 'PASS']
    passed_codes = {r['code'] for r in passed}
    # Financial quality normalization and the legacy final sort execute in the
    # existing selector. The full observation/common-error checks remain above.
    f = {**financial, 'aggregate_policy': 'ISOLATED_ISSUER_FAILURES_V1',
         'request_scope': REVIEW_SCOPE, 'researched': [r for r in financial.get('researched', []) if r['ticker'] in passed_codes],
         'excluded': [], 'status': 'FINANCIAL_RESEARCH_GATE_PASSED' if passed else 'NO_CANDIDATES'}
    selection = select(dict(asof=asof, entry_valid_until=expiry, candidates=passed), f)
    mapped_by_code = {r['code']: r for r in passed}
    # The legacy selector intentionally returns compact delivery summaries.
    # Restore the validated chart object by ID; do not treat a summary as bars.
    selected = [deepcopy(mapped_by_code[r['code']]) for r in selection['selected']]
    status = ('ERROR' if shared or not scope_ok else 'HOLD_DATA_INCOMPLETE' if technical_unknown else
              'HOLD_FINANCIAL_UNVERIFIED' if missing or budget_unreviewed else
              'TOP5_READY' if selected else 'CASH_NO_ELIGIBLE')
    if status not in ('TOP5_READY', 'CASH_NO_ELIGIBLE'):
        selected = []
    selection.update(asof=asof, selected=selected, selected_count=len(selected),
                     operational_status=status, financial_verdicts=verdicts,
                     aggregate_policy=INDEPENDENT_POLICY,
                     shadow_only=True, live_delivery_allowed=False,
                     selection_approval_complete=False,
                     live_approval_block_reason='SHADOW_OUTPUT_REQUIRES_SEPARATE_ACTIVATION_AND_PRODUCTION_VALIDATION',
                     financial_scope_complete=scope_ok and not missing and not budget_unreviewed,
                     shared_system_error=shared, missing_financial_codes=sorted(missing))
    selected_codes = {r['code'] for r in selected}
    for r in mapped:
        r['top5'] = r['code'] in selected_codes
    report = dict(asof=asof, candidates=mapped)
    watch = choose(report, selection, set(blocked))
    references = choose_reference(report, selection, dict(asof=asof, candidates=mapped),
                                  financial, set(blocked) | {r['code'] for r in watch})
    # The alternative order is calculated only for comparison, never selected.
    by_analysis = {a['code']: a for a in analyses}
    def opportunity_key(row):
        a = by_analysis[row['code']]; p = a['representative_plan']
        role = {'PROTECTED_HL': 0, 'BOS_RETEST': 1, 'PIVOT_CLUSTER': 2,
                'RECENT_PIVOT': 3, 'COMPRESSION_BOX': 4}.get(p['support']['role'], 5)
        distance = max(0, (row['close']-row['entry_high'])/row['close']*100)
        age = len(a['bars'])-1-p.get('trigger', len(a['bars'])-1)
        return (0 if row['entry_status'] == 'ENTRY_READY' else 1,
                PATTERN_ORDER[row['pattern']], age, distance, role,
                -(p['r1_upside_pct'] or 0), -a['metrics']['rs'],
                -(financial_points(facts[row['code']]) or 0), row['code'])
    alternative = sorted(passed, key=opportunity_key)
    return dict(selection=selection, top5=selected, watch5=watch, references=references,
                mapped=mapped, financial_verdicts=verdicts,
                alternative_rank_requires_approval=[r['code'] for r in alternative],
                ranking_mode='EXISTING_FINAL_SORT_PRESERVED', actual_telegram_sent=0)


def preserve_plan(root, plan):
    root = require_isolated_output(root)
    path = root/'plans'/(plan['plan_id'].replace(':', '_')+'.json')
    value = dict(plan_id=plan['plan_id'], **plan['original_plan'])
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise ValueError('NG_IMMUTABLE_PLAN_OVERWRITE_FORBIDDEN')
    else:
        write(path, value)
    return path


def scan_reference(original_plan, analysis):
    """Read-only comparison for an explicitly supplied plan, never a holding guess."""
    if original_plan.get('code') != analysis.get('code'):
        raise ValueError('NG_ORIGINAL_PLAN_ISSUER_MISMATCH')
    initial = original_plan['initial_structural_stop']
    plan = analysis.get('representative_plan')
    new_stop = plan['geometry']['stop'] if plan else None
    return dict(original_plan=deepcopy(original_plan), new_asof=analysis['asof'],
                scan_reference_stop=new_stop,
                proposed_raise_stop=new_stop if plan and plan.get('valid') and new_stop is not None
                and new_stop > initial and new_stop < analysis['metrics']['close'] else None,
                lower_reference_adopted=False, original_changed=False,
                actual_holding_inferred=False, automatic_portfolio_management=False,
                reason='SEPARATE_SCAN_REFERENCE_INITIAL_PLAN_REMAINS_AUTHORITATIVE')


def render(root, analyses, proposal, financial, asof, expiry, font_dir=None, synthetic=False):
    """Reuse the existing classic renderer, then explicitly label SHADOW output."""
    from PIL import Image, ImageDraw, ImageFont
    from PIL.PngImagePlugin import PngInfo
    root = require_isolated_output(root)
    by_code = {a['code']: a for a in analyses}
    grouped = [(kind, row) for kind, rows in [('TOP5_PROPOSAL', proposal['top5']),
               ('WATCH5_PROPOSAL', proposal['watch5']), ('FINANCIAL_REFERENCE', proposal['references'])]
               for row in rows]
    included = {r['code'] for _, r in grouped}
    research = sorted((a for a in analyses if a['research_observation_only'] and a['code'] not in included),
                      key=lambda a: (-a['metrics']['rs'], a['code']))[:5]
    for a in research:
        row = map_candidate(a, expiry)
        if row:
            grouped.append(('RESEARCH_FILTER_EXCLUDED', row))
    included = {r['code'] for _, r in grouped}
    diagnostics = sorted((a for a in analyses if a['metrics'].get('legacy_candidate')
                          and not a.get('pharmaceutical_biotech_excluded') and a['code'] not in included),
                         key=lambda a: (-a['metrics']['score'], a['code']))[:5]
    for a in diagnostics:
        pending = map_candidate(a, expiry)
        if pending:
            grouped.append(('DIAGNOSTIC_FINANCIAL_APPROVAL_PENDING', pending))
            continue
        m = a['metrics']
        row = dict(code=a['code'], name=a['name'], market=a['market'], close=m['close'],
                   score=m['score'], opportunity_score=m['score'], bars=a['bars'],
                   status='PASS_RISK_GEOMETRY', entry_status='WATCH', geometry_validated=False,
                   entry_low=None, entry_high=None, stop_ref=None, r1_ref=None, r2_ref=None,
                   risk_pct=None, pivot_support=None, rejection_reasons=a['reasons'],
                   entry_valid_until=expiry)
        grouped.append(('DIAGNOSTIC_NO_VALID_PLAN', row))
    # There can be no official PNG when there is no eligible proposal. Research
    # images, when present, are separately named and never called TOP5/WATCH5.
    if not grouped:
        write(root/'image_manifest.json', dict(asof=asof, images=[], count=0, shadow_only=True))
        return []
    selected_codes = {r['code'] for r in proposal['top5']}
    pool = dict(asof=asof, entry_valid_until=expiry, candidates=[deepcopy(r) for _, r in grouped])
    if synthetic:
        pool['fixture_kind'] = 'SYNTHETIC_NOT_MARKET_SELECTION'
    selection = dict(asof=asof, selected=[r for r in pool['candidates'] if r['code'] in selected_codes],
                     financial_verdicts=proposal['financial_verdicts'])
    staging = root/'image_inputs'
    for name, data in [('pool.json', pool), ('selection.json', selection), ('financial.json', financial)]:
        write(staging/name, data)
    env = {k: v for k, v in os.environ.items() if not any(x in k.upper() for x in ('TOKEN', 'API_KEY', 'AUTH_KEY'))}
    env['PYTHONPATH'] = str(REPO/'scripts')+os.pathsep+env.get('PYTHONPATH', '')
    if font_dir:
        env['C3_FONT_DIR'] = str(font_dir)
    completed = subprocess.run([sys.executable, str(REPO/'scripts/c3_all_candidate_report.py'),
        '--pool', str(staging/'pool.json'), '--selection', str(staging/'selection.json'),
        '--financial', str(staging/'financial.json'), '--out', str(root/'classic_charts')],
        env=env, capture_output=True, text=True, timeout=120)
    if completed.returncode:
        raise ValueError('NG_CLASSIC_RENDER_FAILED:'+completed.stderr[-500:])
    manifest = json.loads((root/'classic_charts/manifest.json').read_text())
    kinds = {row['code']: kind for kind, row in grouped}
    font = ImageFont.truetype(str(Path(font_dir or '/usr/share/fonts/truetype/nanum')/'NanumGothic.ttf'), 20)
    images = []
    for row in manifest['candidates']:
        path = root/'classic_charts'/row['image']
        a = by_code[row['code']]; p = a['representative_plan']; kind = kinds[row['code']]
        with Image.open(path) as original:
            im = original.convert('RGB'); meta = original.info['c3_candidate']
        draw = ImageDraw.Draw(im)
        draw.rectangle((43, 319, 1357, 341), fill=(246, 226, 176))
        draw.text((700, 319), ('합성 기능 검증 · 실제 종목 아님 · ' if synthetic else 'SHADOW 비교용 · 실전 승인 아님 · ')+kind, font=font,
                  fill=(105, 62, 17), anchor='ma')
        subtitle = (f"{p['pattern']} · 지지구역 {p['support']['low']:,.0f}~{p['support']['high']:,.0f} · {p['support']['role']}"
                    if p else '유효한 신규 매수계획 없음 · 구조·회복·지지 근거 확인 필요')
        draw.text((70, 405), subtitle, font=font, fill=(58, 92, 71))
        identity = dict(code=a['code'], asof=asof, kind=kind, plan_id=p['plan_id'] if p else None,
                        entry_low=row['entry_low'], entry_high=row['entry_high'], stop=row['stop_ref'],
                        risk_pct=row['risk_pct'], r1=row['r1_ref'], r2=row['r2_ref'],
                        algorithm_version=VERSION, shadow_only=True, trade_approved=False)
        identity['source_kind'] = 'SYNTHETIC_LOGIC_FIXTURE' if synthetic else 'VERIFIED_KRX_ARCHIVE'
        info = PngInfo(); info.add_text('c3_candidate', meta)
        info.add_text('c3_nextgen', json.dumps(identity, ensure_ascii=False, sort_keys=True))
        target = root/'images'/(kind+'_'+a['code']+'.png'); target.parent.mkdir(exist_ok=True)
        im.save(target, pnginfo=info, optimize=True)
        with Image.open(target) as check:
            assert json.loads(check.info['c3_nextgen']) == identity
            assert check.size == (1400, 1710)
            check.verify()
        images.append(dict(identity, file=str(target.relative_to(root)),
                           sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    write(root/'image_manifest.json', dict(asof=asof, count=len(images), images=images, shadow_only=True))
    return images


def delivery_dry_run(root, images, proposal, expiry, clock=None):
    root = require_isolated_output(root)
    clock = clock or datetime.now(timezone.utc)
    expired = datetime.fromisoformat(expiry) <= clock
    objects = []
    seen = set()
    for image in images:
        code = image['code']
        if code in seen:
            raise ValueError('NG_DUPLICATE_DRY_RUN_PHOTO')
        seen.add(code)
        if hashlib.sha256((root/image['file']).read_bytes()).hexdigest() != image['sha256']:
            raise ValueError('NG_DELIVERY_IMAGE_SHA_MISMATCH')
        if image['kind']=='RESEARCH_FILTER_EXCLUDED' or image['kind'].startswith('DIAGNOSTIC_'):
            continue
        objects.append(dict(code=code, channel=image['kind'], image=image['file'],
                            image_sha256=image['sha256'], transport='NOT_CONSTRUCTED',
                            would_send=False, reason='SHADOW_NO_LIVE_PATH'))
    proof = dict(status='DRY_RUN', objects=objects, prepared_object_count=len(objects),
                 telegram_photos_sent=0, message_ids=[], network_calls=0,
                 live_delivery_allowed=False, operating_reservation_created=False,
                 operating_receipt_created=False, expired=expired,
                 live_admission_evaluated=False, duplicate_objects=False,
                 checks=['PNG_SHA256', 'UNIQUE_SYMBOL', 'CHANNEL_SEPARATION', 'NO_HTTP_BRANCH'])
    write(root/'telegram_dry_run.json', proof)
    return proof
