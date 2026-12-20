"""Read-only WATCH entry-path breakdown. No scores, prices or rankings are generated.

CLI: python audit_v3_entry_path.py YYYYMMDD actual_classification.json decision.json out.json
Pass same-run files from digest-verified V3 artifacts. The mobile decision
does not carry a raw hash in the frozen V3 schema; this checker joins the whole
universe by date, ticker, close and bucket, and records the two input hashes.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path

def indexed(rows):
    result={r["code"]:r for r in rows}
    if len(result)!=len(rows): raise ValueError("duplicate codes")
    return result

def build(asof, classified_bytes, mobile_bytes):
    d,f=map(json.loads,(classified_bytes,mobile_bytes))
    if datetime.strptime(asof,"%Y%m%d").strftime("%Y%m%d")!=asof or d["asof"]!=asof or f["asof"]!=asof:
        raise ValueError("different session")
    if any(x.get(k) is not False for x in (d,f) for k in ("trade_approved","delivery_authorized")):
        raise ValueError("not a research-only input")
    actual,diag=indexed(d["candidate_disposition"]),indexed(f["rows"])
    if actual.keys()!=diag.keys(): raise ValueError("different universe")
    out=[]
    for c,a in actual.items():
        b=diag[c]
        if b["close"]!=a["close"] or b["bucket"]!=a["bucket"] or str(b["date"])!=asof:
            raise ValueError("conflicting row: "+c)
        if a["bucket"]!="WATCH": continue
        reasons=a["reasons"]; g=b.get("g"); sd=b["diag"]
        if b.get("plan") is not None: raise ValueError("unexpected WATCH plan")
        if a.get("band") is not None:
            state="EXISTING_BAND_NOT_ACTIONABLE"
        elif sd["structure"]:
            state=("STRUCTURE_OBSERVED_SCOPE_PASSES_NO_FORMAL_BAND" if sd["technical_scope"]
                   else "STRUCTURE_OBSERVED_TECH_SCOPE_BLOCKED")
        elif g:
            state="REFERENCE_GEOMETRY_ONLY"
        elif b["recovery"] and b["compression"]:
            state="RECOVERY_AND_COMPRESSION_NO_GEOMETRY"
        elif b["recovery"]:
            state="RECOVERY_ONLY_NO_GEOMETRY"
        elif b["compression"]:
            state="COMPRESSION_ONLY_NO_GEOMETRY"
        else:
            state="NO_GEOMETRY_OR_SELECTED_OBSERVATION"
        out.append(dict(code=c,name=a["name"],state=state,
            existing_band=a.get("band"),existing_technical_gates=sd["gates"],
            has_reference_levels=bool(g),generic_missing_band="NO_CONFIRMED_ENTRY_BAND" in reasons,
            issuer_unverified=[k for k in a.get("core_risk_reasons",[]) if k.endswith("_UNVERIFIED")],
            session_unverified="MISSING_REGULAR_SESSION_CERTIFIED" in reasons))
    return dict(schema="DOTS_V3_WATCH_ENTRY_PATH_V1",asof=asof,
        source_sha256=d["source_sha256"],classification_json_sha256=hashlib.sha256(classified_bytes).hexdigest(),
        mobile_json_sha256=hashlib.sha256(mobile_bytes).hexdigest(),
        source_artifact=d["source_artifact"],sector_state=f["official_sector_state"],
        evidence_audit=d.get("evidence_audit"),observation_only=True,
        counts=dict(Counter(r["state"] for r in out)),
        missing_band_count=sum(r["generic_missing_band"] for r in out),rows=out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("asof")
    for k in ("classified","mobile","out"): p.add_argument(k,type=Path)
    a=p.parse_args()
    result=build(a.asof,a.classified.read_bytes(),a.mobile.read_bytes())
    a.out.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
    print(result["counts"])
if __name__=="__main__": main()
