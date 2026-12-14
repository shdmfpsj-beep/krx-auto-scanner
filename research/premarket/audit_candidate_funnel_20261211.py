"""Read-only reconciliation of three pinned 2026-12-11 research archives."""
import collections
import hashlib
import json
import sys
import zipfile
from pathlib import Path

PINS = (
    ("fd4efab06b412088dc4010bc91674d2315cd48091104c121265e6fdb396b25be", "analysis/pool.json", "candidates"),
    ("ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee", "20261211/daily_decision.json", "candidate_disposition"),
    ("506c2f348ec4c723072c952b7a8e1a5a732189889a12e264f28fd5052eacd550", "WORK_20261211_results.json", "rows"),
)

def load(path, pin):
    sha, member, key = pin
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != sha:
        raise ValueError("ARCHIVE_DIGEST")
    with zipfile.ZipFile(path) as zip_file:
        doc = json.loads(zip_file.read(member))
    if doc.get("asof", doc.get("contract", {}).get("asof")) != "20261211":
        raise ValueError("SIGNAL_DATE")
    rows = {r["code"]: r for r in doc[key]}
    if len(rows) != len(doc[key]):
        raise ValueError("DUPLICATE")
    return rows

def audit(paths):
    native, plans, result = (load(p, pin) for p, pin in zip(paths, PINS, strict=True))
    if set(plans) != set(result) or not set(native) <= set(result):
        raise ValueError("COHORT")
    rows = []
    for code, r in result.items():
        p = plans[code]
        n = native.get(code)
        if p["name"] != r["name"] or (n and n["name"] != r["name"]):
            raise ValueError("ISSUER_NAME")
        risk = None
        if p["band"]:
            band = (n["entry_low"], n["entry_high"])
            if list(band) != p["band"] or p["stop"] != n["stop_ref"]:
                raise ValueError("PLAN_MISMATCH")
            risk = 100 * (band[1] - p["stop"]) / band[1]
            if not (0 < risk <= 5):
                raise ValueError("PLAN_RISK")
        rows.append(dict(code=code, name=r["name"], price=r["price_state"], disposition=r["after"],
                         original_diagnostics=n["diagnostic_reasons"] if n else None,
                         later_reasons=r["reasons"], weekly=p["entry_quality"]["trend_type"],
                         risk=risk, confirmed_risks=r["core"]["excluded"], unresolved=r["core"]["unresolved"]))
    return rows

if __name__ == "__main__":
    rows = audit(sys.argv[1:])
    missing = [r for r in rows if r["price"] == "NO_CONFIRMED_ENTRY_BAND"]
    print(json.dumps(dict(price_counts=collections.Counter(r["price"] for r in rows),
                          disposition=collections.Counter(r["disposition"] for r in rows),
                          original_missing_diagnostics=collections.Counter(
                              reason for r in missing for reason in (r["original_diagnostics"] or [])),
                          rows=rows), ensure_ascii=False, indent=2))
