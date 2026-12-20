"""Research-only daily KRX OHLC cross-check. Does not create an operating certificate.

Use official MDCSTAT015 past-date CSV for BOTH markets, saved via the official
screen, plus a provenance manifest from the authorized collector. The manifest
SHA must be pinned separately by the caller. A hash proves byte integrity, not
that a CSV originated at KRX. Verify screen/filter/date at collection.
Manifest keys: asof, source_url (SCREEN below), raw_sha256, markets.
Per-market keys: captured_at (timezone-aware), sha256 (exact CSV bytes).
Save unchanged exports as MDCSTAT015_YYYYMMDD_KOSPI.csv and ..._KOSDAQ.csv.
Select KRX, not consolidated/SOR, when a venue filter is available. The
collector must retain the original selection evidence; this checker does not
authenticate a browser download or attest turnover, value or corporate actions.
Use result for review only; do not wire it to regular_session_certified.
CLI: python audit_regular_ohlc.py ASOF RAW_ZIP RAW_SHA EVIDENCE_DIR [--manifest-sha HASH]
"""
import argparse
import csv
from datetime import datetime, timezone, timedelta
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

KST=timezone(timedelta(hours=9))
MARKETS={"KOSPI":"stk", "KOSDAQ":"ksq"}
SCREEN="https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def pin(data, expected):
    if not isinstance(expected,str) or digest(data)!=expected:
        raise ValueError("SHA-256 mismatch")

def decimal(s):
    s=str(s).strip()
    if s in ("","-"): return None
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)",s):
        raise ValueError("not an unadjusted integer price")
    return int(s.replace(",",""))

def index(rows, code, columns):
    out={}
    for row in rows:
        c=row[code].strip()
        if not re.fullmatch(r"[0-9A-Z]{6}",c) or c in out:
            raise ValueError("invalid or duplicate symbol")
        out[c]=tuple(decimal(row[k]) for k in columns)
    if not out: raise ValueError("empty market")
    return out

def audit(asof, raw, raw_sha, evidence, manifest_sha=None):
    day=datetime.strptime(asof,"%Y%m%d").date()
    if day.strftime("%Y%m%d")!=asof: raise ValueError("expected YYYYMMDD")
    pin(raw,raw_sha)
    report=dict(schema="DOTS_KRX_OHLC_CROSSCHECK_V1",asof=asof,raw_sha256=raw_sha,
                reference_url=SCREEN,scope="OHLC_ONLY",
                latest_session_unverified=True,
                operating_certificate_created=False,
                trade_approved=False,delivery_authorized=False,markets={})
    with ZipFile(io.BytesIO(raw)) as z:
        expected={}
        for market,stem in MARKETS.items():
            member=f"krx_live_attempt/{stem}_bydd_trd_{asof}.json"
            if z.namelist().count(member)!=1:
                raise ValueError("missing or duplicate dated raw member")
            rows=json.loads(z.read(member))["OutBlock_1"]
            if any(row["BAS_DD"]!=asof for row in rows): raise ValueError("raw date mismatch")
            expected[market]=index(rows,"ISU_CD",("TDD_OPNPRC","TDD_HGPRC","TDD_LWPRC","TDD_CLSPRC"))
    path=evidence/f"manifest_{asof}.json"
    if not path.is_file():
        report.update(status="DATA_PENDING",reason="MISSING_DATED_KRX_SCREEN_EXPORT",
                      expected_counts={k:len(v) for k,v in expected.items()})
        return report
    manifest=path.read_bytes()
    pin(manifest,manifest_sha)
    m=json.loads(manifest)
    if (m["asof"]!=asof or m["source_url"]!=SCREEN or m["raw_sha256"]!=raw_sha
        or set(m["markets"])!=set(MARKETS)):
        raise ValueError("wrong session, source, archive, or market coverage")
    for market in MARKETS:
        item=m["markets"][market]
        t=datetime.fromisoformat(item["captured_at"])
        if t.utcoffset() is None or t.astimezone(KST).date()<=day:
            raise ValueError("not a historical-date export")
        blob=(evidence/f"MDCSTAT015_{asof}_{market}.csv").read_bytes()
        pin(blob,item["sha256"])
        try: csv_text=blob.decode("utf-8-sig")
        except UnicodeDecodeError: csv_text=blob.decode("cp949")
        reader=csv.DictReader(io.StringIO(csv_text))
        if len(reader.fieldnames or [])!=len(set(reader.fieldnames or [])):
            raise ValueError("duplicate CSV headers")
        screen_rows=list(reader)
        for row in screen_rows:
            label=(row.get("시장구분") or "").strip()
            if label and label not in {market, "유가증권" if market=="KOSPI" else "코스닥",
                                      "유가증권시장" if market=="KOSPI" else "코스닥시장"}:
                raise ValueError("CSV market mismatch")
            for key in ("기준일","일자","거래일"):
                if key in row and row[key].replace("-","").replace(".","").strip()!=asof:
                    raise ValueError("CSV date mismatch")
        official=index(screen_rows,"종목코드",("시가","고가","저가","종가"))
        work=expected[market]; both=official.keys() & work.keys()
        diff=[c for c in sorted(both) if official[c]!=work[c]]
        report["markets"][market]=dict(csv_sha256=item["sha256"],
            work_count=len(work),screen_count=len(official),
            missing_on_screen=sorted(work.keys()-official.keys()),
            missing_in_work=sorted(official.keys()-work.keys()),ohlc_difference=diff)
    full=all(not any(row[k] for k in ("missing_on_screen","missing_in_work","ohlc_difference"))
             for row in report["markets"].values())
    report.update(status="EXACT_OHLC_MATCH_REVIEW_REQUIRED" if full else "MISMATCH",
                  manifest_sha256=manifest_sha)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("asof")
    p.add_argument("raw_zip",type=Path)
    p.add_argument("raw_sha")
    p.add_argument("evidence",type=Path)
    p.add_argument("--manifest-sha")
    a=p.parse_args()
    print(json.dumps(audit(a.asof,a.raw_zip.read_bytes(),a.raw_sha,a.evidence,a.manifest_sha),
                     ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
