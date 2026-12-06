"""Research-only scenario math, not a trade signal, fill, or recommendation."""
from dataclasses import dataclass
from decimal import Decimal, localcontext


@dataclass(frozen=True)
class ScenarioCosts:
    """All-in effective proportional rates, as fractions (not percentages)."""
    buy_fee: Decimal
    sell_fee: Decimal
    sell_tax: Decimal

    def __post_init__(self):
        for rate in (self.buy_fee, self.sell_fee, self.sell_tax):
            if not isinstance(rate, Decimal) or not rate.is_finite() or not 0 <= rate < 1:
                raise ValueError("INVALID_RATE")
        if self.sell_fee + self.sell_tax >= 1:
            raise ValueError("INVALID_SELL_COST")


def net_entry_scenario(low, high, stop, resistance, costs=None):
    """Use the highest permitted entry and explicitly assumed exit prices.

    Price inputs are KRW quotes, not observed fills. Structural risk uses
    integer arithmetic and never changes according to fees or resistance.
    No slippage is separately deducted: pass a scenario with adverse execution
    to a separate analysis. A close-based stop is not a floor on realized loss.
    """
    if any(type(v) is not int for v in (low, high, stop)) or not 0 < stop < low <= high:
        raise ValueError("INVALID_BAND")
    if 20 * (high - stop) > high:
        return {"status": "BAND_EXCEEDS_STRUCTURAL_LIMIT"}
    if resistance is not None and (type(resistance) is not int or resistance <= high):
        raise ValueError("INVALID_RESISTANCE")
    if costs is None:
        return {"status": "COSTS_UNVERIFIED"}
    if not isinstance(costs, ScenarioCosts):
        raise ValueError("INVALID_COST_MODEL")
    if resistance is None:
        return {"status": "RESISTANCE_UNVERIFIED"}
    with localcontext() as ctx:
        ctx.prec = 32
        one = Decimal(1)
        debit = Decimal(high) * (one + costs.buy_fee)
        keep = one - costs.sell_fee - costs.sell_tax
        return {"status": "QUOTE_SCENARIO_ONLY",
                "planned_structural_risk": Decimal(high - stop) / high,
                "net_return_if_exit_at_resistance_quote": Decimal(resistance) * keep / debit - one,
                "net_return_if_exit_at_stop_quote": Decimal(stop) * keep / debit - one}
