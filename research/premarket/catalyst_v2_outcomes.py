"""Separate read-only outcome accumulation; no impact on live ranking."""
import argparse
import json
import re
from pathlib import Path
from global_catalyst_v2 import performance, require, encoded, instant

def build_ledger(report, certified, prior=None):
    require(certified.get("schema")=="catalyst-krx-official-closes-v1"
            and certified.get("regular_session_certified") is True
            and re.fullmatch(r"[0-9a-f]{64}", certified.get("source_sha256",""))
            and instant(certified.get("observed_at")) is not None,
            "CERTIFIED_KRX_INPUT_REQUIRED")
    result=performance(report, certified["closes"], certified["sessions"],
                       observed_at=certified["observed_at"], prior=prior)
    # Each append carries the input archive's attested digest, never overwrites it.
    sources=result.setdefault("source_archives", [])
    if certified["source_sha256"] not in sources:
        sources.append(certified["source_sha256"])
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report", required=True, type=Path)
    p.add_argument("--certified-closes", required=True, type=Path)
    p.add_argument("--prior", type=Path)
    p.add_argument("--output", required=True, type=Path)
    a=p.parse_args()
    def read(path):return json.loads(path.read_text(encoding="utf-8")) if path else None
    result=build_ledger(read(a.report),read(a.certified_closes),read(a.prior))
    with a.output.open("xb") as f:f.write(encoded(result)+b"\n")
    print("OUTCOMES",len(result["results"]),"NO_SEND")
if __name__=="__main__":main()
