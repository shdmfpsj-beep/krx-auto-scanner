"""Read-only contract check across pinned WORK and production helper sources.

Usage: python audit_work_chart_preflight.py WORK_RESEARCH_DIRECTORY MAIN_SCRIPTS_DIRECTORY
Both directories must contain local source files from the desired pinned commits.
Only selected functions/constants are executed. The session clock is fixed and
all candidate, evidence, approval, and chart data are synthetic and in memory.
This must not be used to prepare an actual transmission.
"""
import argparse
import ast
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import re
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin


def load(path, ns, *, functions=(), assignments=()):
    source = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    selected = []
    found = set()
    for node in source.body:
        if isinstance(node, ast.FunctionDef) and node.name in functions:
            selected.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign):
            names = set()
            for target in node.targets:
                for item in ast.walk(target):
                    if isinstance(item, ast.Name):
                        names.add(item.id)
            if names & set(assignments):
                if not names <= set(assignments):
                    raise ValueError(f"Unexpected assigned names: {names}")
                ast.literal_eval(node.value)
                selected.append(node)
                found |= names
    if found != set(functions) | set(assignments):
        raise ValueError(f"Function or constant not found in {path.name}")
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), "exec"), ns)
    return ns


class MemoryPath:
    """Read-only view of synthetic PNG buffers."""
    def __init__(self, tree, name):
        self.tree, self.name = tree, name

    def __truediv__(self, name):
        return self.tree[self.name + "/" + name]

    def read_bytes(self):
        return self.blob

    def is_file(self):
        return hasattr(self, "blob")

    def is_symlink(self):
        return False

    def stat(self):
        return SimpleNamespace(st_size=len(self.blob))

    def iterdir(self):
        return [SimpleNamespace(name=k.rsplit("/", 1)[1]) for k in self.tree
                if k.startswith(self.name + "/")]


def pinned_api(work, main, day):
    scan = load(main / "c3_top5_financial_selection.py", {"math": math},
                functions=("finite", "entry_state", "valid_entry"))
    auth = load(main / "c3_delivery_authorization.py",
                dict(datetime=datetime, timezone=timezone, KST=ZoneInfo("Asia/Seoul"),
                     re=re, session_plan=lambda now: {"asof": day}),
                functions=("approved_manual_delivery", "validate_current_signal"),
                assignments=("REPOSITORY", "RECOVERY_ASOF", "REQUEST_PREFIX",
                             "INDEPENDENT_REQUEST_PREFIX"))
    identity = load(main / "c3_all_candidate_report.py", {}, functions=("image_identity",))
    mem = {}
    image_api = SimpleNamespace(open=lambda obj: Image.open(io.BytesIO(obj.read_bytes())))
    gate = load(work / "work_krx_preview_gate.py",
                dict(Path=mem.__getitem__, json=json, re=re, sha256=sha256, Image=image_api,
                     image_identity=identity["image_identity"], valid_entry=scan["valid_entry"],
                     approved_manual_delivery=auth["approved_manual_delivery"]),
                assignments=("FIELDS",), functions=("market_state", "verify_png", "preview"))
    chart = load(work / "work_krx_mobile_png.py",
                 dict(Path=Path, ImageFont=ImageFont, number=scan["finite"]),
                 assignments=("BG", "INK", "MUTED", "BUY", "STOP", "R1", "R2", "UP", "DOWN"),
                 functions=("font", "kr", "validate_bars"))
    chart = dict(chart)
    chart.update(dict(Path=mem.__getitem__, sha256=sha256, io=io, math=math, re=re, json=json,
                      datetime=datetime, ZoneInfo=ZoneInfo, Image=Image, ImageDraw=ImageDraw,
                      PngImagePlugin=PngImagePlugin, preview=gate["preview"]))
    chart = load(work / "work_krx_chart_only.py", chart, assignments=("W", "H"),
                 functions=("render", "encode", "checked_bytes", "photo_parts"))
    return mem, gate, chart, identity["image_identity"]


