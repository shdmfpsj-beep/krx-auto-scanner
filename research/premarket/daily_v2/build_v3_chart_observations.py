"""Read-only 351-name chart evidence sidecar; never changes eligibility or scores.

CLI: python build_v3_chart_observations.py phone.json diag.json sector.json OUTPUT
Consumer: join output rows by code on the same asof and source provenance.
Use observations for display only. Never use them as inputs to chart score,
sector score, or TOP eligibility.
"""
import argparse
import hashlib
from zipfile import ZipFile
from collections import Counter
import json
from math import isfinite
from pathlib import Path

WEIGHTS = dict(structure=35, growth=25, sector=20, turnover=15, relative_strength=5)
TURNOVER_MIN = 1_000_000_000

def numeric(v):
    return type(v) in (int, float) and isfinite(v)

def indexed(rows):
    keyed = {r["code"]: r for r in rows}
    if len(keyed) != len(rows):
        raise ValueError("duplicate codes")
    return keyed

def build(phone, diag, sector):
    if (phone.get("schema") != "ULTIMATE_V3_PHONE_INPUT_V1"
        or diag.get("schema") != "DOTS_STRUCTURE_DIAGNOSTICS_V1"
        or sector.get("schema") != "DOTS_DAILY_OFFICIAL_SECTOR_V1"):
        raise ValueError("unsupported schema")
    provenance = [phone["source_artifact"], phone["source_sha256"]]
    if not (phone["asof"] == diag["asof"] == sector["asof"]
            and provenance == diag["inputs"]["raw"]
            == [sector["source_artifact"], sector["source_sha256"]]
            and phone["classification_input_sha256"] == diag["inputs"]["class351"][1]
            and phone["weights"] == WEIGHTS):
        raise ValueError("incompatible source, session or weights")
    # This sidecar consumes a pending manifest, not an official score input.
    if not (sector["status"] == phone["official_sector_state"] == "DATA_PENDING"
            and sector.get("score") is None and sector["rows"] == []):
        raise ValueError("use the existing official sector ingestion for verified scores")
    src, obs = indexed(phone["rows"]), indexed(diag["rows"])
    if src.keys() != obs.keys():
        raise ValueError("ticker set mismatch")
    rows = []
    for code, p in src.items():
        o = obs[code]
        if p["close"] != o["close"] or p["bucket"] != o["bucket"]:
            raise ValueError("close or bucket mismatch: " + code)
        if p["observed_scores"]["sector"] is not None:
            raise ValueError("unexpected sector score in pending input: " + code)
        case = diag["case_details"].get(code, {})
        turnover = case.get("value20_krw")
        if turnover is not None and (not numeric(turnover) or turnover < 0):
            raise ValueError("invalid turnover: " + code)
        limit_state = ("UNKNOWN_IN_SIDECAR" if turnover is None else
                       "MEETS_10EOK" if turnover >= TURNOVER_MIN else "BELOW_10EOK")
        ref = p["reference"]
        raw_ref = o["reference"]
        loc = None
        if ref is not None and raw_ref is not None:
            if any(ref[k] != raw_ref[j] for k,j in (
                ("low","lo"), ("high","hi"), ("stop","stop"), ("r1","r1"),
                ("r2","r2"), ("expiry","expiry"))):
                raise ValueError("reference mismatch: " + code)
            loc = raw_ref["location"]
        tag = []
        if raw_ref and raw_ref.get("latest_test_recovery") is True and loc:
            tag.append("SUPPORT_TEST_CLOSE_RECOVERY_OBSERVED")
        values = [o.get(k) for k in ("range5_pct","prior_range5_pct","volume5_change_pct")]
        if all(numeric(v) for v in values) and values[0]<values[1] and values[2]<0:
            tag.append("FIVE_SESSION_RANGE_AND_VOLUME_CONTRACTION")
        if loc == "ABOVE":
            tag.append("CLOSE_ABOVE_REFERENCE_NOT_BREAKOUT_CONFIRMATION")
        confirm = p["observed_scores"]["structure"]
        rows.append(dict(code=code,name=p["name"],bucket=p["bucket"],close=p["close"],
            chart_input_state=o["state"], existing_chart_score=confirm,
            diagnostic_reference=ref if loc else None, close_vs_reference=loc,
            chart_observations=tag, native_pattern=case.get("pattern"),
            early_rise_confirmed=None, pullback_confirmed=None,
            breakout_preparation_confirmed=None, vcp_confirmed=None,
            avg_turnover_20d_krw=turnover, turnover_gate_observation=limit_state,
            ma20_5session_change=o.get("ma20_5session_change"),
            turnover5_change_pct=o.get("turnover5_change_pct"),
            volume5_change_pct=o.get("volume5_change_pct"),
            range5_pct=o.get("range5_pct"), prior_range5_pct=o.get("prior_range5_pct"),
            median_relative_strength_pp=case.get("median_relative_strength_pp")))
    return dict(schema="ULTIMATE_V3_CHART_OBSERVATIONS_V1", asof=phone["asof"],
        source_artifact=provenance[0], source_sha256=provenance[1], view_at=phone["view_at"],
        classification_input_sha256=phone["classification_input_sha256"],
        observation_only=True, trade_approved=False, delivery_authorized=False,
        official_sector_state=sector["status"], missing_official_market_days=sector["missing_market_day_exports"],
        chart_input_counts=dict(Counter(r["chart_input_state"] for r in rows)), rows=rows)

def attach_to_brief(brief, sidecar):
    """Attach display-only diagnostics to the existing no-send Chat V3 brief."""
    if (str(brief["asof"]) != sidecar["asof"] or any(
            brief.get(k) is not False for k in ("trade_approved","delivery_authorized","orders_enabled"))):
        raise ValueError("not a matching no-send Chat V3 brief")
    b, o = indexed(brief["rows"]), indexed(sidecar["rows"])
    if b.keys() != o.keys():
        raise ValueError("brief/sidecar ticker set mismatch")
    for c,r in b.items():
        if (str(r["date"]) != sidecar["asof"] or r["close"] != o[c]["close"]
            or r["bucket"] != o[c]["bucket"] or "dots_chart_observation" in r):
            raise ValueError("brief row mismatch: " + c)
    return brief | {"rows":[r | {"dots_chart_observation":o[r["code"]]} for r in brief["rows"]],
                    "dots_chart_observation_meta":{k:v for k,v in sidecar.items() if k!="rows"}}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("phone","diagnostic","sector","output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--chat-zip", type=Path)
    p.add_argument("--chat-sha256")
    p.add_argument("--brief-out", type=Path)
    a=p.parse_args()
    if bool(a.chat_zip) != bool(a.chat_sha256) or bool(a.chat_zip) != bool(a.brief_out):
        p.error("supply --chat-zip, --chat-sha256 and --brief-out together")
    result=build(*(json.loads(path.read_text(encoding="utf-8")) for path in (a.phone,a.diagnostic,a.sector)))
    if a.chat_zip:
        if hashlib.sha256(a.chat_zip.read_bytes()).hexdigest() != a.chat_sha256:
            raise ValueError("Chat archive digest mismatch")
        with ZipFile(a.chat_zip) as z:
            merged=attach_to_brief(json.loads(z.read("brief.json")), result)
        a.brief_out.write_text(json.dumps(merged,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
    a.output.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
    print(result["chart_input_counts"])

if __name__=="__main__":
    main()

