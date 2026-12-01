"""Offline statement regression; no live API, orders, or delivery."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from c3_balanced_financials import statement_metrics, digest, collect_balanced, SnapshotCache
from datetime import date
from tempfile import TemporaryDirectory

def approval_replay(z, items):
    observations = {}
    missing = []
    prefix = "financial_cache/observations/46532888376/"
    for name in z.namelist():
        if not name.startswith(prefix) or not name.endswith(".json"):
            continue
        record = json.loads(z.read(name))
        assert str(record["run_id"]) == "46532888376"
        assert digest(record["payload"]) == record["sha256"]
        identity = record["identity"]
        k = (identity["endpoint"], digest(identity["params"]))
        if k in observations:
            assert digest(observations[k]) == record["sha256"], "Conflicting archived responses"
        observations[k] = record["payload"]
    mapping = json.loads(z.read("financial_cache/listed_corp_codes.json"))
    assert digest(mapping["mapping"]) == mapping["sha256"]
    def request(endpoint, params, key):
        k = (endpoint, digest(params))
        if k not in observations:
            missing.append(dict(endpoint=endpoint, params=params))
            raise ValueError("ARCHIVED_RESPONSE_MISSING")
        return observations[k]
    def document(endpoint, receipt, report, key):
        missing.append(dict(endpoint=endpoint, receipt=receipt, report=report))
        raise ValueError("ARCHIVED_DOCUMENT_MISSING")
    with TemporaryDirectory() as tmp:
        cache = SnapshotCache(Path(tmp))
        for name in z.namelist():
            if not name.startswith("financial_cache/documents/") or not name.endswith(".json"):
                continue
            record = json.loads(z.read(name))
            binary = z.read(name[:-5]+".zip")
            assert hashlib.sha256(binary).hexdigest() == record["sha256"]
            folder = Path(tmp)/"documents"
            folder.mkdir(exist_ok=True)
            stem = digest(record["identity"])
            (folder/(stem+".json")).write_text(json.dumps(record))
            (folder/(stem+".zip")).write_bytes(binary)
        result = collect_balanced(date(2026,11,30), [dict(ticker=x["ticker"],name=x["name"]) for x in items],
            "0"*40, date(2026,12,1), cache, request=request, get_corps=lambda key:mapping["mapping"], document_fetch=document)
    old = {x["ticker"]:x for x in items}
    comparison = []
    for x in result["researched"]+result["excluded"]:
        prior = old[x["ticker"]]
        comparison.append(dict(ticker=x["ticker"], before=prior["financial_verdict"], after=x["financial_verdict"],
            before_missing=prior.get("risk_assessment",{}).get("mandatory_missing"),
            after_missing=x.get("risk_assessment",{}).get("mandatory_missing"), error=x.get("error")))
    return dict(comparison=comparison, missing=missing, counts=result.get("decision_counts"))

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
    with zipfile.ZipFile(sys.argv[1]) as z:
        approval = approval_replay(z, items)
    Path("ng-financial-replay.json").write_text(json.dumps({"scope":"FULL_FINANCIAL_APPROVAL_REPLAY","rows":report,"approval":approval},ensure_ascii=False,indent=2))
    assert not approval["missing"], approval["missing"]
    assert len(approval["comparison"]) == 11
    assert all(x["after"] != "ERROR" for x in approval["comparison"])
    assert all(x["before"] == x["after"] for x in approval["comparison"] if x["ticker"] != "280360")
    print("Full financial approval replay passed", approval["counts"])

if __name__ == "__main__":
    main()
