"""Daily read-only WATCH review from a date-matched V3 decision and KRX OHLC archive.

python audit_v3_focus_watch.py YYYYMMDD raw.zip RAW_SHA focus.zip FOCUS_SHA out.json
No classifications, scores, levels, orders, or production parameters are changed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

RAW = re.compile(r"krx_live_attempt/(?:stk|ksq)_bydd_trd_(\d{8})\.json")

def checked(path, expected):
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=expected:
        raise ValueError(f"archive digest mismatch: {path.name}")
    return ZipFile(path)

def build(asof, raw, raw_sha, focus, focus_sha):
    with checked(focus, focus_sha) as z:
        d=json.loads(z.read("decision.json"))
    if d["asof"]!=asof or not all(d.get(k) is False for k in
                                ("orders_enabled","trade_approved","delivery_authorized")):
        raise ValueError("expected date-matched no-send decision")
    picks=[r for r in d["rows"] if r["bucket"]=="WATCH" and
           (r["diag"]["structure"] or (r["recovery"] and r["compression"]))]
    track={r["code"]:{} for r in picks}
    if len(track)!=len(picks):
        raise ValueError("duplicate WATCH code")
    with checked(raw,raw_sha) as z:
        files=[(m[1], p) for p in z.namelist() if (m:=RAW.fullmatch(p))]
        dates=sorted({day for day,_ in files})
        if not dates or dates[-1]!=asof:
            raise ValueError("official archive ends on a different date")
        for day,p in files:
            if day not in dates[-10:]:
                continue
            for x in json.loads(z.read(p))["OutBlock_1"]:
                c=x["ISU_CD"]
                if c not in track:
                    continue
                if day in track[c] or x["BAS_DD"]!=day:
                    raise ValueError("bad market/date join")
                bar={k:int(x[f].replace(",","")) for k,f in
                     dict(open="TDD_OPNPRC",high="TDD_HGPRC",low="TDD_LWPRC",close="TDD_CLSPRC").items()}
                if not 0<bar["low"]<=min(bar["open"],bar["close"])<=max(bar["open"],bar["close"])<=bar["high"]:
                    raise ValueError("bad OHLC")
                track[c][day]=bar
    rows=[]
    for r in picks:
        c=r["code"]; h=track[c]
        if str(r["date"])!=asof or list(sorted(h))!=dates[-10:] or h[asof]["close"]!=r["close"]:
            raise ValueError("incomplete price join: "+c)
        z=r["diag"]
        g=r.get("g")
        b=h[asof]
        position=None if not g else ("ABOVE" if b["close"]>g["high"] else
                  "BELOW" if b["close"]<g["low"] else "INSIDE")
        rows.append(dict(code=c,name=r["name"],structure_observed=z["structure"],
            recovery_compression=bool(r["recovery"] and r["compression"]),
            technical_scope=z["technical_scope"], entry_plan=r["plan"],
            existing_diagnostics=z, observation=r["observations"],
            historical_levels=g, close_vs_historical_band=position,
            day_low_above_band=None if not g else b["low"]>g["high"],
            upper_to_r1_pct=None if not g else round(100*(g["r1"]/g["high"]-1),4),
            latest_bar=b, lows_by_5_sessions=[min(h[dt]["low"] for dt in group)
                  for group in (dates[-10:-5],dates[-5:])], trend_observation=r["trend"]))
    return dict(schema="DOTS_V3_WATCH_FOCUS_V1",asof=asof,raw_sha256=raw_sha,
                focus_sha256=focus_sha,sector_state=d["official_sector_state"],
                observation_only=True,rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("asof")
    p.add_argument("raw",type=Path)
    p.add_argument("raw_sha")
    p.add_argument("focus",type=Path)
    p.add_argument("focus_sha")
    p.add_argument("output",type=Path)
    a=p.parse_args()
    a.output.write_text(json.dumps(build(a.asof,a.raw,a.raw_sha,a.focus,a.focus_sha),
                                   ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()
