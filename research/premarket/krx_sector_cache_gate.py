"""Use only an already verified sector export handoff; a manifest alone is not attestation.

Input manifest: {asof, source:"KRX Data Marketplace 12025", markets:
  {KOSPI:{asof,file,sha256}, KOSDAQ:{asof,file,sha256}}}.
Keep CSV files beside their manifest; do not store login credentials or signed-in browser state.
Choose WORK/shared/library artifacts first; only input that matches both markets earns reuse.
If missing, continue technical/financial work and leave the sector score uncalculated.
This is not an automated browser login, downloader, or schedule.
"""
import argparse, csv, hashlib, io, json, re, zipfile
from pathlib import Path

MARKETS = {"KOSPI": "stk", "KOSDAQ": "ksq"}
SCREEN = "KRX Data Marketplace 12025"

def digest(b):
    return hashlib.sha256(b).hexdigest()

def validate(day, archive, archive_hash, manifest_path):
    if not re.fullmatch(r"[0-9]{8}", day):
        raise ValueError("INVALID_DATE")
    root = Path(manifest_path).parent
    with open(archive, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != archive_hash:
            raise ValueError("PRICE_ARCHIVE_HASH_MISMATCH")
    if not Path(manifest_path).is_file():
        return dict(asof=day, status="SECTOR_PENDING", sector_score=None,
                    reason="NO_SHARED_EXACT_DATE_EXPORT", browser_opened=False)
    manifest = json.loads(Path(manifest_path).read_text())
    if (manifest.get("asof") != day or manifest.get("source") != SCREEN
            or set(manifest.get("markets", {})) != set(MARKETS)):
        raise ValueError("SECTOR_SOURCE_OR_DATE_MISMATCH")
    result = {}
    def number(s):
        return int(s.replace(",", ""))
    with zipfile.ZipFile(archive) as z:
        for market, tag in MARKETS.items():
            item = manifest["markets"][market]
            if Path(item["file"]).name != item["file"]:
                raise ValueError("INVALID_SECTOR_FILENAME")
            b = (root / item["file"]).read_bytes()
            if digest(b) != item["sha256"] or item.get("asof") != day:
                raise ValueError("SECTOR_FILE_HASH_OR_DATE_MISMATCH")
            sector = list(csv.DictReader(io.StringIO(b.decode("cp949"))))
            path = f"krx_source/{tag}_bydd_trd_{day}"
            meta = json.loads(z.read(path + ".meta.json"))
            price = z.read(path + ".json")
            if meta["asof"] != day or meta["sha256"] != digest(price):
                raise ValueError("PRICE_HASH_OR_DATE_MISMATCH")
            raw = json.loads(price)["OutBlock_1"]
            px = {x["ISU_CD"]: number(x["TDD_CLSPRC"]) for x in raw
                  if x["BAS_DD"] == day and x["MKT_NM"] == market}
            memberships = {x["종목코드"]: x for x in sector}
            if not (len(px) == len(raw) == len(memberships) == len(sector) == meta["rows"]
                    and px and px.keys() == memberships.keys()):
                raise ValueError("SECTOR_PRICE_UNIVERSE_MISMATCH")
            if any(x["시장구분"] != market or not x["업종명"].strip()
                   or number(x["종가"]) != px[code] for code, x in memberships.items()):
                raise ValueError("SECTOR_PRICE_ROW_MISMATCH")
            result[market] = dict(rows=len(px), sector_sha256=digest(b), price_sha256=digest(price))
    return dict(asof=day, status="EXACT_DATE_INPUT_MATCHED", declared_source=SCREEN,
                markets=result, sector_score=None, trade_approved=False, browser_opened=False)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("date", "price-zip", "price-sha", "sector-manifest"):
        p.add_argument("--" + k, required=True)
    a = p.parse_args()
    print(json.dumps(validate(a.date, a.price_zip, a.price_sha, a.sector_manifest),
                     ensure_ascii=False, indent=2))
