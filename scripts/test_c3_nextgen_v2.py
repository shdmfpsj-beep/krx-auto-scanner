"""Operating NG regressions: original-candle approval, pending WATCH and risk math."""
from copy import deepcopy
from datetime import datetime,timedelta
from pathlib import Path
import json
import unittest
from tempfile import TemporaryDirectory
import os
from c3_nextgen_logic import Bar,PullbackModel
from c3_nextgen_price import entry_geometry
from c3_nextgen_structure import resistance_zones,market_structure,pattern_events
from c3_nextgen_engine import analyze_symbol
from c3_nextgen_operating import candidate,attach_and_verify,SCHEMA,priority
from c3_top5_financial_selection import select,approval_scope,validate_selection_approval,INDEPENDENT_POLICY
from c3_watch5_delivery import choose
from test_c3_approval_scope import fact,financial

ROOT=Path(__file__).resolve().parents[1]


def source():
    fixture=json.loads((ROOT/'release_checks/nextgen/Synthetic_OHLCV_Fixtures.json').read_text())
    end=datetime(2026,11,20)
    rows=[dict(date=(end-timedelta(days=59-i)).strftime('%Y%m%d'),
        **dict(zip(('open','high','low','close','volume','value'),[b[k] for k in ('o','h','l','c','v','value')])))
        for i,b in enumerate(fixture['major_structure_turns'][:60])]
    a=analyze_symbol(rows,'KOSPI','111111','합성',-.2,'FIXTURE_ONLY')
    c=candidate(a,'2026-11-23T15:30:00+09:00')
    assert c and c['entry_status']=='WATCH' and not c['geometry_validated']
    return dict(schema=SCHEMA,asof='20261120',source_id='FIXTURE_ONLY',
        entry_valid_until='2026-11-23T15:30:00+09:00',candidates=[c])


class PriceV2Tests(unittest.TestCase):
    def test_structure_band_does_not_conflict_with_unrelated_ma_envelope(self):
        a=entry_geometry(9900,10000,9700,8000,400,9950,11000)
        b=entry_geometry(9900,10000,9700,12000,400,9950,11000)
        self.assertTrue(a['valid']);self.assertEqual(a,b)
    def test_stop_fixed_before_cap_and_not_raised_to_rescue_empty_band(self):
        g=entry_geometry(10000,10200,9400,10100,400,10050,11000)
        self.assertEqual(g['stop'],9200);self.assertFalse(g['valid'])
        self.assertIn('EMPTY_EXECUTABLE_INTERSECTION',g['reasons'])
    def test_exact_five_percent_is_allowed_after_tick_rounding(self):
        g=entry_geometry(9900,10000,9700,10000,400,9950,11000)
        self.assertTrue(g['valid']);self.assertEqual(g['risk'],.05)
    def test_tick_floor_never_creates_more_than_five_percent(self):
        for stop_basis in (9700,9701,9709,9717,9729):
            g=entry_geometry(9800,10000,stop_basis,9990,333,9950,11000)
            if g['valid']:self.assertLessEqual((g['entry_high']-g['stop'])/g['entry_high'],.05)
    def test_missing_target_remains_unknown_and_blocks_executable_entry(self):
        g=entry_geometry(9900,10000,9700,10000,400,9950,None)
        self.assertFalse(g['valid']);self.assertIn('NO_CONFIRMED_R1',g['reasons'])
    def test_nonpositive_buffered_stop_is_a_safe_rejection(self):
        g=entry_geometry(10,11,10,10,30,10,15)
        self.assertFalse(g['valid']);self.assertEqual(g['reasons'],['INVALID_STOP'])
    def test_near_resistance_cannot_be_skipped_for_a_more_favorable_rr(self):
        g=entry_geometry(9900,10000,9700,10000,400,9950,9950)
        self.assertFalse(g['valid'])
    def test_rr_below_two_is_not_a_rejection(self):
        g=entry_geometry(9900,10000,9700,10000,400,9950,10100)
        self.assertTrue(g['valid']);self.assertLess(g['rr1'],2)
    def test_broken_high_does_not_revive_when_a_new_pivot_joins(self):
        bars=[Bar(100,102,98,100) for _ in range(24)]
        bars[16]=Bar(100,106,99,105)
        pivots=[dict(kind='H',center=10,known=14,price=104,id='old'),
                dict(kind='H',center=17,known=20,price=105,id='new')]
        zones=resistance_zones(bars,pivots,23)
        self.assertFalse(any('old' in z['source_ids'] for z in zones))
    def test_long_supported_correction_can_recover_without_counter_reset(self):
        m=PullbackModel(90,90,2,(98,100),True,max_age=None)
        m.step(Bar(100,104,99,103));m.step(Bar(102,103,98,100))
        for _ in range(12):m.step(Bar(100,101,98,100))
        row=m.step(Bar(100,104,99,103))
        self.assertEqual(row['state'],'RECOVERY');self.assertEqual(row['observed_count'],1)
    def test_all_pattern_paths_remain_causal_with_local_p3_added(self):
        f=json.loads((ROOT/'release_checks/nextgen/Synthetic_OHLCV_Fixtures.json').read_text())
        bars=[Bar(**b) for b in f['major_structure_turns']]
        full=pattern_events(bars,market_structure(bars))['events']
        for n in (39,49,59,65):
            short=pattern_events(bars[:n+1],market_structure(bars[:n+1]))['events']
            self.assertEqual(short,[e for e in full if e['trigger']<=n])


