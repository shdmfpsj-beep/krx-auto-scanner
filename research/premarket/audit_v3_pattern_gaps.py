"""Replay existing NEXTGEN on V3 technical-scope WATCH without a structure.
Run with the existing NEXTGEN modules & normalizer on PYTHONPATH.
python audit_v3_pattern_gaps.py ASOF RAW_ZIP RAW_SHA FOCUS_ZIP FOCUS_SHA OUT
Read-only: never creates a price plan, score, order, or alert.
"""
import argparse, hashlib, json
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median
from zipfile import ZipFile
from normalizer import normalize_payloads, ENDPOINTS
from c3_nextgen_engine import analyze_symbol

def checked(path, sha):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
        raise ValueError("archive digest mismatch")
    return ZipFile(path)

def audit(day, raw, raw_sha, focus, focus_sha):
    d=datetime.strptime(day,"%Y%m%d")
    if d.strftime("%Y%m%d")!=day: raise ValueError("expected YYYYMMDD")
    with checked(focus,focus_sha) as z:
        f=json.loads(z.read("decision.json"))
    if f["asof"]!=day or any(f.get(k) is not False for k in ("trade_approved","delivery_authorized","orders_enabled")):
        raise ValueError("not a dated no-send snapshot")
    with checked(raw,raw_sha) as z:
        ds=json.loads(z.read("krx_source_manifest.json"))["session_dates"]
        if len(ds)!=60 or ds!=sorted(set(ds)) or ds[-1]!=day: raise ValueError("wrong session window")
        p={(d,e):json.loads(z.read(f"krx_live_attempt/{e}_{d}.json"))["OutBlock_1"]
           for d in ds for e in ENDPOINTS.values()}
    symbols,_,latest,_=normalize_payloads(p,ds)
    live={(m,c) for m,c,_ in latest}
    s={x["code"]:x for x in symbols if (x["market"],x["code"]) in live}
    bm={m:median(x["bars"][-1]["close"]/x["bars"][-21]["close"]-1 for x in s.values()
                 if x["market"]==m) for m in ENDPOINTS}
    picks=[r for r in f["rows"] if r["bucket"]=="WATCH" and r["diag"]["technical_scope"] and not r["diag"]["structure"]]
    codes={r["code"] for r in picks}
    if len(codes)!=len(picks): raise ValueError("duplicate selection")
    rows=[]
    for r in picks:
        c=r["code"]; x=s[c]; bs=x["bars"]
        if str(r["date"])!=day or bs[-1]["close"]!=r["close"] or r.get("plan") is not None:
            raise ValueError("row data mismatch: "+c)
        a=analyze_symbol(bs,x["market"],c,x["name"],bm[x["market"]],raw_sha)
        t=a["structure"]["latest"]
        if (not a["opportunity_scope"] or a["new_structure_candidate"]
            or t["direction"]!=r["diag"]["direction"]):
            raise ValueError("engine/version mismatch: "+c)
        pl=a["representative_plan"] or {}
        g=pl.get("geometry") or {}
        why=a["reasons"]
        broad=("NO_FRESH_CONFIRMED_PATTERN" in why and
               any(k in why for k in ("MAJOR_UP_STRUCTURE_NOT_CONFIRMED","MAJOR_UP_STRUCTURE_INVALIDATED")))
        rows.append(dict(code=c,name=r["name"],direction=t["direction"],
                         protected_low_active=t["protected_low_active"],pullback_state=a["pullback"]["state"],
                         generic_double_missing=broad,reasons=why,pattern=pl.get("pattern"),
                         plan_state=pl.get("state"),old_event_count=len(a["plans"]),
                         latest_event_date=max((p.get("trigger_date") or "" for p in a["plans"]),default="") or None,
                         geometry_calculated=bool(g),geometry_valid=g.get("valid"),
                         reference_visible=bool(r.get("g")),real_entry=False,
                         recovery_and_compression=bool(r["recovery"] and r["compression"])))
    counts=lambda seq:dict(Counter(seq))
    return dict(asof=day,raw_sha256=raw_sha,focus_sha256=focus_sha,
                schema="DOTS_V3_NEXTGEN_PATTERN_GAPS_V1",observation_only=True,
                counts=dict(total=len(rows),both_missing=sum(r["generic_double_missing"] for r in rows),
                both_missing_direction=counts(r["direction"] for r in rows if r["generic_double_missing"]),
                reason_counts=counts(k for r in rows for k in r["reasons"]),
                reference_visible=sum(r["reference_visible"] for r in rows)),rows=rows)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("day","raw","raw_sha","focus","focus_sha","out"): p.add_argument(k)
    a=p.parse_args()
    o=audit(a.day,Path(a.raw),a.raw_sha,Path(a.focus),a.focus_sha)
    Path(a.out).write_text(json.dumps(o,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
    print(o["counts"])
