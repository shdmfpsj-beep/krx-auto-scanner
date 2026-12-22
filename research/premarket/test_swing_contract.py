"""Regression tests for the existing sector contract and full eligible review."""
import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
def load_function(file, name, env):
    tree = ast.parse((ROOT / file).read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), file, "exec"), env)
    return env[name]

def require(ok):
    if not ok:
        raise ValueError("invalid scope")

class Contract(unittest.TestCase):
    def test_sector(self):
        calculate = load_function("v3_daily_join.py", "calculate", dict(require=require, margin=lambda r: None, eligible=lambda *a: None))
        row = dict(code="000001", name="test", bucket="WATCH")
        evidence = dict(code=row["code"], peer_coverage="VERIFIED_DATED_ROSTER", business_relationship_verified=True)
        s = dict(code=row["code"], official=True, basis="fixture", source_url="https://example.org", sector_evidence=True)
        for flag, verified, expected in [(True, True, 15), (False, False, 0), (True, False, None)]:
            with self.subTest(flag=flag, verified=verified):
                self.assertEqual(calculate(row, dict(evidence, sector_input=dict(s, sector_evidence=flag), business_relationship_verified=verified))["points"]["sector"], expected)
        self.assertIsNone(calculate(row, evidence)["points"]["sector"])
        with self.assertRaises(ValueError):
            calculate(row, dict(evidence, sector_input=dict(s, official=False)))

    def test_reviewed_inputs(self):
        validate = load_function("swing_roll.py", "reviewed_sector_inputs", dict(require=require))
        snapshot = dict(asof="20261221", source_sha256="a"*64)
        item = dict(code="000001", official=True, sector_evidence=True, source_url="https://example.org", basis="fixture", peer_coverage="VERIFIED_DATED_ROSTER", business_relationship_verified=True, multi_window_leading=True)
        doc = dict(snapshot, schema="DOTS_DAILY_OFFICIAL_SECTOR_V1", trade_approved=False, delivery_authorized=False, rows=[item])
        rows = {"000001": {}}
        self.assertEqual(validate(doc, snapshot, rows), {"000001":15})
        self.assertEqual(validate(dict(doc, rows=[dict(item, sector_evidence=False)]), snapshot, rows), {"000001":0})
        self.assertEqual(validate(None, snapshot, rows), {})
        for bad in [dict(doc, asof="20261218"), dict(doc, source_sha256="b"*64), dict(doc, rows=[item,item]), dict(doc, rows=[dict(item, business_relationship_verified=False)]), dict(doc, rows=[dict(item, multi_window_leading=False)])]:
            with self.assertRaises(ValueError):
                validate(bad, snapshot, rows)

    def test_krx_sector(self):
        tree = ast.parse((ROOT / "swing_pool.py").read_text(encoding="utf-8"))
        node = next(n for n in ast.walk(tree) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "sector_pts" for t in n.targets) and isinstance(n.value, ast.IfExp))
        for windows, expected in [({"A":[True,True,False]},15), ({"A":[True,False,True]},0), ({"A":[False,True,True]},0), ({},None)]:
            self.assertEqual(eval(compile(ast.Expression(node.value), "swing_pool.py", "eval"), {"c":"A","windows":windows}), expected)

    def test_all_eligible(self):
        review = load_function("swing_pool.py", "swing_review", dict(validate_window=lambda *a: None))
        rows = [dict(code=str(i), technical_rank=i if i<=5 else None, technical_blocks=[], excluded=False, evidence=dict(duplicate_clear=True), why=[], confirmed_entry=i>5, total=100-i) for i in range(1,10)]
        ctx = dict(verified=True, active=True, index={})
        self.assertEqual([r["code"] for r in review(rows, ctx, None)], ["6","7","8","9"])
        self.assertEqual(review(rows, dict(ctx, active=False), None), [])

if __name__ == "__main__":
    unittest.main()
