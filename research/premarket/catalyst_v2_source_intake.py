"""Read existing public GitHub collector artifacts; never recollect market/news.

GitHub Actions metadata plus ZIP digest attest archive availability, not the
truth of headlines, macro publication dates, or issuer linkage. The caller
can prepare a private V2 preview; this module never posts or sends.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import zipfile
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from global_catalyst_v2 import KST, adapt_rss, check_snapshot, datestr, digest, encoded, instant, require

REPO = "shdmfpsj-beep/krx-auto-scanner"
REPO_ID = 1411439822
SOURCES = {
    "macro": ("global_macro_risk_v618_free.yml", "c3-k100-v618-global-macro-0835-no-trade",
              "v618_global_macro_status.json", None, 1),
    "gdelt": ("global_sector_morning.yml", "global-sector-morning",
              "global_sector_news_status.json", "global_sector_articles.csv", 1),
    "rss": ("c3_daily_20k_market_news.yml", "c3-daily-20k-market-and-weekend-news",
            "c3_20k_full_market_status.json", "c3_20k_domestic_news.csv", 3),
}
MAX_ZIP = 25 * 1024 * 1024


def api(path, *, binary=False):
    """Use pre-existing gh authentication, fixed same-repo GET only."""
    require(path.startswith("repos/"+REPO+"/actions/"), "GITHUB_PATH")
    out = subprocess.check_output(["gh", "api", "--method", "GET", path],
                                  timeout=45, stderr=subprocess.DEVNULL)
    if binary:
        require(len(out) <= MAX_ZIP, "ZIP_LIMIT")
        return out
    return json.loads(out)


def utc_text(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def select_source(kind, cutoff, fetch=api):
    workflow, name, js, csv_name, days = SOURCES[kind]
    prefix = "repos/"+REPO+"/actions/"
    start = datetime.combine(cutoff.date(), time(0), KST) if days == 1 else cutoff-timedelta(days=days)
    # Include late runs for an explicit late/missing distinction. Limit to
    # the intended date; no re-running old jobs and no future source use.
    end = datetime.combine(cutoff.date()+timedelta(days=1), time(0), KST)
    query = urlencode({"branch":"main", "created":utc_text(start)+".."+utc_text(end),
                       "per_page":100})
    record = {"kind":kind, "workflow":workflow, "status":"MISSING", "tag":"UNKNOWN"}
    result = fetch(prefix+"workflows/"+workflow+"/runs?"+query)
    runs = result.get("workflow_runs", [])
    require(result.get("total_count") == len(runs) and len(runs)<=100, "INCOMPLETE_RUN_LIST")
    late = []
    options = []
    for r in runs:
        if r.get("head_branch")!="main" or r.get("conclusion")!="success" or r.get("status")!="completed":
            continue
        created, done = instant(r.get("created_at")), instant(r.get("updated_at"))
        if not created or not done or not start <= created <= done < end:
            continue
        rid = r.get("id")
        require(type(rid) is int and rid>0, "RUN_ID")
        listing = fetch(prefix+"runs/"+str(rid)+"/artifacts?per_page=100")
        artifacts = listing.get("artifacts", [])
        require(listing.get("total_count")==len(artifacts) and len(artifacts)<=100,"INCOMPLETE_ARTIFACT_LIST")
        for a in artifacts:
            if a.get("name")!=name or a.get("expired") is not False:
                continue
            when, updated = instant(a.get("created_at")), instant(a.get("updated_at"))
            binding = a.get("workflow_run", {})
            aid = a.get("id")
            sha = a.get("digest", "")
            if (type(aid) is not int or aid<=0 or not when or not updated or
                not created<=when<=updated or binding.get("id")!=rid or
                binding.get("repository_id")!=REPO_ID or binding.get("head_repository_id")!=REPO_ID or
                binding.get("head_branch")!="main" or binding.get("head_sha")!=r.get("head_sha") or
                not re.fullmatch(r"sha256:[a-f0-9]{64}", sha) or
                type(a.get("size_in_bytes")) is not int or not 0<a["size_in_bytes"]<=MAX_ZIP):
                continue
            audit = dict(record, run_id=rid, artifact_id=aid, head_sha=r["head_sha"],
                         archive_sha256=sha[7:], run_completed_at=utc_text(done),
                         artifact_created_at=utc_text(when), artifact_updated_at=utc_text(updated))
            if max(done,updated)>cutoff:
                late.append(audit)
            else:
                options.append((when,aid,audit))
    if not options:
        return None, dict(max(late, key=lambda x:x["artifact_created_at"]) if late else record,
                          status="AFTER_CUTOFF" if late else "MISSING")
    # Use latest complete artifact, not a later revision or fallback to
    # a different file after an integrity failure.
    _,aid,audit=max(options)
    blob=fetch(prefix+"artifacts/"+str(aid)+"/zip", binary=True)
    require(isinstance(blob, bytes) and len(blob)<=MAX_ZIP and digest(blob)==audit["archive_sha256"], "ZIP_HASH")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        files=z.infolist()
        require(len(files)<=200 and sum(f.file_size for f in files)<=MAX_ZIP, "ZIP_EXPANSION")
        names=z.namelist()
        require(len(set(names))==len(names),"ZIP_DUPLICATE")
        require(z.testzip() is None,"ZIP_CRC")
        def member(base):
            hits=[n for n in names if n.rsplit("/",1)[-1]==base]
            require(len(hits)==1,"ZIP_MEMBER")
            return z.read(hits[0])
        status=json.loads(member(js))
        rows=list(csv.DictReader(io.StringIO(member(csv_name).decode("utf-8-sig")))) if csv_name else []
    if kind=="rss":
        snapshot=adapt_rss(status,rows)
    elif kind=="gdelt":
        snapshot=dict(status,article_rows=rows)
    else:
        snapshot=status
    require(isinstance(snapshot,dict),"SNAPSHOT")
    checked=check_snapshot(kind,snapshot,cutoff)
    stamp=instant(checked.get("observed_at"))
    if not stamp or stamp>instant(audit["artifact_created_at"]):
        return None,dict(audit,status="INVALID_COLLECTION_TIMESTAMP")
    audit.update(status=checked["status"], observation_count=len(checked["observations"]),
                 snapshot_sha256=digest(encoded(snapshot)),
                 collection_observed_at=checked.get("observed_at"),
                 source_truth_verified=False)
    # Preserve status evidence separately. Background is never a directional tag.
    return (snapshot if checked["status"]=="BACKGROUND_ONLY" else None),audit


def collect(day, fetch=api):
    cutoff=datetime.combine(datestr(day),time(8,35),KST)
    out, records={},[]
    for kind in SOURCES:
        try:
            snap,row=select_source(kind,cutoff,fetch)
            if snap is not None:out[kind]=snap
            records.append(row)
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
                AttributeError, zipfile.BadZipFile, RuntimeError) as exc:
            records.append({"kind":kind,"status":"READ_OR_INTEGRITY_FAILED","tag":"UNKNOWN",
                            "error_type":type(exc).__name__})
    records.append({"kind":"dart","status":"PRIVATE_TIMESTAMPED_INPUT_REQUIRED","tag":"UNKNOWN"})
    return out,{"schema":"catalyst-v2-source-availability-v1","trade_date":day,
                "cutoff":cutoff.isoformat(),"checked_at":datetime.now(timezone.utc).isoformat(),
                "sources":records,"orders_enabled":False,"delivery_authorized":False}


def prepare_from_existing(archive, asof, trade_day, *, fetch=api, now=None):
    """Private no-send V2 connection. Preserve source receipt audit in the bundle."""
    from catalyst_v2_bridge import prepare, make_request, render
    from global_catalyst_v2 import load_swing
    snapshots, audit=collect(trade_day,fetch)
    bundle=prepare(archive,asof,snapshots=snapshots,now=now)
    report=bundle["report"]
    require(report["trade_date"]==trade_day,"TRADE_DATE_BINDING")
    bundle["source_availability"]=audit
    for source, proof in zip(report["sources"],audit["sources"]):
        require(source["kind"]==proof["kind"],"SOURCE_ORDER")
        if source["kind"] not in snapshots:
            source["status"]=proof["status"]
    # Bind actual upload evidence to the report and distinct collaboration request.
    report["source_availability_sha256"]=digest(encoded(audit))
    _,packet,_,_=load_swing(archive,asof)
    req=make_request(report,packet)
    req["payload"]["source_availability_sha256"]=report["source_availability_sha256"]
    req["fingerprint"]=digest(encoded(req["payload"]))
    report["v2_request_fingerprint"]=req["fingerprint"]
    bundle["request"]=req
    bundle["preview"]=render(report,report["crosscheck_v1"])
    return bundle


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trade-day",required=True)
    a=p.parse_args()
    _,audit=collect(a.trade_day)
    # Only public-source metadata; not article contents, private report or tokens.
    print(json.dumps(audit,ensure_ascii=False,sort_keys=True))
    print("SOURCE_INTAKE_READ_ONLY_NO_SEND")

if __name__=="__main__":main()
