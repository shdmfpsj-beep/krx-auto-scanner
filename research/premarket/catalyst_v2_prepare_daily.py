"""Private no-send entrypoint. Run only on authorized persistent storage.
Uses existing GitHub read-only artifact access and existing SWING archive.
No workflow registration/schedule, Slack or Telegram call.
"""
import argparse
import os
from datetime import datetime,timezone
from pathlib import Path
from global_catalyst_v2 import KST,digest,encoded,require
from catalyst_v2_source_intake import prepare_from_existing
from catalyst_v2_day import PrivateDay,freeze,frozen


def prepare_once(root,archive,asof,trade_day,*,build=prepare_from_existing,clock=lambda:datetime.now(timezone.utc)):
    now=clock()
    require(now.tzinfo is not None and now.astimezone(KST).strftime("%Y%m%d")==trade_day,"NOT_CURRENT_TRADE_DATE")
    day=PrivateDay(root,trade_day)
    if day.read("freeze") is None:
        # No injected earlier generation timestamp: the builder clocks after
        # artifact retrieval. Freeze records the actual completion time again.
        bundle=build(archive,asof,trade_day)
        record=freeze(day,bundle,now=clock())
    else:
        record,_,_=frozen(day)
        require(record["bundle"]["report"]["asof"]==asof,"ASOF_MISMATCH")
    report=record["bundle"]["report"]
    target=day.root/("catalyst_v2_"+asof+".json")
    content=encoded(report)+b"\n"
    if target.exists():
        require(target.read_bytes()==content,"REPORT_FILE_CONFLICT")
    else:
        try:
            fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"wb") as f:f.write(content);f.flush();os.fsync(f.fileno())
        except FileExistsError:
            require(target.read_bytes()==content,"REPORT_FILE_CONFLICT")
    return {"trade_date":trade_day,"asof":asof,"report_sha256":record["report_sha256"],
            "file_sha256":digest(content),"prospective":record["prospective"],
            "screened_count":report["screened_count"],"deep_count":report["deep_count"],"no_send":True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--asof",required=True)
    p.add_argument("--trade-day",required=True)
    p.add_argument("--private-root",required=True,type=Path)
    a=p.parse_args()
    import json
    print(json.dumps(prepare_once(a.private_root,a.archive,a.asof,a.trade_day),ensure_ascii=False))

if __name__=="__main__":main()
