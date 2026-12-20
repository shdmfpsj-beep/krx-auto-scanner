"""Regression tests for the user-approved score only (no market collection)."""
import unittest
from copy import deepcopy
from ultimate_v3_confirmed_score import (
    WEIGHTS, score, with_finance, summarize, structure_points, technical_points, rank_comparable_slots
)


def row():
    return dict(band=[9900, 10000], stop=9600, r1=11000, close=10000,
                price_state="ENTRY_READY", reasons=[],
                growth=dict(sales_yoy_pct=20, op_yoy_pct=30,
                            operating_profit_krw=130, operating_profit_prior_krw=100,
                            margin_pct=15, margin_yoy_pp=4))


def metrics():
    return dict(value20=2_000_000_000, rvol=1.5, rs=.10)


class ScoreTest(unittest.TestCase):
    def test_weights(self):
        self.assertEqual(list(WEIGHTS.values()), [35, 25, 20, 15, 5])
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_full_score(self):
        x = score(row(), metrics(), True)
        self.assertEqual(x["components"],
                         dict(structure=31, growth=25, profitability=20, sector=15,
                              turnover_relative_strength=5))
        self.assertEqual(x["full_score"], 96)
        self.assertEqual(x["observed_weight"], 100)
        self.assertEqual(technical_points(x), 36)

    def test_half_and_cap(self):
        r = row()
        r["growth"].update(sales_yoy_pct=10, op_yoy_pct=15, margin_pct=7.5, margin_yoy_pp=2)
        x = score(r, dict(value20=1_000_000_000, rvol=1.25, rs=.05), False)
        self.assertEqual(x["components"]["growth"], 12.5)
        self.assertEqual(x["components"]["profitability"], 10)
        self.assertEqual(x["components"]["turnover_relative_strength"], 2.5)
        self.assertEqual(x["components"]["sector"], 0)
        r["growth"].update(sales_yoy_pct=200, op_yoy_pct=300, margin_pct=150, margin_yoy_pp=40)
        x = score(r, dict(value20=20_000_000_000, rvol=15, rs=1), True)
        self.assertEqual(x["components"]["growth"], 25)
        self.assertEqual(x["components"]["profitability"], 20)
        self.assertEqual(x["components"]["turnover_relative_strength"], 5)

    def test_missing_sector(self):
        x = score(row(), metrics(), None)
        self.assertIsNone(x["components"]["sector"])
        self.assertEqual(x["observed_weight"], 85)
        self.assertIsNone(x["full_score"])
        with self.assertRaises(ValueError):
            score(row(), metrics(), 1)

    def test_missing_finance_distinct_axes(self):
        r = row()
        r["growth"].pop("margin_pct")
        x = score(r, metrics(), True)
        self.assertEqual(x["components"]["growth"], 25)
        self.assertIsNone(x["components"]["profitability"])
        self.assertIsNone(x["full_score"])
        r = row()
        r["growth"].pop("sales_yoy_pct")
        x = score(r, metrics(), True)
        self.assertIsNone(x["components"]["growth"])
        self.assertEqual(x["components"]["profitability"], 20)

    def test_missing_activity(self):
        m = metrics()
        m.pop("rs")
        self.assertIsNone(score(row(), m, True)["components"]["turnover_relative_strength"])
        m = metrics()
        m["rvol"] = float("nan")
        self.assertIsNone(score(row(), m, True)["components"]["turnover_relative_strength"])

    def test_decline_and_loss(self):
        r = row()
        r["growth"].update(sales_yoy_pct=-10, op_yoy_pct=-110,
                           operating_profit_krw=-10, margin_pct=-2, margin_yoy_pp=-4)
        x = score(r, dict(value20=0, rvol=.5, rs=-.1), False)
        self.assertEqual(x["components"]["growth"], 0)
        self.assertEqual(x["components"]["profitability"], 0)
        self.assertEqual(x["components"]["turnover_relative_strength"], 0)

    def test_turnaround_and_unconfirmed(self):
        r = row()
        r["growth"].update(operating_profit_prior_krw=-50, op_yoy_pct=None)
        self.assertEqual(score(r, metrics(), True)["components"]["growth"], 25)
        r["growth"].pop("operating_profit_prior_krw")
        self.assertIsNone(score(r, metrics(), True)["components"]["growth"])
        r["growth"]["state"] = "TURNAROUND_REPORTED"
        self.assertEqual(score(r, metrics(), True)["components"]["growth"], 25)

    def test_structure_preserved(self):
        r = row()
        self.assertEqual(structure_points(r), 31)
        r["price_state"] = "NEAR_ENTRY"
        self.assertEqual(structure_points(r), 27)
        r["stop"] = 9499
        self.assertIsNone(structure_points(r))
        r = row()
        r["reasons"] = ["UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE"]
        self.assertIsNone(structure_points(r))

    def test_finance_gate_and_legacy_score_ignored(self):
        x = score(row(), metrics(), True)
        y = with_finance(x, dict(weight=25, points=0, evidence=()))
        self.assertEqual(y["finance"]["weight"], 45)
        self.assertEqual(y["finance"]["points"], 45)
        self.assertEqual(y["full_score"], 96)
        z = with_finance(x, dict(weight=0, points=None, evidence=()))
        self.assertIsNone(z["components"]["growth"])
        self.assertIsNone(z["components"]["profitability"])
        self.assertIsNone(z["full_score"])
        self.assertEqual(z["observed_weight"], 55)
        self.assertEqual(x["components"]["growth"], 25)
        with self.assertRaises(ValueError):
            with_finance(x, dict(weight=3, points=2))

    def test_margin_period_and_missing_prior(self):
        r = row()
        r["growth"].update(operating_profit_krw=-1, op_yoy_pct=None)
        r["growth"].pop("operating_profit_prior_krw")
        self.assertIsNone(score(r, metrics(), None)["components"]["growth"])
        r["growth"]["operating_profit_prior_krw"] = -5
        self.assertEqual(score(r, metrics(), None)["components"]["growth"], 12.5)

    def test_comparable_rank_slots(self):
        def candidate(code, bucket, r, sector):
            return dict(code=code, bucket=bucket,
                        ranking_score=with_finance(score(r, metrics(), sector), dict(weight=25)))
        low = row()
        low["growth"]["sales_yoy_pct"] = 0
        a = candidate("a", "TOP A", low, True)
        b = candidate("b", "TOP A", row(), None)
        c = candidate("c", "TOP A", row(), True)
        d = candidate("d", "TOP B", row(), True)
        self.assertEqual([x["code"] for x in rank_comparable_slots([d, a, b, c])],
                         ["c", "b", "a", "d"])
        with self.assertRaises(ValueError):
            rank_comparable_slots([dict(bucket="WATCH")])

    def test_exact_maximum_and_legacy_axes(self):
        self.assertEqual(summarize(WEIGHTS)["full_score"], 100)
        with self.assertRaises(ValueError):
            summarize(dict(structure=35, growth=25, sector=20, turnover=15, relative_strength=5))


if __name__ == "__main__":
    unittest.main()
