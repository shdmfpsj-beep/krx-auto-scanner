"""Optional read-only add-on for DOTS_V3_WATCH_FOCUS_V1.

python build_v3_watch_context.py ASOF dots_v3_watch_focus_ASOF.json output.json
Join by (asof, code). This does not infer an entry, resistance target, score,
or sector classification. No cached price is carried across sessions.
"""
import argparse
import json
import math
import re
from datetime import date
from pathlib import Path

def number(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0

def compare(a,b):
    return round(100*(b/a-1),4) if number(a) and number(b) else None

def build(data, asof):
    if not re.fullmatch(r"[0-9]{8}",asof):
        raise ValueError("invalid asof")
    date.fromisoformat(asof)
    if (data["asof"]!=asof or data["schema"]!="DOTS_V3_WATCH_FOCUS_V1"
        or data.get("observation_only") is not True):
        raise ValueError("wrong date or source schema")
    if any(not re.fullmatch(r"[a-f0-9]{64}",data[k]) for k in ("raw_sha256","focus_sha256")):
        raise ValueError("source hash metadata missing")
    out=[]
    seen=set()
    for r in data["rows"]:
        c=r["code"]
        if c in seen:
            raise ValueError("duplicate code")
        seen.add(c)
        if r.get("entry_plan") is not None:
            raise ValueError("WATCH add-on cannot contain an active plan")
        prior,recent=r["lows_by_5_sessions"]
        close=r["latest_bar"]["close"]
        if not all(number(v) for v in (prior,recent,close)):
            raise ValueError("invalid OHLC evidence")
        d=r["existing_diagnostics"]
        if r["recovery_compression"] is True and recent>prior:
            zone=d.get("resistance")
            distance=(compare(close,zone[0]) if isinstance(zone,list)
                        and len(zone)==2 and number(zone[0]) and zone[0]>close else None)
            out.append(dict(code=c,name=r["name"],bucket="WATCH",
                prior_5_low=prior,recent_5_low=recent,close=close,
                resistance_zone_observed=zone,close_to_resistance_lower_pct=distance,
                engine_direction=d["direction"],engine_state=d.get("state"),
                technical_scope=d["technical_scope"],technical_gates=d["gates"],
                turnover_20=d["turnover_20"],market_relative_pp=d["rs_pp"],
                price_plan=None,r1=None,r2=None,trend_context=r["trend_observation"]))
    historical=[dict(code=r["code"],name=r["name"],
                 old_upper_to_r1_pct=r["upper_to_r1_pct"],expiry=r["historical_levels"].get("expiry"),
                 reference_only=True)
                for r in data["rows"] if r["close_vs_historical_band"]=="INSIDE"
                and r.get("historical_levels")]
    return dict(schema="DOTS_V3_WATCH_CONTEXT_V1",asof=asof,
                raw_sha256=data["raw_sha256"],focus_sha256=data["focus_sha256"],
                sector_state=data["sector_state"],observation_only=True,
                rows=out,in_band_historical_references=historical)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("asof")
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    result=build(json.loads(args.source.read_text(encoding="utf-8")),args.asof)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
