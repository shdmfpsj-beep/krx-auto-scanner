"""Offline statement regression; no live API, orders, or delivery."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from c3_balanced_financials import statement_metrics, digest

def main():
    report = []
    with zipfile.ZipFile(sys.argv[1]) as z:
        gate = json.loads(z.read("financial_pool_gate.json"))
        items = gate["researched"] + gate["excluded"]
        assert len(items) == 11
        for name in z.namelist():
            if not name.startswith("financial_cache/") or name.count("/") != 1 or not name.endswith(".json"):
                continue
            record = json.loads(z.read(name))
            identity = record.get("identity", {})
            if identity.get("endpoint") != "fnlttSinglAcntAll.json":
                continue
            payload = record["payload"]
            assert digest(payload) == record["sha256"], name
            params = identity["params"]
            item = next((x for x in items if x.get("corp_code") == params.get("corp_code")), None)
            if item is None:
                continue
            rows = payload.get("list", [])
            if not rows or any(x.get("rcept_no") != identity.get("receipt") for x in rows):
                continue
            interim = str(params.get("reprt_code")) != "11011"
            metrics = statement_metrics(payload, interim=interim, ticker=item["ticker"], division=params.get("fs_div"))
            report.append(dict(ticker=item["ticker"], receipt=identity["receipt"], interim=interim,
                division=params.get("fs_div"), original_verdict=item.get("financial_verdict"),
                debt=metrics.get("interest_bearing_debt_excluding_leases"),
                scope=metrics.get("debt_scope_state"), errors=metrics.get("account_validation_errors"),
                evidence=metrics.get("combined_current_loan_evidence")))
    Path("ng-financial-replay.json").write_text(json.dumps({"scope":"STATEMENT_NORMALIZATION_ONLY_NOT_FULL_APPROVAL","rows":report},ensure_ascii=False,indent=2))
    assert len({r["ticker"] for r in report}) == 11, "Incomplete issuer coverage"
    recovered = [r for r in report if r["scope"] == "DISJOINT_COMBINED_CURRENT_LOANS_AND_BONDS"]
    assert {r["ticker"] for r in recovered} == {"280360"}, recovered
    assert {r["interim"] for r in recovered} == {True, False}, recovered
    assert all(not r["errors"] for r in recovered), recovered
    print("Offline statement replay passed:",len(report),"statements")

if __name__ == "__main__":
    main()
