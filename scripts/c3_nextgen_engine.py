"""NG 1.0 full-market technical calculations; no I/O, approvals or API calls.

Existing filters remain the formal universe. Failed-filter valid structures are
reported separately. SHADOW proposals cannot become live selections by a score.
"""
from copy import deepcopy
from statistics import mean, median
import hashlib
import json

from c3_nextgen_logic import (atr14, legacy_score, entry_geometry, entry_class,
                             nearest_targets, round_tick, volume_phase, anchored_average)
from c3_nextgen_structure import (normalize, market_structure, pattern_events,
                                resistance_zones, support_zones, support_reactions, identifier)

VERSION = 'C3_NEXTGEN_SHADOW_1.0'
PATTERN_ORDER = {'P1': 0, 'P2': 1, 'P3': 2, 'P4': 3, 'P5': 4}
EXCLUDED_TERMS = ('제약', '바이오', '파마', '약품', '신약', '생명과학', '메디', '셀트리온')


def indicators(bars, benchmark):
    close = bars[-1].c
    ma5, ma20, ma60 = (mean(b.c for b in bars[-n:]) for n in (5, 20, 60))
    r20 = close/bars[-21].c-1
    rs = r20-benchmark
    rvol = bars[-1].v/mean(b.v for b in bars[-21:-1])
    distance = close/ma20-1
    low_distance = 1-min(b.l for b in bars[-10:])/close
    value20 = mean(b.value for b in bars[-20:])
    gates = {'LIQUIDITY_VALUE20_GE_1BN': value20 >= 1e9,
             'MA5_GE_MA20_GE_MA60': ma5 >= ma20 >= ma60,
             'CLOSE_GE_MA20': close >= ma20,
             'R20_2_TO_35PCT': .02 <= r20 <= .35,
             'POSITIVE_MARKET_RS': rs > 0,
             'MA20_DISTANCE_MINUS1_TO8PCT': -.01 <= distance <= .08,
             'LOW10_DISTANCE_1_TO8PCT': .01 <= low_distance <= .08,
             'RVOL_0_4_TO4': .4 <= rvol <= 4}
    return dict(close=close, ma5=ma5, ma20=ma20, ma60=ma60, r20=r20, rs=rs,
                rvol=rvol, distance_ma20=distance, low10_distance=low_distance,
                value20=value20, atr14=atr14(bars), legacy_filters=gates,
                failed_legacy_filters=[k for k, v in gates.items() if not v],
                score=legacy_score(rs, r20, distance, low_distance, rvol),
                legacy_candidate=all(gates.values()))


