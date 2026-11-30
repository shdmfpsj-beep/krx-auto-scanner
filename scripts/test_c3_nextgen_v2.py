"""Operating NG regressions: original-candle approval, pending WATCH and risk math."""
from copy import deepcopy
from datetime import datetime,timedelta
from pathlib import Path
import json
import unittest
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
    def test_pending_watch_has_no_fabricated_buy_prices(self):
        c=source()['candidates'][0]
        self.assertTrue(c['structure_watch_verified'])
        for key in ('entry_low','entry_high','stop_ref','risk_pct'):self.assertIsNone(c[key])
    def test_unrecomputed_watch_is_not_an_approved_scope(self):
        self.assertFalse(approval_scope(source()['candidates'][0])['verified'])
    def test_original_sixty_candles_reproduce_pending_watch_scope(self):
        g=source();checked=attach_and_verify(g,g)
        self.assertTrue(approval_scope(checked['candidates'][0])['verified'])
        self.assertFalse(approval_scope(checked['candidates'][0])['required'])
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
    def test_invalid_new_plan_cannot_change_a_previously_supplied_plan(self):
        from c3_nextgen_adapter import scan_reference
        g=source();a=analyze_symbol(g['candidates'][0]['bars'],'KOSPI','111111','합성',-.2,'FIXTURE_ONLY')
        original=dict(code='111111',initial_structural_stop=105,plan_id='INITIAL')
        previous=deepcopy(original);r=scan_reference(original,a)
        self.assertEqual(original,previous);self.assertFalse(r['original_changed']);self.assertFalse(r['lower_reference_adopted'])


if __name__=='__main__':unittest.main()
