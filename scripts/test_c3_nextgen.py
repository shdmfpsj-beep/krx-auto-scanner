"""Production module boundaries, causal paths and isolated image/DRY_RUN tests."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import os
import unittest

import c3_nextgen_logic as logic
from c3_nextgen_structure import (normalize, market_structure, pattern_events,
                                  support_zones, resistance_zones)
from c3_nextgen_engine import analyze_symbol, analyze_market, indicators, VERSION
from c3_nextgen_adapter import (integration_mode, map_candidate, proposals, preserve_plan,
                                require_isolated_output, render, delivery_dry_run, scan_reference, REPO)
from c3_nextgen_shadow import run, normalize_payloads
from c3_top5_financial_selection import valid_entry
from test_c3_approval_scope import fact, financial

ASOF = '20261120'
EXPIRY = '2026-11-23T15:30:00+09:00'


def source_rows():
    start = datetime.strptime(ASOF, '%Y%m%d')-timedelta(days=59)
    return [dict(date=(start+timedelta(days=i)).strftime('%Y%m%d'), open=9890., high=10020.,
                 low=9780., close=9900., volume=1000000., value=9900000000.) for i in range(60)]


def analysis(code='111111', state='ENTRY_READY', close=9900):
    rows = source_rows(); rows[-1].update(close=close, high=max(10020, close))
    zone = dict(id='TEST_ZONE', role='PROTECTED_HL', low=9800, high=10000, known=50,
                rationale='SYNTHETIC_CONFIRMED_STRUCTURE', source_ids=['TEST'])
    geometry = dict(valid=True, entry_low=9800, entry_high=10000, stop=9600, risk=.04,
                    rr1=1.25, reasons=[])
    original = dict(code=code, first_selected_date=ASOF, algorithm_version=VERSION,
                    initial_structural_stop=9600, initial_entry_low=9800, initial_entry_high=10000,
                    actual_user_entry_price=None)
    plan = dict(plan_id='NG:'+code, pattern='P3', valid=True, state=state, geometry=geometry,
                targets=dict(r1=10500, r2=None, reason=None), risk_pct=4, support=zone,
                r1_upside_pct=5, original_plan=original)
    return dict(code=code, name='합성 검증', market='KOSPI', asof=ASOF, bars=rows,
                metrics=dict(close=close, score=70, ma5=9900, ma20=9900, ma60=9900,
                             atr14=240, rvol=1, rs=.03, r20=.05, value20=9.9e9,
                             failed_legacy_filters=[]), representative_plan=plan,
                formal_scope_candidate=True, research_observation_only=False)


def baseline(**changes):
    value = dict(shared_system_error=False, financial_observation_coverage_complete=True,
                 financial_interest_budget_deferred_count=0, technical_scope_unverified_codes=[])
    value.update(changes)
    return value


class CausalEngineTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((REPO/'release_checks/nextgen/Synthetic_OHLCV_Fixtures.json').read_text())

    def test_major_and_internal_pivot_occurrence_confirmation_and_use(self):
        bars = [logic.Bar(**x) for x in self.fixture['major_pivot']]
        before = market_structure(bars[:6])
        self.assertFalse(any(p['degree'] == 'MAJOR' for p in before['pivots']))
        pivot = next(p for p in market_structure(bars)['pivots'] if p['degree'] == 'MAJOR')
        self.assertEqual((pivot['occurred'], pivot['confirmed'], pivot['recognized'], pivot['available_from']), (3, 6, 6, 7))

    def test_whole_structure_path_prefix_invariance(self):
        bars = [logic.Bar(**x) for x in self.fixture['major_structure_turns']]
        full = market_structure(bars)
        for end in (24, 38, 40, 49, 59, 64):
            with self.subTest(end=end):
                short = market_structure(bars[:end+1])
                self.assertEqual(short['trace'], full['trace'][:end+1])
                self.assertEqual(short['events'], [e for e in full['events'] if e['t'] <= end])

    def test_full_pattern_events_do_not_use_future_bars(self):
        bars = [logic.Bar(**x) for x in self.fixture['major_structure_turns']]
        full = pattern_events(bars, market_structure(bars))
        for end in (35, 49, 59, 65):
            short = pattern_events(bars[:end+1], market_structure(bars[:end+1]))
            expected = [e for e in full['events'] if e['trigger'] <= end]
            self.assertEqual(short['events'], expected)

    def test_structure_break_cannot_be_recovered_by_large_volume(self):
        bars = [logic.Bar(**x) for x in self.fixture['major_structure_turns']]
        trace = market_structure(bars)['trace']
        self.assertEqual(trace[64]['direction'], 'DOWN_CANDIDATE')
        huge = list(bars); huge[64] = logic.Bar(bars[64].o, bars[64].h, bars[64].l, bars[64].c, 1e15, 1e15)
        self.assertEqual(market_structure(huge)['trace'][64]['direction'], trace[64]['direction'])

    def test_confirmed_supports_are_not_retroactive_or_unlimited_width(self):
        bars = [logic.Bar(**x) for x in self.fixture['major_structure_turns']]
        structure = market_structure(bars)
        zones = support_zones(bars, structure['pivots'], structure['trace'], 59)
        self.assertTrue(all(z['known'] < 59 for z in zones))
        self.assertTrue(all(not z['active'] or z['high']-z['low'] <= logic.atr14(bars[:60]) for z in zones))

    def test_second_pullback_remains_an_independent_opportunity(self):
        bars = [logic.Bar(**x) for x in self.fixture['normal_pullback']]
        model = logic.PullbackModel(90, 95, 5, (100, 103))
        trace = [model.step(b) for b in bars+[logic.Bar(113, 114, 101, 106)]]
        self.assertEqual(trace[-1]['observed_count'], 2)
        self.assertFalse(trace[-1]['first_verified'])
        self.assertNotEqual(trace[-1]['state'], 'INVALIDATED')

    def test_left_censored_origin_does_not_claim_first(self):
        model = logic.PullbackModel(90, 95, 5, (100, 103), False)
        traces = [model.step(logic.Bar(**x)) for x in self.fixture['normal_pullback']]
        self.assertTrue(all(not t['first_verified'] for t in traces))
        self.assertEqual(traces[-1]['origin'], 'LEFT_CENSORED')

    def test_window_censored_uptrend_does_not_get_replacement_avwap_anchor(self):
        turns = [90,95,92,100,96,106,102,110,106,114,111,118,115,120,117,123]
        values = [100*(a+(b-a)*j/4) for a,b in zip(turns,turns[1:]) for j in range(4)]
        rows = source_rows()
        for row, c in zip(rows, values):
            row.update(open=c-20, high=c+100, low=c-100, close=c, value=c*1e6)
        result = analyze_symbol(rows, 'KOSPI', '111111', '합성', 0, 'source')
        self.assertEqual(result['structure']['latest']['direction'], 'UPTREND')
        self.assertFalse(result['structure']['latest']['origin_verified'])
        self.assertIsNone(result['avwap'])

    def test_wick_above_resistance_is_not_a_close_break(self):
        bars = [logic.Bar(**x) for x in self.fixture['major_structure_turns'][:39]]
        old = bars[-1]
        bars[-1] = logic.Bar(old.o, 1000, old.l, old.c, old.v, old.value)
        result = market_structure(bars)['trace'][-1]
        self.assertNotIn('BOS_UP', result['events'])
        self.assertEqual(result['direction'], 'DOWNTREND')

    def test_compression_requires_next_close_direction_and_can_break_down(self):
        bars = [logic.Bar(**x) for x in self.fixture['compression']]
        box = logic.compression_box(bars, 10)
        self.assertEqual(logic.compression_direction(box, logic.Bar(100, 102, 99, 101), 10), 'NO_CONFIRMED_DIRECTION')
        self.assertEqual(logic.compression_direction(box, logic.Bar(100, 102, 99, 101), 11), 'UP')
        self.assertEqual(logic.compression_direction(box, logic.Bar(100, 101, 98, 99), 11), 'DOWN')

    def test_real_adapter_rejects_missing_turnover_instead_of_bar_default(self):
        rows = source_rows(); del rows[1]['value']
        with self.assertRaises(KeyError): normalize(rows)

    def test_bad_dates_duplicates_and_incomplete_series_rejected(self):
        for mutate in (lambda r: r.pop(), lambda r: r[1].update(date=r[0]['date']),
                       lambda r: r[1].update(date='20261301')):
            rows = source_rows(); mutate(rows)
            with self.assertRaises(ValueError): normalize(rows)

    def test_all_market_benchmarks_require_both_markets(self):
        with self.assertRaisesRegex(ValueError, 'BENCHMARK_MISSING'):
            analyze_market([dict(market='KOSPI', code='111111', name='합성', bars=source_rows())], 'source')

    def test_all_valid_series_enter_structure_even_if_legacy_filter_fails(self):
        rows = source_rows()
        result = analyze_symbol(rows, 'KOSPI', '111111', '합성', .01, 'source')
        self.assertFalse(result['metrics']['legacy_candidate'])
        self.assertEqual(len(result['structure']['trace']), 60)
        self.assertEqual(result['strength_vector']['value20'], 9.9e9)
        self.assertFalse(result['trade_approved'])

    def test_volume_phase_preserves_dry_pullback_without_buying_pressure_claim(self):
        b = lambda v: logic.Bar(100, 102, 99, 101, v, 1e9)
        phase = logic.volume_phase([b(100)]*3, [b(25)]*3, b(35), [b(200)]*20)
        self.assertTrue(phase['dry_pullback'])
        self.assertLess(phase['rvol'], .4)
        self.assertFalse(phase['actual_institutional_flow_observed'])


class IntegrationBoundaryTests(unittest.TestCase):
    def proposed(self, analyses=None, f=None, previous=None, blocked=None):
        return proposals(analyses or [analysis()], f or financial(fact()), previous or baseline(),
                         ASOF, EXPIRY, blocked or set())

    def test_legacy_is_default_and_live_activation_not_accepted(self):
        self.assertEqual(integration_mode(), 'LEGACY')
        self.assertEqual(integration_mode('SHADOW'), 'SHADOW')
        with self.assertRaisesRegex(ValueError, 'SEPARATE_APPROVAL'): integration_mode('NEXTGEN')

    def test_proposal_uses_existing_financial_gate_and_final_sort(self):
        a, b = analysis(), analysis('222222'); b['metrics']['score'] = 95
        f = financial(fact(quality_100=dict(score=90, comparison_signature=['safety'])), fact('222222'))
        result = self.proposed([a, b], f)
        self.assertEqual([r['code'] for r in result['top5']], ['111111', '222222'])
        self.assertFalse(result['selection']['live_delivery_allowed'])
        self.assertEqual(result['ranking_mode'], 'EXISTING_FINAL_SORT_PRESERVED')

    def test_new_opportunity_order_is_calculated_but_not_activated(self):
        a, b = analysis(), analysis('222222')
        b['representative_plan']['pattern'] = 'P1'
        f = financial(fact(quality_100=dict(score=90, comparison_signature=['safety'])), fact('222222'))
        result = self.proposed([a, b], f)
        self.assertEqual([r['code'] for r in result['top5']], ['111111', '222222'])
        self.assertEqual(result['alternative_rank_requires_approval'], ['222222', '111111'])

    def test_independent_unverified_issuer_does_not_block_pass(self):
        result = self.proposed([analysis(), analysis('222222')], financial(fact(), fact('222222', 'REVIEW_REQUIRED')))
        self.assertEqual([r['code'] for r in result['top5']], ['111111'])
        self.assertEqual(result['financial_verdicts']['222222'], 'REVIEW_REQUIRED')
        self.assertEqual([r['code'] for r in result['references']], ['222222'])

    def test_common_financial_error_blocks_all_proposals(self):
        result = self.proposed(previous=baseline(shared_system_error=True))
        self.assertEqual(result['selection']['operational_status'], 'ERROR')
        self.assertFalse(result['top5']); self.assertFalse(result['watch5']); self.assertFalse(result['references'])

    def test_proven_issuer_local_transport_error_keeps_other_pass(self):
        good = fact(source_observations=[dict(state='FETCH', endpoint='fnlttSinglAcntAll', api_status='000')])
        bad = fact('222222', 'ERROR', error='TimeoutError', source_observations=[
            dict(state='ERROR', endpoint='fnlttSinglAcntAll', http_status=504)])
        result = self.proposed([analysis(), analysis('222222')], financial(good, bad))
        self.assertEqual([r['code'] for r in result['top5']], ['111111'])
        self.assertEqual(result['financial_verdicts']['222222'], 'ERROR')

    def test_unexplained_issuer_error_is_not_relabelled_cash(self):
        result = self.proposed(f=financial(fact(verdict='ERROR', error='UNKNOWN_IDENTITY_FAILURE')))
        self.assertEqual(result['selection']['operational_status'], 'ERROR')
        self.assertFalse(result['top5'])

    def test_missing_required_review_budget_prevents_cash_claim(self):
        result = self.proposed(previous=baseline(financial_interest_budget_deferred_count=1))
        self.assertEqual(result['selection']['operational_status'], 'HOLD_FINANCIAL_UNVERIFIED')
        self.assertFalse(result['top5'])

    def test_future_financial_date_never_passes(self):
        result = self.proposed(f=financial(fact(filing_date='2099-01-01')))
        self.assertFalse(result['top5'])
        self.assertEqual(result['financial_verdicts']['111111'], 'ERROR')
        self.assertEqual(result['selection']['operational_status'], 'ERROR')

    def test_production_plan_contract_is_separate_from_new_scan(self):
        a = analysis(); original = deepcopy(a['representative_plan']['original_plan'])
        original['initial_structural_stop'] = 9700
        result = scan_reference(original, a)
        self.assertEqual(result['original_plan']['initial_structural_stop'], 9700)
        self.assertEqual(result['scan_reference_stop'], 9600)
        self.assertIsNone(result['proposed_raise_stop'])
        self.assertFalse(result['lower_reference_adopted'])
        self.assertIsNone(original['actual_user_entry_price'])

    def test_original_plan_of_another_symbol_is_rejected(self):
        original = analysis('222222')['representative_plan']['original_plan']
        with self.assertRaisesRegex(ValueError, 'ISSUER_MISMATCH'): scan_reference(original, analysis())

    def test_invalid_new_plan_cannot_propose_a_stop_raise(self):
        a = analysis(); original = deepcopy(a['representative_plan']['original_plan'])
        original['initial_structural_stop'] = 9300
        a['representative_plan']['valid'] = False
        self.assertIsNone(scan_reference(original, a)['proposed_raise_stop'])

    def test_watch_and_reference_channels_do_not_overlap(self):
        rows = [analysis(), analysis('222222', 'WATCH', 10400), analysis('333333')]
        f = financial(fact(), fact('222222'), fact('333333', 'REVIEW_REQUIRED'))
        result = self.proposed(rows, f)
        groups = [{r['code'] for r in result[k]} for k in ('top5', 'watch5', 'references')]
        self.assertEqual([len(x) for x in groups], [1, 1, 1])
        self.assertFalse(groups[0] & groups[1] or groups[1] & groups[2] or groups[0] & groups[2])

    def test_recent_symbol_block_cannot_be_bypassed_by_new_plan_id(self):
        result = self.proposed(blocked={'111111'})
        self.assertFalse(result['top5']); self.assertFalse(result['watch5']); self.assertFalse(result['references'])

    def test_pending_or_below_range_is_not_watch5(self):
        for state, close in [('RECOVERY_PENDING', 9900), ('BELOW_ENTRY_RECOVERY_PENDING', 9700)]:
            self.assertIsNone(map_candidate(analysis(state=state, close=close), EXPIRY))

    def test_fixed_structure_stop_precedes_risk_cap_and_exact5_allowed(self):
        over = logic.entry_geometry(10000, 10200, 9400, 10100, 400, 10050, 11000)
        self.assertEqual(over['stop'], 9200); self.assertFalse(over['valid'])
        exact = logic.entry_geometry(9900, 10000, 9700, 10000, 400, 9950, 11000)
        self.assertTrue(exact['valid']); self.assertEqual(exact['risk'], .05)

    def test_missing_target_is_not_synthesized(self):
        g = logic.entry_geometry(10000, 10200, 10000, 10100, 400, 10050, None)
        self.assertFalse(g['valid']); self.assertEqual(g['reasons'], ['NO_CONFIRMED_R1'])

    def test_immutable_original_plan_id_cannot_be_overwritten(self):
        p = analysis()['representative_plan']
        with TemporaryDirectory() as tmp:
            path = preserve_plan(Path(tmp), p); before = path.read_bytes()
            preserve_plan(Path(tmp), p)
            changed = deepcopy(p); changed['original_plan']['initial_structural_stop'] = 9300
            with self.assertRaisesRegex(ValueError, 'OVERWRITE_FORBIDDEN'): preserve_plan(Path(tmp), changed)
            self.assertEqual(path.read_bytes(), before)

    def test_output_cannot_point_to_operating_records_or_source(self):
        for path in (REPO, REPO/'receipts/new', REPO/'reports/c3_paper', REPO/'output/c3_top5/new'):
            with self.assertRaises(ValueError): require_isolated_output(path)
        with self.assertRaises(ValueError): require_isolated_output('/tmp/ng_source/out', '/tmp/ng_source')

    def test_source_failure_retains_first_error_and_never_calls_downstream(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp); archive = root/'input/source.zip'; archive.parent.mkdir()
            archive.write_bytes(b'invalid archive')
            with patch('c3_nextgen_shadow.legacy_rescan') as legacy, patch('c3_nextgen_shadow.render') as image:
                result = run(archive, '0'*64, ASOF, root/'output')
            self.assertEqual(result['status'], 'SOURCE_DATA_ERROR')
            self.assertEqual(result['first_error'], 'SOURCE_ARCHIVE_SHA256_MISMATCH')
            self.assertFalse(result['technical_started']); legacy.assert_not_called(); image.assert_not_called()
            self.assertFalse((root/'output/financial_pool_gate.json').exists())

    def test_zip_and_new_output_can_share_a_parent_like_actions_workspace(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp); archive = root/'source.zip'; archive.write_bytes(b'invalid archive')
            result = run(archive, '0'*64, ASOF, root/'ng_full_market')
            self.assertEqual(result['status'], 'SOURCE_DATA_ERROR')
            self.assertEqual(result['first_error'], 'SOURCE_ARCHIVE_SHA256_MISMATCH')
            self.assertEqual(archive.read_bytes(), b'invalid archive')

    def test_dry_run_rejects_duplicate_objects_and_modified_images(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp); p = root/'a.png'; p.write_bytes(b'bytes')
            image = dict(code='111111', kind='TOP5_PROPOSAL', file='a.png', sha256=hashlib.sha256(b'bytes').hexdigest())
            with self.assertRaisesRegex(ValueError, 'DUPLICATE'): delivery_dry_run(root, [image, image], {}, EXPIRY)
            p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'SHA_MISMATCH'): delivery_dry_run(root, [image], {}, EXPIRY)

    def test_expiry_cannot_turn_dry_run_into_live_delivery(self):
        with TemporaryDirectory() as tmp:
            result = delivery_dry_run(Path(tmp), [], {}, EXPIRY, datetime(2026, 11, 24, tzinfo=timezone.utc))
            self.assertTrue(result['expired']); self.assertFalse(result['live_delivery_allowed'])
            self.assertEqual(result['network_calls'], 0)

    def test_synthetic_positive_png_uses_legacy_renderer_and_matches_prices(self):
        font = Path(os.environ.get('C3_FONT_DIR', '/usr/share/fonts/truetype/nanum'))
        if not (font/'NanumGothic.ttf').is_file(): self.skipTest('Korean chart runtime not installed')
        from PIL import Image
        a = analysis(); f = financial(fact()); proposal = self.proposed([a], f)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch('urllib.request.urlopen', side_effect=AssertionError('NETWORK_FORBIDDEN')):
                images = render(root, [a], proposal, f, ASOF, EXPIRY, font, synthetic=True)
                dry = delivery_dry_run(root, images, proposal, EXPIRY)
            self.assertEqual(len(images), 1)
            with Image.open(root/images[0]['file']) as im:
                meta = json.loads(im.info['c3_nextgen'])
                self.assertEqual((meta['entry_low'], meta['entry_high'], meta['stop']), (9800, 10000, 9600))
                self.assertEqual(meta['source_kind'], 'SYNTHETIC_LOGIC_FIXTURE')
            self.assertEqual(dry['prepared_object_count'], 1)
            self.assertEqual(dry['telegram_photos_sent'], 0)

    def test_production_guard_hashes_unchanged(self):
        guard = json.loads((REPO/'release_checks/nextgen/production_guard.json').read_text())
        for name, sha in guard['files'].items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((REPO/name).read_bytes()).hexdigest(), sha)


if __name__ == '__main__':
    unittest.main()