def audit(work, main):
    day, code, name = "20261210", "000000", "SYNTHETIC ONLY"
    clock = datetime.fromisoformat("2026-12-11T08:05:00+09:00")
    expiry = "2026-12-11T15:30:00+09:00"
    mem, gate, chart, image_identity = pinned_api(work, main, day)
    bars = [dict(date=(datetime(2026, 12, 10) - timedelta(days=i)).strftime("%Y%m%d"),
                 code=code, name=name, open=9900, high=10100, low=9800, close=10000,
                 volume=10) for i in reversed(range(60))]
    evidence = {k: dict(asof=day, code=code, field=k, state="CLEAR",
                        url="https://kind.krx.co.kr/SYNTHETIC_TEST_ONLY",
                        document_sha256=sha256(("synthetic:" + k).encode()).hexdigest())
                for k in gate["FIELDS"]}
    pins = {(day, code, k): sha256(json.dumps(v, sort_keys=True, ensure_ascii=False)
                                  .encode()).hexdigest() for k, v in evidence.items()}
    env = dict(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF_NAME="main",
               GITHUB_REPOSITORY="shdmfpsj-beep/krx-auto-scanner",
               GITHUB_ACTOR="shdmfpsj-beep", GITHUB_TRIGGERING_ACTOR="shdmfpsj-beep",
               GITHUB_RUN_ATTEMPT="1", C3_FINANCIAL_MODEL="balanced",
               C3_MANUAL_LIVE_DELIVERY="true",
               C3_APPROVAL_POLICY="INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2")
    fields = dict(code=code, name=name, asof_close=10000, entry_low=9800,
                  entry_high=10000, stop_ref=9600, risk_pct=4, r1_ref=10500,
                  r2_ref=None, entry_valid_until=expiry)
    native = dict(fields, rank=1, top5=True, financial_eligibility="PASS",
                  composite_score=77, status="ENTRY_READY", geometry_validated=True,
                  image=f"1_{code}_all_candidate.png")
    synthetic = dict(fields, core_pass=True, duplicate_clear_20d=True,
                     evidence=evidence, **{"class": "TOP_A"})
    research_shell = dict(asof=day, top=[synthetic], decision="TOP", verified_panel=True,
                          regular_session_certified=True, delivery_authorized=False)
    report = dict(asof=day, candidates=[native], selected_codes=[code], entry_valid_until=expiry)
    for base in ("charts", "native"):
        mem[base] = MemoryPath(mem, base)
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text("c3_candidate", json.dumps(image_identity(native, day)))
    buf = io.BytesIO()
    Image.new("RGB", (1400, 1710), "white").save(buf, format="PNG", pnginfo=png_info,
                                                 compress_level=0)
    npath = f"native/{native['image']}"
    mem[npath] = MemoryPath(mem, npath)
    mem[npath].blob = buf.getvalue()
    native["image_sha256"] = sha256(mem[npath].blob).hexdigest()
    name = f"{code}_ULTIMATE_TOP_A.png"
    upath = f"charts/{name}"
    mem[upath] = MemoryPath(mem, upath)
    mem[upath].blob = chart["encode"](day, "TOP_A", dict(fields, close=10000, bars=bars), clock)

    def call(result, env_override=env, clock_override=clock, ledger=(), overrides=pins):
        return chart["photo_parts"]("charts", "native", report, result, env_override,
                                   clock_override, ledger, overrides, {code: bars})

    outcomes = {}
    def reject(key, expected, result, **kwargs):
        try:
            call(result, **kwargs)
        except ValueError as exc:
            if str(exc) != expected:
                raise AssertionError(f"{key}: expected {expected}, got {exc}") from exc
            outcomes[key] = expected
        else:
            raise AssertionError(f"{key} unexpectedly passed")

    reject("unapproved_research", "NOT_APPROVED", dict(research_shell, trade_approved=False))
    approved_fixture = dict(research_shell, trade_approved=True)
    reject("owner_approval_missing", "UNAPPROVED", approved_fixture,
           env_override=dict(env, C3_MANUAL_LIVE_DELIVERY="false"))
    reject("regular_session_uncertified", "SESSION",
           dict(approved_fixture, regular_session_certified=False))
    reject("already_in_delivery_history", "DUPLICATE_OR_BAD_DATA", approved_fixture, ledger=[day])
    reject("expired", "MANUAL_RECOVERY_DATE_OR_VALIDITY_MISMATCH", approved_fixture,
           clock_override=datetime.fromisoformat(expiry))
    for key in ("core_pass", "duplicate_clear_20d", "evidence"):
        incomplete = deepcopy(approved_fixture)
        del incomplete["top"][0][key]
        reject(f"missing_{key}", "RISK", incomplete)
    for missing in evidence:
        reject(f"missing_{missing}_pin", "RISK", approved_fixture,
               overrides={k: v for k, v in pins.items() if k[2] != missing})
    tampered = deepcopy(approved_fixture)
    tampered["top"][0]["evidence"]["halt"]["url"] += "-modified"
    reject("changed_evidence", "RISK", tampered)
    parts = call(approved_fixture)
    if parts != (("photo", name, mem[upath].blob, "image/png"),):
        raise AssertionError("unexpected photo preflight result")
    approval = gate["preview"]("native", report, approved_fixture, env, clock, (), pins)
    if approval["delivery_authorized"] is not False or approval["telegram_sends"] != 0:
        raise AssertionError("preflight must never authorize a delivery")
    outcomes["appropriately_evidenced_synthetic_top"] = "PHOTO_PART_ONLY"
    return dict(synthetic_only=True, cases=outcomes, output_png_sha256=sha256(parts[0][2]).hexdigest(),
                telegram_sends=0, operation_ledger_writes=0, live_bridge_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("main", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.work, args.main), indent=2))