class OperatingBoundaryV2Tests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('C3_FONT_DIR') or Path('/usr/share/fonts/truetype/nanum/NanumGothic.ttf').is_file(),'Korean image font required')
    def test_valid_price_diagnostic_is_not_mislabeled_as_no_price_plan(self):
        from test_c3_nextgen import analysis
        from c3_nextgen_adapter import render,delivery_dry_run
        a=analysis();a['metrics']['legacy_candidate']=True
        a['pharmaceutical_biotech_excluded']=False
        p=dict(top5=[],watch5=[],references=[],financial_verdicts={'111111':'REVIEW_REQUIRED'})
        f=financial(fact(verdict='REVIEW_REQUIRED'))
        with TemporaryDirectory() as tmp:
            root=Path(tmp);images=render(root,[a],p,f,a['asof'],'2026-11-23T15:30:00+09:00',os.environ.get('C3_FONT_DIR'))
            self.assertEqual(images[0]['kind'],'DIAGNOSTIC_FINANCIAL_APPROVAL_PENDING')
            self.assertEqual(images[0]['entry_low'],9800)
            dry=delivery_dry_run(root,images,p,'2026-11-23T15:30:00+09:00')
            self.assertEqual(dry['prepared_object_count'],0)
    def test_pending_watch_has_no_fabricated_buy_prices(self):
        c=source()['candidates'][0]
        self.assertTrue(c['structure_watch_verified'])
        for key in ('entry_low','entry_high','stop_ref','risk_pct'):self.assertIsNone(c[key])
    def test_med_name_variant_cannot_enter_expanded_structure_watch(self):
        g=source();a=analyze_symbol(g['candidates'][0]['bars'],'KOSPI','111111','메드검증',-.2,'FIXTURE_ONLY')
        self.assertTrue(a['pharmaceutical_biotech_excluded']);self.assertIsNone(candidate(a,g['entry_valid_until']))
    def test_unrecomputed_watch_is_not_an_approved_scope(self):
        self.assertFalse(approval_scope(source()['candidates'][0])['verified'])
    def test_original_sixty_candles_reproduce_pending_watch_scope(self):
        g=source();checked=attach_and_verify(g,g)
        self.assertTrue(approval_scope(checked['candidates'][0])['verified'])
        self.assertFalse(approval_scope(checked['candidates'][0])['required'])
    def test_source_archive_identifier_cannot_change_the_selected_price_hypothesis(self):
        g=source();row=g['candidates'][0];observed=[]
        for source_id in ('ARCHIVE_A','ARCHIVE_B','REPACKAGED_IDENTICAL_RAW_DATA'):
            a=analyze_symbol(row['bars'],'KOSPI','111111','합성',-.2,source_id)
            p=a['representative_plan']
            observed.append((p['pattern'],p['hypothesis'],p['support'],p['geometry'],p['targets'],p['state']))
        self.assertTrue(all(p==observed[0] for p in observed))
    def test_reversal_initial_pattern_cannot_survive_a_later_pullback_as_early_entry(self):
        g=source();a=analyze_symbol(g['candidates'][0]['bars'],'KOSPI','111111','합성',-.2,'FIXTURE_ONLY')
        found=False
        for p in a['plans']:
            if p['pattern']=='P5' and any(r['t']>p['trigger'] and r['observed_count']>0 for r in a['pullback_trace']):
                found=True;self.assertFalse(p['valid'])
                self.assertIn('P5_INITIAL_PHASE_ENDED_AFTER_OBSERVED_PULLBACK',p['reasons'])
        self.assertTrue(found)
    def test_changed_prices_do_not_pass_the_source_reproduction_boundary(self):
        g=source();wrong=deepcopy(g);wrong['candidates'][0]['stop_ref']=100
        with self.assertRaisesRegex(ValueError,'RECOMPUTATION_MISMATCH'):attach_and_verify(wrong,g)
    def test_tampered_structure_state_cannot_authorize_watch(self):
        g=source();wrong=deepcopy(g);wrong['candidates'][0]['structure_state']='DOWNTREND'
        with self.assertRaisesRegex(ValueError,'RECOMPUTATION_MISMATCH'):attach_and_verify(wrong,g)
    def test_duplicate_original_issuer_is_rejected(self):
        g=source();g['candidates']*=2
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):attach_and_verify(g,g)
    def result(self,verdict):
        g=source();f=financial(fact(verdict=verdict));f['aggregate_policy']=INDEPENDENT_POLICY
        return g,f,select(attach_and_verify(g,g),f)
    def test_financial_pass_pending_watch_does_not_become_top5(self):
        g,f,s=self.result('QUALIFIED');self.assertEqual(s['selected'],[])
        self.assertEqual(s['operational_status'],'CASH_NO_ELIGIBLE')
        self.assertTrue(validate_selection_approval(s,g,f,g))
        row={**g['candidates'][0],'financial_verdict':'PASS','top5':False}
        watches=choose(dict(asof=g['asof'],candidates=[row]),s,set())
        self.assertEqual(len(watches),1);self.assertIsNone(watches[0]['distance_pct'])
    def test_review_finance_is_separate_and_cannot_enter_formal_watch(self):
        g,f,s=self.result('REVIEW_REQUIRED')
        row={**g['candidates'][0],'financial_verdict':'REVIEW_REQUIRED','top5':False}
        self.assertEqual(choose(dict(asof=g['asof'],candidates=[row]),s,set()),[])
        self.assertEqual(s['financial_verdicts']['111111'],'REVIEW_REQUIRED')
    def test_existing_recent_receipt_blocks_pending_watch(self):
        g,f,s=self.result('QUALIFIED');row={**g['candidates'][0],'financial_verdict':'PASS','top5':False}
        self.assertEqual(choose(dict(asof=g['asof'],candidates=[row]),s,{'111111'}),[])
    def test_missing_financial_request_is_system_hold_or_error_not_cash(self):
        g=source();f=financial();f['aggregate_policy']=INDEPENDENT_POLICY
        s=select(attach_and_verify(g,g),f)
        self.assertNotEqual(s['operational_status'],'CASH_NO_ELIGIBLE')
    def test_incomparable_quality_scores_cannot_veto_independent_basic_pass(self):
        from test_c3_top5_financial_selection import candidate as executable
        charts=[dict(executable(code),nextgen_schema=SCHEMA,nextgen_recomputed=True,pattern='P3')
                for code in ('111111','222222')]
        f=financial(fact('111111',quality_100=dict(score=70,comparison_signature=['a'])),
                    fact('222222',quality_100=dict(score=65,comparison_signature=['b'])))
        f['aggregate_policy']=INDEPENDENT_POLICY
        s=select(dict(schema=SCHEMA,asof='20261120',candidates=charts),f)
        self.assertEqual(s['operational_status'],'TOP5_READY')
        self.assertEqual(s['selected_count'],2)
    def budget_result(self,verdict):
        from test_c3_top5_financial_selection import candidate as executable
        charts=[dict(executable(str(111100+i)),nextgen_schema=SCHEMA,nextgen_recomputed=True,pattern='P3') for i in range(31)]
        f=financial(*(fact(r['code'],verdict=verdict) for r in charts[:30]));f['aggregate_policy']=INDEPENDENT_POLICY
        return select(dict(schema=SCHEMA,asof='20261120',candidates=charts),f)
    def test_budget_deferred_entry_prevents_empty_result_becoming_cash(self):
        result=self.budget_result('REVIEW_REQUIRED')
        self.assertEqual(result['operational_status'],'HOLD_DATA_INCOMPLETE')
        self.assertFalse(result['selected'])
    def test_budget_deferred_issuer_does_not_revoke_other_independent_passes(self):
        result=self.budget_result('QUALIFIED')
        self.assertEqual(result['operational_status'],'TOP5_READY')
        self.assertEqual(result['selected_count'],5)
    def test_invalid_new_plan_cannot_change_a_previously_supplied_plan(self):
        from c3_nextgen_adapter import scan_reference
        g=source();a=analyze_symbol(g['candidates'][0]['bars'],'KOSPI','111111','합성',-.2,'FIXTURE_ONLY')
        original=dict(code='111111',initial_structural_stop=105,plan_id='INITIAL')
        previous=deepcopy(original);r=scan_reference(original,a)
        self.assertEqual(original,previous);self.assertFalse(r['original_changed']);self.assertFalse(r['lower_reference_adopted'])
    def test_new_create_only_reservation_retains_a_copy_of_initial_plan(self):
        from c3_nextgen_operating import initial_plan_payload
        from c3_nextgen_structure import identifier
        from c3_nextgen_engine import VERSION
        p=dict(code='111111',initial_entry_low=9800,initial_entry_high=10000,initial_structural_stop=9600,
               holding_inferred=False,selection_is_shadow_only=False,algorithm_version=VERSION,
               first_selected_date='20261120',source_id='SYNTHETIC_SOURCE_ONLY')
        row=dict(code='111111',algorithm_version=VERSION,source_id='SYNTHETIC_SOURCE_ONLY',original_plan=p,plan_id='NG:'+identifier(p),
                 entry_low=9800,entry_high=10000,stop_ref=9600)
        result=initial_plan_payload([row]);p['initial_structural_stop']=9000
        self.assertEqual(result['111111']['plan']['initial_structural_stop'],9600)
        with self.assertRaisesRegex(ValueError,'INITIAL_PLAN_IDENTITY'):initial_plan_payload([row])


if __name__=='__main__':unittest.main()
