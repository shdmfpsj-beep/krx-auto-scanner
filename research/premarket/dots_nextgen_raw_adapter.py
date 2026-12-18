"""Replay a pinned Chat incremental KRX ZIP with unchanged NEXTGEN, offline.

Run with Python 3.11+ and PYTHONPATH pointing to the scripts directory at
NEXTGEN commit d61f0912dba95361e2ab8a04149a0114b6c8c1d9.
Never extracts files from the ZIP, makes requests, or calls delivery.
"""
import argparse
from collections import Counter
from datetime import date, datetime, time, timedelta
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

MARKETS = {"KOSPI": "stk_bydd_trd", "KOSDAQ": "ksq_bydd_trd"}
FLAGS = ("delivery_authorized", "regular_session_certified",
         "corporate_actions_certified", "trade_approved")
SAFE = dict.fromkeys(FLAGS, False)

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def session(d):
    return isinstance(d, str) and len(d) == 8 and d.isascii() and d.isdigit() and date.fromisoformat(d)

def load(path, digest, asof):
    require(session(asof), "ASOF_FORMAT")
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == digest, "ZIP_SHA256")
        f.seek(0)
        with ZipFile(f) as z:
            names = z.namelist()
            require(len(names) == len(set(names)), "DUPLICATE_ZIP_MEMBER")
            read = lambda n: json.loads(z.read(n))
            rec = read("receipt.json")
            manifest = read("krx_source_manifest.json")
            require(rec.get("schema") == "C3_WORK_KRX_CHECKPOINT_V1" and
                    manifest.get("schema") == "C3_RESEARCH_RESUMED_RAW_SOURCE_V1" and
                    rec.get("asof") == manifest.get("asof") == asof and rec.get("status") == "COMPLETE",
                    "SOURCE_SCHEMA_DATE_OR_STATUS")
            require(all(rec.get(k) is False for k in FLAGS) and manifest.get("delivery_authorized") is False,
                    "SOURCE_RESEARCH_ONLY")
            verify = manifest["verification"]
            require(verify.get("valid") is True and verify.get("regular_session_price_certified") is False and
                    verify.get("corporate_actions_certified") is False, "SOURCE_VERIFICATION_SCOPE")
            days = manifest["session_dates"]
            require(len(days) == 60 and all(session(d) for d in days) and sorted(set(days)) == days and
                    days[-1] == asof and days[0] == verify.get("first_session") and
                    days[-1] == verify.get("last_session") and verify.get("session_count") == 60,
                    "SESSION_GRID")
            coverage = verify["coverage"]
            require([r["date"] for r in coverage] == days, "COVERAGE_GRID")
            ep_members = {f"krx_live_attempt/{ep}_{d}{ext}.json" for ep in MARKETS.values()
                          for d in days for ext in ("", ".meta")}
            require({n for n in names if n.startswith("krx_live_attempt/") and n.endswith(".json")}
                    == ep_members, "RAW_MEMBER_SET")
            payloads, end_counts = {}, {}
            for day, cov in zip(days, coverage):
                seen = set()
                for market, ep in MARKETS.items():
                    key = f"{ep}_{day}"
                    n = "krx_live_attempt/" + key
                    raw, meta = z.read(n + ".json"), read(n + ".meta.json")
                    require(sha(raw) == meta.get("sha256"), "RAW_SHA256")
                    require(meta.get("asof") == day and meta.get("endpoint") == ep and
                            meta.get("file") == key + ".json" and meta.get("http_status") == 200,
                            "RAW_META_SCOPE")
                    rows = json.loads(raw)["OutBlock_1"]
                    require(len(rows) > 0 and len(rows) == meta.get("rows") == cov[market]["rows"], "RAW_COUNT")
                    for row in rows:
                        code = row["ISU_CD"]
                        require(row["BAS_DD"] == day and row["MKT_NM"] == market, "RAW_ROW_SCOPE")
                        require(len(code) == 6 and code.isascii() and code.isalnum() and code not in seen,
                                "RAW_CODE_DUPLICATE_OR_INVALID")
                        seen.add(code)
                    payloads[day, ep] = rows
                    if day == asof:
                        end_counts[market] = len(rows)
    return days, payloads, end_counts, str(rec["run_id"])

