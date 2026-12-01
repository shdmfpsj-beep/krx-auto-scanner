"""Observation only: reuse existing structural geometry, never approve a trade."""
import math
from c3_nextgen_price import entry_geometry

def conditional_watch_plan(analysis, expiry):
    result = dict(schema='NG_WATCH_OBSERVATION_V1', trade_approved=False,
                  asof=analysis['asof'], valid_until=expiry,
                  status='OBSERVATION_ONLY', entry_low=None, entry_high=None,
                  stop_ref=None, risk_pct=None, r1_ref=None, r2_ref=None,
                  transition='RECHECK_STRUCTURE_RECOVERY_AND_FINANCIAL_APPROVAL')
    p = analysis.get('representative_plan') or {}
    z = p.get('support') or {}
    m = analysis['metrics']
    if not analysis.get('structure_watch_candidate') or analysis.get('overheated'):
        return dict(result, reason='WATCH_STRUCTURE_NOT_VERIFIED')
    if not z or z.get('active') is False or any(x in p.get('reasons', []) for x in (
        'PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER',
        'SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER',
        'SUPPORT_EVIDENCE_OUTSIDE_CONFIRMED_WINDOW',
        'P5_INITIAL_PHASE_ENDED_AFTER_OBSERVED_PULLBACK')):
        return dict(result, reason='NO_CURRENT_CONFIRMED_SUPPORT')
    original = p.get('original_plan') or {}
    targets = p.get('targets') or {}
    result.update(support_low=z.get('low'), support_high=z.get('high'),
                  structural_invalidation=original.get('initial_invalidation'),
                  r1_ref=targets.get('r1'), r2_ref=targets.get('r2'))
    g = entry_geometry(z.get('low'), z.get('high'),
                       original.get('initial_invalidation'), m['ma20'],
                       m['atr14'], m['close'], targets.get('r1'))
    if not g['valid']:
        return dict(result, reason='GEOMETRY_NOT_CONFIRMED', geometry_reasons=g['reasons'])
    if g['entry_high'] > m['close'] or (m['close']-g['entry_high'])/m['close'] > .05:
        return dict(result, reason='WAIT_FOR_PRICE_AND_RECOVERY')
    risk = g['risk']*100
    if not math.isfinite(risk) or not 0 < risk <= 5:
        return dict(result, reason='RISK_LIMIT')
    return dict(result, status='CONDITIONAL_INTEREST', reason='RECHECK_REQUIRED',
                entry_low=g['entry_low'], entry_high=g['entry_high'],
                stop_ref=g['stop'], risk_pct=risk)
