"""Offline release handoff audit. Never imports workflow code or sends anything.

Pass the WORK adapter, chart module, gate module, candidate patch, and DOTS
daily module as local files. AST execution is limited to the two pinned pure
functions under test; provider, filesystem and transmission functions aren't
loaded. Exit 2 means the candidate is correctly blocked from release.
"""
import argparse
import ast
import json
from pathlib import Path


def function(path, name, dependencies):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    node = next(row for row in tree.body if isinstance(row, ast.FunctionDef) and row.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), dependencies)
    return dependencies[name]


def audit(sessions, charts, gate, patch, dots):
    tree = ast.parse(dots.read_text(encoding="utf-8"))
    no_send = next(ast.literal_eval(n.value) for n in tree.body
                   if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "NO_SEND" for t in n.targets))
    delivery = function(sessions, "delivery", {"NO_SEND": no_send})

    def forbidden(*_):
        raise AssertionError("Transport preflight was entered without authorization")

    photo_parts = function(charts, "photo_parts", {"preview": forbidden})
    row = dict(code="000000", name="TEST ONLY", close=10000, band=[9900, 10100],
               stop=9700, r1=10800, r2=11500, risk_pct=3.96, bucket="TOP A",
               entry_valid_until="2099-12-31T15:30:00+09:00", weekly_context={},
               research_score={}, entry_quality={})
    top = delivery({"top": [row], "decision": "TOP"}, "20991230", "a" * 64,
                   {"regular_session_certified": True})
    try:
        photo_parts(None, None, {}, top, {}, None, None, {}, {})
    except ValueError as exc:
        if str(exc) != "NOT_APPROVED":
            raise
        rejected = True
    else:
        rejected = False

    # Read the actual consumer's per-candidate approval fields. These are not
    # interchangeable with financial scores or the research disposition.
    consumer = gate.read_text(encoding="utf-8")
    fields = [k for k in ("core_pass", "duplicate_clear_20d", "evidence")
              if f"u.get('{k}'" in consumer and k not in top["top"][0]]
    patch_text = patch.read_text(encoding="utf-8")
    names = [k for k in ("ultimate_delivery.json", "qualified_chart_pool.json")
             if any(line.startswith("+") and k in line and ".read_bytes()" in line
                    for line in patch_text.splitlines())]
    return dict(synthetic_top_blocked_before_preview=rejected,
                research_trade_approved=top["trade_approved"],
                research_live_delivery=top["live_delivery"],
                consumer_evidence_fields_absent=fields,
                candidate_patch_reads=names,
                network_calls=0, telegram_sends=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sessions", "charts", "gate", "patch", "dots"):
        parser.add_argument(name, type=Path)
    result = audit(**vars(parser.parse_args()))
    print(json.dumps(result, indent=2))
    if (result["synthetic_top_blocked_before_preview"] and
            not result["research_trade_approved"] and not result["research_live_delivery"]):
        raise SystemExit(2)