def _plan(event, bars, dates, pivots, source_id, code):
    t = event['trigger']; z = event['support']; b = bars[t]
    if t < 19:
        return dict(pattern=event['pattern'], trigger=t, valid=False, reasons=['MA20_NOT_AVAILABLE'])
    a = atr14(bars[:t+1])
    targets = nearest_targets(resistance_zones(bars, pivots, t), b.c, t)
    geometry = entry_geometry(z['low'], z['high'], event['invalidation'],
                              mean(x.c for x in bars[t-19:t+1]), a, b.c, targets['r1'])
    n = len(bars)-1
    reasons = list(geometry['reasons'])
    if n-t > 3:
        reasons.append('RECOVERY_TRIGGER_EXPIRED')
    if any(x.c < event['invalidation'] for x in bars[t+1:]):
        reasons.append('PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER')
    if any(x.c < z['low'] for x in bars[t+1:]):
        reasons.append('SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER')
    if geometry['valid']:
        # Frozen trigger-day geometry must also satisfy current distance gates.
        lo, hi, stop = geometry['entry_low'], geometry['entry_high'], geometry['stop']
        now_atr = atr14(bars)
        if hi < bars[-1].c-1.5*now_atr:
            reasons.append('ENTRY_TOO_FAR_FROM_CURRENT_CLOSE')
        if lo > bars[-1].c+.5*now_atr:
            reasons.append('ENTRY_ABOVE_CURRENT_CLOSE_LIMIT')
        if hi > bars[-1].c+now_atr:
            reasons.append('ENTRY_CHASE_LIMIT_CURRENT')
        if targets['r1'] <= max(hi, bars[-1].c):
            reasons.append('R1_NOT_ABOVE_CURRENT_CLOSE')
        if stop >= bars[-1].c:
            reasons.append('STOP_NOT_BELOW_CURRENT_CLOSE')
    valid = geometry['valid'] and not reasons
    state = (entry_class(geometry['entry_low'], geometry['entry_high'], bars[-1].c, valid=valid)
             if geometry['valid'] else 'PASS_GEOMETRY')
    immutable = dict(algorithm_version=VERSION, code=code, first_selected_date=dates[-1],
                     selection_is_shadow_only=True, signal_observed_date=dates[t],
                     source_id=source_id, initial_entry_low=geometry['entry_low'],
                     initial_entry_high=geometry['entry_high'], initial_structural_stop=geometry['stop'],
                     initial_pattern=event['pattern'], initial_support=deepcopy(z),
                     initial_invalidation=event['invalidation'], initial_atr=a,
                     initial_r1=targets['r1'], initial_r2=targets['r2'],
                     initial_hypothesis=event['hypothesis'], actual_user_entry_price=None,
                     holding_inferred=False)
    plan_id = 'NG:'+identifier(immutable)
    impulse = bars[event.get('impulse_start', t):event.get('pullback_start', t)]
    pullback = bars[event.get('pullback_start', t):t]
    phase = volume_phase(impulse, pullback, bars[t], bars[t-20:t] if t >= 20 else None)
    start = event.get('impulse_start', t)
    before = bars[max(0, start-20):start]
    impulse_ratio = (median(x.v for x in impulse)/median(x.v for x in before)
                     if len(impulse) >= 3 and len(before) == 20 else None)
    phase.update(impulse_value_median=median(x.value for x in impulse) if impulse else None,
                 pullback_value_median=median(x.value for x in pullback) if pullback else None,
                 impulse_volume_to_prior20_median=impulse_ratio,
                 impulse_participation_expanded=impulse_ratio >= 1.2 if impulse_ratio is not None else None,
                 impulse_close_change_pct=(impulse[-1].c/impulse[0].c-1)*100 if impulse else None,
                 pullback_range_median=median(x.h-x.l for x in pullback) if pullback else None,
                 down_candle_volume_median=median(x.v for x in pullback if x.c < x.o)
                 if any(x.c < x.o for x in pullback) else None,
                 price_recovery_confirmed=True, actual_institutional_flow_observed=False)
    r1_upside = ((targets['r1']/geometry['entry_high']-1)*100
                 if geometry['entry_high'] and targets['r1'] else None)
    r2_upside = ((targets['r2']/geometry['entry_high']-1)*100
                 if geometry['entry_high'] and targets['r2'] else None)
    return dict(plan_id=plan_id, original_plan=immutable, pattern=event['pattern'],
                hypothesis=event['hypothesis'], trigger=t, trigger_date=dates[t],
                signal_use_session_index=t+1, signal_not_backdated=True,
                valid=valid, geometry=geometry, reasons=list(dict.fromkeys(reasons)),
                support=z, support_reactions=support_reactions(z, bars, n), targets=targets,
                r1_upside_pct=r1_upside, r2_upside_pct=r2_upside, volume_phase=phase,
                state=state, risk_pct=geometry['risk']*100 if geometry['risk'] is not None else None,
                scan_reference_stop=geometry['stop'], original_plan_changed=False,
                trade_approved=False, live_delivery_allowed=False)


