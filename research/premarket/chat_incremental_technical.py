"""Read-only research adapter for pinned incremental KRX archive."""
import argparse, hashlib, json, zipfile
from pathlib import Path
from c3_source_archive import ENDPOINTS, expected_sessions, validate_payloads
from c3_nextgen_shadow import normalize_payloads
from c3_nextgen_operating import build

def run(archive,pin,day,expiry,out):
    binary=archive.read_bytes()
    if hashlib.sha256(binary).hexdigest()!=pin: raise ValueError("ARCHIVE_HASH")
    payloads={}
    with zipfile.ZipFile(archive) as z:
        if z.testzip() or len(z.namelist())!=len(set(z.namelist())): raise ValueError("ZIP")
        m=json.loads(z.read("krx_source_manifest.json"))
        receipt=json.loads(z.read("receipt.json"))
        days=expected_sessions(day)
        if m["schema"]!="C3_RESEARCH_RESUMED_RAW_SOURCE_V1" or m["asof"]!=day or m["session_dates"]!=days or receipt["status"]!="COMPLETE" or receipt["asof"]!=day or receipt["trade_approved"] is not False or receipt["delivery_authorized"] is not False: raise ValueError("SOURCE_SCOPE")
        for d in days:
            for ep in ENDPOINTS.values():
                name="krx_live_attempt/"+ep+"_"+d
                raw=z.read(name+".json")
                meta=json.loads(z.read(name+".meta.json"))
                rows=json.loads(raw)["OutBlock_1"]
                if (meta["sha256"],meta["asof"],meta["endpoint"],meta["rows"],meta["http_status"])!=(hashlib.sha256(raw).hexdigest(),d,ep,len(rows),200): raise ValueError("RAW_IDENTITY")
                payloads[d,ep]=rows
    verification=validate_payloads(payloads,days)
    series,invalid,latest,excluded=normalize_payloads(payloads,days)
    pool,analyses,summary=build(series,pin,expiry)
    out.mkdir(parents=True,exist_ok=False)
    summary.update(source_sha256=pin,raw_market_symbols=len(latest),source_verification=verification,trade_approved=False,delivery_authorized=False,decision="HOLD",duplicate_scope_verified=False)
    for name,obj in [("qualified_chart_pool",pool),("summary",summary)]:
        (out/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path);p.add_argument("pin");p.add_argument("day");p.add_argument("expiry");p.add_argument("out",type=Path)
    a=p.parse_args();run(a.archive,a.pin,a.day,a.expiry,a.out)