def geometry(row):
    keys = ("code", "name", "market", "close", "entry_status", "entry_low", "entry_high",
            "stop_ref", "r1_ref", "r2_ref", "risk_pct", "entry_valid_until")
    return {k: row.get(k) for k in keys}

def run(a):
    days, payloads, market_rows, run_id = load(a.archive, a.sha256, a.asof)
    until = datetime.fromisoformat(a.reference_until)
    require(until.utcoffset() == timedelta(hours=9) and until.time() == time(15, 30) and
            until.date() > session(a.asof), "REFERENCE_EXPIRY")
    growth = None
    if a.growth_overlay:
        growth = json.loads(a.growth_overlay.read_text())
        require(growth.get("asof") == a.asof and growth.get("source_sha256") == a.sha256 and
                growth.get("source_artifact") == a.artifact and
                growth.get("not_for_live_selection") is True and
                all(growth.get(k) is False for k in FLAGS) and growth.get("decision") == "HOLD",
                "GROWTH_SOURCE_MISMATCH")
    from c3_nextgen_shadow import normalize_payloads
    from c3_nextgen_operating import build
    series, invalid, latest, exclusions = normalize_payloads(payloads, days)
    today = {(m, c) for m, c, _ in latest}
    pool, analyses, summary = build([x for x in series if (x["market"], x["code"]) in today],
                                   f"RESEARCH_CHAT_ARTIFACT_{a.artifact}", a.reference_until)
    pool.update(SAFE, research_only=True, not_for_live_selection=True, decision="HOLD")
    for row in pool["candidates"]:
        row.update(shadow_only=True, research_only=True, **SAFE)
    refs = [geometry(x) for x in pool["candidates"] if x["geometry_validated"]]
    comp = None
    if growth is not None:
        want = [(r["code"], r["close"], *(r["reference_geometry"][k] for k in ("low", "high", "stop", "r1", "r2")))
                for r in growth["native_reference_geometry"]]
        got = [(r["code"], r["close"], *(r[k] for k in ("entry_low", "entry_high", "stop_ref", "r1_ref", "r2_ref")))
               for r in refs]
        require(sorted(want) == sorted(got), "INDEPENDENT_NATIVE_GEOMETRY_MISMATCH")
        comp = dict(overlay_rows=len(growth["rows"]), matched_reference_geometries=len(got))
    report = dict(asof=a.asof, source_artifact=a.artifact, source_run=run_id, source_sha256=a.sha256,
                  raw_verified=120, sessions=len(days), market_rows=market_rows,
                  source_raw_rows=sum(map(len,payloads.values())), latest_issuers=len(today),
                  positive_continuous_latest=sum((x["market"],x["code"]) in today for x in series),
                  latest_input_exclusions=dict(Counter(v for k,v in invalid.items() if k in today)),
                  row_exclusions=exclusions, nextgen=summary, reference_geometries=refs,
                  sector_evidence_status="NOT_VERIFIED", financial_screen="NOT_RUN",
                  duplicate_20d="NOT_RUN", actual_fills="NOT_MEASURED", growth_comparison=comp,
                  decision="HOLD", research_only=True, **SAFE)
    # No overwrite, and write only after validation and full calculation.
    a.output.mkdir(parents=True, exist_ok=False)
    for n,d in (("qualified_chart_pool.json", pool), ("research_adapter_report.json", report)):
        with (a.output/n).open("x", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k,t in (("archive",Path),("sha256",str),("asof",str),("artifact",int),
                ("reference-until",str),("output",Path)):
        p.add_argument("--"+k,type=t,required=True)
    p.add_argument("--growth-overlay",type=Path)
    print(json.dumps(run(p.parse_args()),ensure_ascii=False,allow_nan=False))

if __name__ == "__main__":
    main()
