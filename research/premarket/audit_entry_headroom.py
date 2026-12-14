"""Read-only audit of fixed historical plans. No orders or return assumptions."""
import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile

PINS = (
    "ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee",
    "4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7",
    "1720ea8890e8cce336ece09c7be8c44501e4a3bcb5379e3f9ab888ca8ea34c89",
    "115599cf4398544a077392b6423e74b93b763fa1107885430bce49b918036e37",
)
TRACKED = ("473980", "439260", "011210", "039130")
HISTORICAL = ("053300", "030530", "028050", "010660", "215200")

def read(z, path):
    return json.loads(z.read(path))

def price_rows(z, prefix, date, codes):
    rows = {}
    for m in ("stk", "ksq"):
        for r in read(z, f"{prefix}/{m}_bydd_trd_{date}.json")["OutBlock_1"]:
            if r["BAS_DD"] != date:
                raise ValueError("DATE")
            if r["ISU_CD"] in codes:
                c = r["ISU_CD"]
                if c in rows:
                    raise ValueError("CODE_COLLISION")
                rows[c] = (m, tuple(int(r[k]) for k in
                    ("TDD_OPNPRC", "TDD_HGPRC", "TDD_LWPRC", "TDD_CLSPRC")))
    if set(rows) != set(codes):
        raise ValueError("MISSING_STOCK")
    return rows

def headroom(low, high, stop, levels):
    if not 0 < stop < low <= high or 100 * (high-stop) > 5 * high:
        raise ValueError("INVALID_FIXED_PLAN")
    levels = {k:v for k,v in levels.items() if v is not None}
    if any(type(v) is not int or v <= high for v in levels.values()):
        raise ValueError("INVALID_RESISTANCE")
    def metrics(v, target_pct=10):
        boundary = Fraction(100*v, 100+target_pct)
        scope = ("ENTIRE_BAND" if boundary >= high else "PART_OF_BAND"
                 if boundary >= low else "NO_PART_OF_BAND")
        return dict(level=v, from_upper_pct=round(100*(v-high)/high,4),
                    from_lower_pct=round(100*(v-low)/low,4), ten_pct_geometry=scope)
    return {k:metrics(v) for k,v in levels.items()}

def audit(files):
    for f,digest in zip(files,PINS,strict=True):
        with f.open("rb") as h:
            if hashlib.file_digest(h,"sha256").hexdigest() != digest:
                raise ValueError("ARCHIVE_DIGEST")
    with (ZipFile(files[0]) as plans, ZipFile(files[1]) as quotes,
          ZipFile(files[2]) as past, ZipFile(files[3]) as past_later):
        d = read(plans, "20261211/daily_decision.json")
        if d["asof"] != "20261211" or d["trade_approved"] is not False or d["telegram_sends"]:
            raise ValueError("BASELINE")
        prices = price_rows(quotes,"krx_live_attempt","20261211",TRACKED)
        key = {x["code"]:x for x in d["candidate_disposition"]}
        current={}
        for c in TRACKED:
            r=key[c]
            if (r["close"]!=prices[c][1][3] or r["signal_date"]!=d["asof"] or
                r["entry_valid_until"]!="2026-12-14T15:30:00+09:00"):
                raise ValueError("PLAN_OR_PRICE")
            week = r["weekly_context"]
            low,high = r["band"]
            known = [w["price"] for w in week["confirmed_weekly_resistances"]
                     if w["known_on"]<=d["asof"] and w["price"]>high]
            levels = {"r1":r["r1"], "r2":r["r2"], "weekly":min(known,default=None)}
            values=headroom(low,high,r["stop"],levels)
            current[c] = dict(price_state=r["price_state"], metrics=values,
                              nearest_known=min(values.values(),key=lambda x:x["level"],default=None))
        future=price_rows(past_later,"krx_source","20261125",HISTORICAL)
        archived={r["code"]:r for r in read(past,"entry_geometry_audit.json")["candidates"]}
        old={}
        for c, (m,(o,h,l,x)) in future.items():
            r=archived.get(c)
            if r is None:
                old[c]={"state":"NO_ARCHIVED_GEOMETRY_IN_THIS_SNAPSHOT"};continue
            if not r["geometry_validated"]:
                old[c]={"state":"REJECTED_ARCHIVED_GEOMETRY","risk_pct":r["risk_pct"]};continue
            low,high=r["entry_low"],r["entry_high"]
            headroom(low,high,r["stop_ref"],{})
            old[c]={"open_above":o>high,"observed_points":{k:v for k,v in zip("OHLC",(o,h,l,x)) if low<=v<=high},
                    "range_overlap":h>=low and l<=high,"fill":None,"time_order":None}
        return dict(asof=d["asof"],current=current,historical_signal="20261124",
                    historical_observation="20261125",historical=old,live_change=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("zips",nargs=4,type=Path,help="WORK plans, official prices, November plans, November quotes")
    print(json.dumps(audit(p.parse_args().zips),indent=2,ensure_ascii=False))
