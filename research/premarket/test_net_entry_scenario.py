from decimal import Decimal
from unittest import TestCase

from net_entry_scenario import ScenarioCosts, net_entry_scenario

D = Decimal


class NetEntryScenarios(TestCase):
    def test_boundary_checks_upper_price_not_lower(self):
        self.assertEqual(net_entry_scenario(9800, 10001, 9500, 11000),
                         {"status": "BAND_EXCEEDS_STRUCTURAL_LIMIT"})
        self.assertEqual(net_entry_scenario(9800, 10000, 9500, 11000),
                         {"status": "COSTS_UNVERIFIED"})

    def test_costs_reduce_upside_and_increase_stop_quote_loss_without_changing_cap(self):
        no_cost = ScenarioCosts(D("0"), D("0"), D("0"))
        assumed = ScenarioCosts(D("0.001"), D("0.001"), D("0.002"))
        basic = net_entry_scenario(9800, 10000, 9500, 11000, no_cost)
        after = net_entry_scenario(9800, 10000, 9500, 11000, assumed)
        self.assertEqual(after["status"], "QUOTE_SCENARIO_ONLY")
        self.assertEqual(after["planned_structural_risk"], D("0.05"))
        self.assertEqual(basic["net_return_if_exit_at_resistance_quote"], D("0.1"))
        self.assertLess(after["net_return_if_exit_at_resistance_quote"], D("0.1"))
        self.assertLess(after["net_return_if_exit_at_stop_quote"], D("-0.05"))

    def test_unknown_resistance_and_invalid_rate(self):
        costs = ScenarioCosts(D("0"), D("0"), D("0"))
        self.assertEqual(net_entry_scenario(9800, 10000, 9500, None, costs),
                         {"status": "RESISTANCE_UNVERIFIED"})
        with self.assertRaises(ValueError):
            ScenarioCosts(D("NaN"), D("0"), D("0"))
