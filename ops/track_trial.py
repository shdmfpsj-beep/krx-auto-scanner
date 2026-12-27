"""Read official pairs from immutable Drive snapshots; no network or re-collection."""
from pathlib import Path
from datetime import datetime, timezone
import os, json, zipfile, io
from global_catalyst_v2 import KST, instant, digest, encoded, require
from catalyst_v2_live import SharedDay, TRIAL, frozen, check
from catalyst_v2_certified_closes import certified_day
from catalyst_v2_outcomes import build_ledger


def sessions(results,report):
    # Each SWING expiry comes from its current XKRX trading session. No guessing
    # through missing reviews, weekends, holidays, suspensions or unavailable days.
    day=report["asof"]
    days=[]
    while len(days)<11 and day+"/review.json" in results.namelist():
        raw=results.read(day+"/review.json")
        if not days:require(digest(raw)==report["source_review_sha256"],"ORIGINAL_REPORT")
        review=json.loads(raw)
        require(review["asof"]==day and review["orders_enabled"] is False,"REVIEW")
        days.append(day)
        successor=instant(review["expiry"]).astimezone(KST).strftime("%Y%m%d")
        require(successor>day,"SESSION_ORDER")
        if len(days)==1:require(successor==report["trade_date"],"SESSION_GAP")
        day=successor
    return days


def observations(day, inputs, results, now):
    rec,report,_=frozen(day)
    require(rec["prospective"] is True and report["trade_date"]==TRIAL and
            instant(report["cutoff"])<=instant(rec["frozen_at"]) and
            instant(rec["frozen_at"]).astimezone(KST).strftime("%Y%m%d%H")==TRIAL+"08","FREEZE")
    days=sessions(results,report)
    horizons=[n for n in (1,3,5,10) if n<len(days)]
    if not horizons or not report["rows"]:return "NOT_DUE"
    key="outcomes_"+days[horizons[-1]]
    if day.read(key) is not None:return "DUPLICATE_BLOCKED"
    prior=next((day.read("outcomes_"+days[h]) for h in reversed(horizons[:-1])
                if day.read("outcomes_"+days[h]) is not None),None)
    at=now.isoformat()
    closes={r["code"]:{} for r in report["rows"]}
    proofs={}
    for n in [0]+horizons:
        d=days[n]
        raw=inputs.read("SWING_RAW_"+d+".zip")
        regular=inputs.read("KRX_session_"+d+".zip")
        # Archive provenance is the Drive-checksum-verified SWING inputs ZIP.
        # The independently timestamped regular CSV must agree with BOTH raw markets.
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            require(len(z.namelist())==2,"RAW_COUNT")
            hashes={k:digest(z.read(k)) for k in z.namelist()}
        prices,proof=certified_day(d,raw,regular,hashes,observed_at=at)
        proofs[d]=proof
        for code in closes:
            if code in prices:closes[code][d]=prices[code]
    if prior:
        for d,p in prior["daily_pairs"].items():require(proofs.get(d)==p,"HISTORY_CHANGED")
    certified=dict(schema="catalyst-krx-official-closes-v1",regular_session_certified=True,
                   observed_at=at,sessions=days,closes=closes,source_sha256=digest(encoded(proofs)))
    ledger=build_ledger(report,certified,prior)
    ledger.update(daily_pairs=proofs,source_type="DRIVE_SWING_RAW_AND_REGULAR_RECEIPT",
                  inputs_sha256=os.environ["INPUTS_SHA256"],results_sha256=os.environ["RESULTS_SHA256"])
    require(day.once(key,ledger),"DUPLICATE")
    return key


def archive(name,env):
    blob=Path(name).read_bytes()
    require(digest(blob)==os.environ[env],"DRIVE_CHECKSUM")
    z=zipfile.ZipFile(io.BytesIO(blob))
    require(len(set(z.namelist()))==len(z.namelist()),"DUPLICATE_PATH")
    return z


def main():
    os.umask(0o077)
    before=Path("v2.json").read_bytes()
    box=[check(json.loads(before))]
    day=SharedDay(TRIAL,lambda:box[0],lambda s:box.__setitem__(0,s))
    with archive("inputs.zip","INPUTS_SHA256") as inputs,archive("swing.zip","RESULTS_SHA256") as results:
        status=observations(day,inputs,results,datetime.now(timezone.utc))
    if status.startswith("outcomes_"):
        target=encoded(box[0])+b"\n"
        with Path("next.json").open("xb") as f:f.write(target)
        print(digest(before),digest(target))
    print(status)


if __name__=="__main__":main()
