"""Certified close adapter for the existing SWING private daily files.

No collection, simulated fills, trading or publishing. Reuse market
validation and official regular-session CSV from existing producer.
"""
import csv
import io
import json
import re
import zipfile
from datetime import datetime,time,timezone
from pathlib import Path
from global_catalyst_v2 import KST,datestr,digest,encoded,instant,require
from catalyst_v2_outcomes import build_ledger

ENDPOINTS={"KOSPI":"stk_bydd_trd","KOSDAQ":"ksq_bydd_trd"}
KRX=("TDD_OPNPRC","TDD_HGPRC","TDD_LWPRC","TDD_CLSPRC","ACC_TRDVOL","ACC_TRDVAL")
CSV=("시가","고가","저가","종가","거래량","거래대금")


def integer(v):
    v=str(v).replace(",","").strip()
    if v in ("-",""):return 0
    require(re.fullmatch("[0-9]+",v),"NONINTEGER_KRX")
    return int(v)


def certified_day(day, raw, session, file_hashes, *, observed_at):
    from c3_source_archive import check_rows
    when=instant(observed_at)
    require(when and when>=datetime.combine(datestr(day),time(15,30),KST),"NOT_CLOSED")
    source={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        expected={e+"_"+day+".json" for e in ENDPOINTS.values()}
        require(len(z.namelist())==2 and set(z.namelist())==expected and z.testzip() is None,"RAW_FILES")
        for market,endpoint in ENDPOINTS.items():
            name=endpoint+"_"+day+".json";blob=z.read(name)
            require(digest(blob)==file_hashes.get(name),"PANEL_FILE_HASH")
            rows=json.loads(blob)["OutBlock_1"]
            check_rows(rows,day,market)
            for t in rows:
                c=t["ISU_CD"]
                require(c not in source,"RAW_DUPLICATE")
                source[c]=(market,tuple(integer(t[k]) for k in KRX))
    with zipfile.ZipFile(io.BytesIO(session)) as z:
        require(len(set(z.namelist()))==len(z.namelist()) and z.testzip() is None,"SESSION_ZIP")
        m=json.loads(z.read("manifest.json"))
        info=m["session"]
        require(m["asof"]==info["asof"]==day and info["complete"] is True and
                m["price_set"]==digest(raw),"SESSION_BINDING")
        receipt_bytes=z.read(info["download_receipt_sha256"])
        require(digest(receipt_bytes)==info["download_receipt_sha256"],"RECEIPT_HASH")
        r=json.loads(receipt_bytes);data=z.read("session.csv")
        require(r["trdDd"]==day and str(r["active_screen"])=="12001" and r["mktId"]=="ALL"
                and r["sha256"]==info["sha256"]==digest(data),"REGULAR_RECEIPT")
        # New regular-session producer includes observation timestamp. A legacy
        # receipt without it stays unavailable rather than inventing a time.
        saved=instant(r.get("observed_at"))
        require(saved and datetime.combine(datestr(day),time(15,30),KST)<=saved<=when,"RECEIPT_TIME")
        require(r.get("source")=="MDCSTAT01501" and r.get("market")=="ALL","REGULAR_SOURCE")
        seen=set();closes={}
        for v in csv.DictReader(io.StringIO(data.decode("cp949"))):
            if v["시장구분"]=="KONEX":continue
            code=v["종목코드"]
            require(code in source and code not in seen,"SESSION_CODE")
            seen.add(code)
            market=v["시장구분"].split()[0].replace("KOSDAQ글로벌","KOSDAQ")
            values=tuple(integer(v[k]) for k in CSV)
            require(source[code]==(market,values),"SESSION_RAW_MISMATCH")
            if values[3]>0:closes[code]=values[3]
        require(seen==set(source) and r["count"]==len(seen),"SESSION_COVERAGE")
    return closes,{"day":day,"raw_sha256":digest(raw),"regular_sha256":digest(session),
                   "receipt_sha256":digest(receipt_bytes),"rows":len(seen),"observed_at":saved.isoformat()}


def read_panel_manifest(panel_blob, expected_sha):
    require(re.fullmatch("[a-f0-9]{64}",expected_sha or "") and digest(panel_blob)==expected_sha,"PANEL_ARCHIVE_HASH")
    with zipfile.ZipFile(io.BytesIO(panel_blob)) as z:
        require(z.namelist().count("krx_source_manifest.json")==1,"PANEL_MANIFEST")
        manifest=json.loads(z.read("krx_source_manifest.json"))
    sessions=manifest["session_dates"]
    require(isinstance(sessions,list) and len(sessions)==60 and
            sessions==sorted(set(sessions)) and all(datestr(d) for d in sessions)
            and manifest.get("asof",sessions[-1])==sessions[-1],"SESSION_CALENDAR")
    file_hashes={a["file"]:a["sha256"] for a in manifest["files"]}
    require(len(file_hashes)==len(manifest["files"]) and set(file_hashes)==
            {e+"_"+d+".json" for d in sessions for e in ENDPOINTS.values()} and
            all(re.fullmatch("[a-f0-9]{64}",h) for h in file_hashes.values()),"PANEL_COVERAGE")
    with zipfile.ZipFile(io.BytesIO(panel_blob)) as z:
        for name,h in file_hashes.items():
            path="krx_live_attempt/"+name
            require(z.namelist().count(path)==1 and digest(z.read(path))==h,"PANEL_MEMBER_HASH")
    return sessions,file_hashes


def accumulate(freeze_record,panel_blob,pairs,*,expected_panel_sha,observed_at=None,prior=None):
    """pairs: day->(original delta ZIP bytes, certified regular-session ZIP bytes).
    Existing panel supplies ordered trading sessions. No synthetic day or price.
    """
    observed_at=observed_at or datetime.now(timezone.utc).isoformat()
    report=freeze_record["bundle"]["report"]
    require(freeze_record["prospective"] is True and
            digest(encoded(report))==freeze_record["report_sha256"],"PROSPECTIVE_FREEZE_REQUIRED")
    cutoff=instant(report["cutoff"]);frozen=instant(freeze_record["frozen_at"])
    require(cutoff and frozen and cutoff<=frozen<
            datetime.combine(cutoff.astimezone(KST).date(),time(9),KST),"FREEZE_TIME")
    sessions,hashes=read_panel_manifest(panel_blob,expected_panel_sha)
    require(report["asof"] in pairs and report["asof"] in sessions and set(pairs)<=set(sessions),"BASE_OR_CALENDAR")
    wanted={r["code"] for r in report["rows"]}
    closes={code:{} for code in wanted}
    proofs=[]
    for day,(raw,session) in sorted(pairs.items()):
        values,proof=certified_day(day,raw,session,hashes,observed_at=observed_at)
        proofs.append(proof)
        for code in wanted & values.keys():closes[code][day]=values[code]
    evidence={"panel_sha256":digest(panel_blob),"session_proofs":proofs}
    certified={"schema":"catalyst-krx-official-closes-v1","regular_session_certified":True,
               "source_sha256":digest(encoded(evidence)),"observed_at":observed_at,
               "sessions":sessions,"closes":closes}
    ledger=build_ledger(report,certified,prior)
    binding=ledger.setdefault("evidence_batches",{})
    key=certified["source_sha256"]
    require(key not in binding or binding[key]==evidence,"EVIDENCE_CONFLICT")
    binding[key]=evidence
    return ledger


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--freeze",required=True,type=Path)
    p.add_argument("--panel",required=True,type=Path)
    p.add_argument("--panel-sha256",required=True,help="Existing independently verified archive SHA-256")
    p.add_argument("--pairs",required=True,type=Path,help="Private JSON map day to [raw ZIP path, regular ZIP path]")
    p.add_argument("--prior",type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    pairs={d:tuple(Path(x).read_bytes() for x in names) for d,names in json.loads(a.pairs.read_bytes()).items()}
    result=accumulate(json.loads(a.freeze.read_bytes()),a.panel.read_bytes(),pairs,
                      expected_panel_sha=a.panel_sha256,prior=json.loads(a.prior.read_bytes()) if a.prior else None)
    with a.output.open("xb") as f:f.write(encoded(result)+b"\n")
    print("CERTIFIED_OUTCOME_RECORDS",len(result["results"]),"NO_SEND")

if __name__=="__main__":main()
