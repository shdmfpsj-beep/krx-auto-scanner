"""Stage an existing V3 sector result for the unmodified daily_v2 loader.

Usage: python stage_v3_sector.py --handoff HANDOFF.json --asof YYYYMMDD
       --source-artifact ID --source-sha256 SHA256 --out NEW_DIRECTORY
       [--reviewed-overlay EXISTING_REVIEWED_SECTOR.json]

Use only trusted, already verified local inputs. The optional overlay is the
existing loader format with explicit reviewed decisions, not a business-note
file. Keep the context JSON for display only. Copy only the sector overlay
into the intended checkout after review. This script neither computes points
nor creates a certification, price, order, or outbound message.
"""
import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit


def require(ok, message):
    if not ok:
        raise ValueError(message)


def nonempty(x):
    return isinstance(x, str) and bool(x.strip())


def https_url(x):
    if not nonempty(x):
        return False
    u = urlsplit(x)
    return u.scheme == "https" and bool(u.hostname) and u.username is None and u.password is None


def index_rows(rows):
    out = {}
    for row in rows:
        code = row.get("code")
        require(isinstance(code, str) and re.fullmatch(r"[0-9A-Z]{6}", code)
                and code not in out, "duplicate or invalid code")
        out[code] = row
    return out


def stage(handoff, asof, artifact, pin, reviewed=None):
    require(re.fullmatch(r"[0-9]{8}", asof), "invalid date")
    datetime.strptime(asof, "%Y%m%d")
    require(type(artifact) is int and artifact > 0 and re.fullmatch(r"[a-f0-9]{64}", pin),
            "invalid raw artifact identity")
    require(handoff["schema"] == "DOTS_V3_SESSION_SECTOR_HANDOFF_V1"
            and (handoff["asof"], handoff["source_sha256"]) == (asof, pin)
            and handoff["trade_approved"] is False and handoff["delivery_authorized"] is False
            and re.fullmatch(r"[a-f0-9]{64}", handoff["session_receipt_sha256"]),
            "handoff date, source or scope mismatch")
    observations = index_rows(handoff["rows"])
    meta = dict(asof=asof, source_artifact=artifact, source_sha256=pin,
                trade_approved=False, delivery_authorized=False)
    inputs = {}
    if reviewed is not None:
        require(reviewed["schema"] == "DOTS_DAILY_OFFICIAL_SECTOR_V1"
                and all(reviewed.get(k) == v for k, v in meta.items())
                and type(reviewed.get("source_artifact")) is int
                and reviewed["trade_approved"] is False and reviewed["delivery_authorized"] is False,
                "reviewed overlay date, source or scope mismatch")
        for code, row in index_rows(reviewed["rows"]).items():
            peer = observations.get(code, {})
            require(row.get("official") is True and https_url(row.get("source_url"))
                    and nonempty(row.get("basis")) and type(row.get("sector_evidence")) is bool
                    and peer.get("peer_coverage") == "VERIFIED_DATED_ROSTER",
                    f"unverified sector row: {code}")
            if row["sector_evidence"]:
                require(peer.get("multi_window_leading") is True
                        and peer.get("business_relationship_verified") is True,
                        f"unverified leadership or business relationship: {code}")
            inputs[code] = {k: row[k] for k in ("code", "official", "source_url", "basis", "sector_evidence")}
    context = []
    for code, row in sorted(observations.items()):
        context.append(dict(
            code=code, krx_industry=row.get("krx_industry"),
            peer_coverage=row.get("peer_coverage"),
            multi_window_leading=row.get("multi_window_leading"),
            five_day_only=row.get("five_day_only"),
            business_description=row.get("business_description"),
            prior_filing_link=row.get("prior_filing_link"),
            business_relationship_verified=row.get("business_relationship_verified") is True,
            ranking_input_present=code in inputs))
    return (
        dict(meta, schema="DOTS_DAILY_OFFICIAL_SECTOR_V1",
             status="REVIEWED_ROWS_AVAILABLE" if inputs else "NO_REVIEWED_SCORE_INPUTS",
             rows=[inputs[c] for c in sorted(inputs)]),
        dict(meta, schema="DOTS_V3_SECTOR_CONTEXT_V1", display_only=True,
             business_note_count=sum(nonempty(r["business_description"]) for r in context),
             verified_peer_count=sum(r["peer_coverage"] == "VERIFIED_DATED_ROSTER" for r in context),
             multi_window_leading_count=sum(r["multi_window_leading"] is True for r in context),
             reviewed_score_input_count=len(inputs), rows=context),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--handoff", type=Path, required=True)
    p.add_argument("--asof", required=True)
    p.add_argument("--source-artifact", type=int, required=True)
    p.add_argument("--source-sha256", required=True)
    p.add_argument("--reviewed-overlay", type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()

    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))

    overlay, context = stage(read(a.handoff), a.asof, a.source_artifact, a.source_sha256,
                             read(a.reviewed_overlay) if a.reviewed_overlay else None)
    a.out.mkdir()  # Never overwrite an existing operating directory.
    for stem, result in (("dots_official_sector", overlay), ("dots_v3_sector_context", context)):
        (a.out / f"{stem}_{a.asof}.json").write_text(
            json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
            encoding="utf-8")
    print({k: context[k] for k in ("business_note_count", "verified_peer_count",
                                   "multi_window_leading_count", "reviewed_score_input_count")})


if __name__ == "__main__":
    main()
