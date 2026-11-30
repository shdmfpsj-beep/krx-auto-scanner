"""Structure-first executable geometry. No MA envelope or score can alter a stop."""
import math
from decimal import Decimal
from c3_nextgen_logic import round_tick, previous_tick


def entry_geometry(zlo, zhi, invalidation, ma20, atr, close, r1, buffer=.5):
    # ma20 is retained in the call signature for the audited v1 comparison.
    out = dict(valid=False, entry_low=None, entry_high=None, stop=None,
               risk=None, reasons=[], geometry_version='STRUCTURE_INTERSECTION_V2')
    if any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x)
           or x <= 0 for x in (zlo, zhi, invalidation, atr, close)):
        out['reasons'] = ['INVALID_INPUT']; return out
    if not zlo < zhi or invalidation > zhi:
        out['reasons'] = ['INVALID_SUPPORT_ZONE']; return out
    raw_stop=invalidation-buffer*atr
    if raw_stop <= 0:
        out['reasons'] = ['INVALID_STOP']; return out
    stop = round_tick(raw_stop, 'down')
    out.update(stop=stop, raw_stop=invalidation-buffer*atr, raw_low=zlo,
               structural_upper=zhi, risk_cap=stop/.95,
               structural_risk_before_cap=(zhi-stop)/zhi,
               entry_ceiling_lowered_for_risk=stop/.95 < zhi,
               lower_bound_basis='CONFIRMED_SUPPORT_ZONE_LOWER_EDGE',
               upper_bound_basis='SUPPORT_ZONE_AND_FIXED_STOP_RISK_CAP_AND_NEXT_RESISTANCE')
    low = round_tick(zlo, 'up')
    cap = float(Decimal(str(stop))/Decimal('.95'))
    high = round_tick(min(zhi, cap, previous_tick(r1) if r1 else zhi), 'down')
    out.update(attempted_low=low, attempted_high=high)
    if low >= high:
        out['reasons'] = ['EMPTY_EXECUTABLE_INTERSECTION']; return out
    risk = (high-stop)/high
    out['risk'] = risk
    if not stop < invalidation or not stop < low or not stop < close:
        out['reasons'].append('STOP_STRUCTURE_INVALID')
    # Exact money comparisons avoid a binary-float 5% boundary rejection.
    if 100*(Decimal(str(high))-Decimal(str(stop))) > 5*Decimal(str(high)):
        out['reasons'].append('RISK_ABOVE_5PCT')
    if risk < .015:
        out['reasons'].append('RISK_BELOW_EXISTING_1_5PCT')
    if r1 is None:
        out['reasons'].append('NO_CONFIRMED_R1')
    elif r1 <= max(close, high):
        out['reasons'].append('RESISTANCE_AT_OR_BELOW_ENTRY')
    out.update(valid=not out['reasons'], entry_low=low if not out['reasons'] else None,
               entry_high=high if not out['reasons'] else None,
               rr1=(r1-high)/(high-stop) if r1 and high > stop else None)
    return out