def analyze_symbol(rows, market, code, name, benchmark, source_id):
    bars, dates = normalize(rows)
    metrics = indicators(bars, benchmark)
    structure = market_structure(bars, dates)
    patterns = pattern_events(bars, structure)
    plans = [_plan(e, bars, dates, structure['pivots'], source_id, code) for e in patterns['events']]
    # Pattern order is fixed before looking at stop distance; same pattern uses
    # its newest observed hypothesis, never the one with the smallest risk.
    fresh = [p for p in plans if p.get('trigger', -1) >= len(bars)-4]
    fresh.sort(key=lambda p: (PATTERN_ORDER[p['pattern']], -p['trigger'], p.get('plan_id', '')))
    latest_per_pattern = {}
    for p in fresh:
        latest_per_pattern.setdefault(p['pattern'], p)
    applicable = [p for p in latest_per_pattern.values() if p['valid']]
    representative = applicable[0] if applicable else fresh[0] if fresh else None
    latest = structure['latest']
    latest_up = latest['direction'] == 'UPTREND' and latest['protected_low_active']
    reasons = []
    if not latest_up:
        reasons.append('MAJOR_UP_STRUCTURE_NOT_CONFIRMED' if latest['direction'] != 'DOWN_CANDIDATE'
                       else 'MAJOR_UP_STRUCTURE_INVALIDATED')
    if not fresh:
        reasons.append('NO_FRESH_CONFIRMED_PATTERN')
    if representative:
        reasons += representative['reasons']
        if representative['state'] in ('BELOW_ENTRY_RECOVERY_PENDING', 'TOO_FAR_ABOVE', 'RECOVERY_PENDING'):
            reasons.append(representative['state'])
    if patterns['latest']['state'] in ('FIRST_PULLBACK', 'PULLBACK', 'SUPPORT_TEST') and not applicable:
        reasons.append('RECOVERY_PENDING')
    basic_scope = not any(term in name for term in EXCLUDED_TERMS) and metrics['value20'] >= 1e9
    ready = bool(latest_up and representative and representative['valid'] and
                 representative['state'] in ('ENTRY_READY', 'NEAR_ENTRY', 'WATCH'))
    bos = [e for e in structure['events'] if e['name'] == 'BOS_UP']
    anchor = next((e for e in bos if e['epoch'] == latest['epoch']), None)
    avwap = None
    if anchor and latest['origin_verified']:
        avwap = dict(anchor=dates[anchor['t']], anchor_rule='FIRST_CONFIRMED_UP_BOS_IN_OBSERVED_EPOCH',
                      hlc3_approximation=anchored_average(bars, anchor['t'], anchor['t'], len(bars)-1),
                      reported_turnover_ratio=anchored_average(bars, anchor['t'], anchor['t'], len(bars)-1,
                                                                method='REPORTED_TURNOVER'),
                      certified_regular_session_vwap=False, required=False)
    rvol_only = (metrics['failed_legacy_filters'] == ['RVOL_0_4_TO4'] and metrics['rvol'] < .4)
    latest_supports = support_zones(bars, structure['pivots'], structure['trace'], len(bars)-1)
    latest_resistances = resistance_zones(bars, structure['pivots'], len(bars)-1)
    return dict(code=code, name=name, market=market, asof=dates[-1], bars=rows, metrics=metrics,
                strength_vector={k: metrics[k] for k in ('rs', 'r20', 'ma5', 'ma20', 'ma60', 'value20')},
                structure=structure, pullback=patterns['latest'], pullback_trace=patterns['pullback_trace'],
                compression=patterns['compression'], avwap=avwap, plans=plans,
                avwap_unavailable_reason=None if avwap else 'OBSERVED_EPOCH_ANCHOR_NOT_VERIFIED_IN_60_SESSIONS',
                confirmed_support_candidates=latest_supports,
                confirmed_resistance_candidates=latest_resistances,
                representative_plan=representative, new_structure_candidate=ready,
                formal_scope_candidate=ready and metrics['legacy_candidate'] and basic_scope,
                research_observation_only=ready and not metrics['legacy_candidate'] and basic_scope,
                low_rvol_observation=rvol_only and latest_up,
                low_rvol_valid_pattern=rvol_only and ready,
                pattern_counts={p: sum(x['valid'] and x['pattern'] == p for x in fresh) for p in PATTERN_ORDER},
                reasons=list(dict.fromkeys(reasons)), pharmaceutical_biotech_excluded=not basic_scope
                and any(term in name for term in EXCLUDED_TERMS), trade_approved=False)


def analyze_market(series, source_id):
    """All valid source series enter structure analysis, not just old candidates."""
    medians = {}
    for market in ('KOSPI', 'KOSDAQ'):
        values = [s['bars'][-1]['close']/s['bars'][-21]['close']-1 for s in series if s['market'] == market]
        if len(values) < 100:
            raise ValueError('NG_MARKET_BENCHMARK_MISSING_'+market)
        medians[market] = median(values)
    return [analyze_symbol(s['bars'], s['market'], s['code'], s['name'], medians[s['market']], source_id)
            for s in sorted(series, key=lambda s: (s['market'], s['code']))]
