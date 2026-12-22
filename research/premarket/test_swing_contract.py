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

    def test_all_eligible(self):
        review = load_function("swing_pool.py", "swing_review", dict(validate_window=lambda *a: None))
        rows = [dict(code=str(i), technical_rank=i if i<=5 else None, technical_blocks=[], excluded=False, evidence=dict(duplicate_clear=True), why=[], confirmed_entry=i>5, total=100-i) for i in range(1,10)]
        ctx = dict(verified=True, active=True, index={})
        self.assertEqual([r["code"] for r in review(rows, ctx, None)], ["6","7","8","9"])
        self.assertEqual(review(rows, dict(ctx, active=False), None), [])

if __name__ == "__main__":
    unittest.main()
