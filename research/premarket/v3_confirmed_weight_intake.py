"""Inputs-only adapter for confirmed ULTIMATE V3 weights; no scoring.

python v3_confirmed_weight_intake.py ISSUER_EVIDENCE.json ASOF RAW_ID RAW_SHA256
Optional: --reviewed-sector DOTS_DAILY_OFFICIAL_SECTOR.json
Stdout is a staging payload, not a ranking or an authorization. Do not feed it
to the legacy WORK classifier. The future scorer must pass require_weights().
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path

WEIGHTS = {"structure": 35, "growth": 25, "profitability": 20,
           "sector": 15, "turnover_relative_strength": 5}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def require_weights(weights):
    require(weights == WEIGHTS and all(type(x) is int for x in weights.values()),
            "legacy or incompatible score weights; no conversion is allowed")


def rows_by_code(document):
    out = {}
    for row in document["rows"]:
        code = row["code"]
        require(re.fullmatch(r"[0-9A-Z]{6}", code) and code not in out,
                "invalid or duplicate code")
        out[code] = row
    return out


def prepare(issuer, asof, artifact, pin, sector=None):
    require(re.fullmatch(r"[0-9]{8}", asof), "invalid date")
    date(int(asof[:4]), int(asof[4:6]), int(asof[6:]))
    require(type(artifact) is int and artifact > 0 and re.fullmatch(r"[a-f0-9]{64}", pin),
            "invalid expected source")
    def scoped(doc):
        require((doc["asof"], doc["source_artifact"], doc["source_sha256"])
                == (asof, artifact, pin) and doc["trade_approved"] is False
                and doc["delivery_authorized"] is False, "wrong date, source or authorization")
    scoped(issuer)
    source = rows_by_code(issuer)
    reviewed = {}
    if sector is not None:
        scoped(sector)
        require(sector["schema"] == "DOTS_DAILY_OFFICIAL_SECTOR_V1", "wrong sector schema")
        reviewed = rows_by_code(sector)
        for code, row in reviewed.items():
            i = source.get(code, {})
            require(row.get("official") is True and type(row.get("sector_evidence")) is bool
                    and isinstance(row.get("source_url"), str) and row["source_url"].startswith("https://")
                    and isinstance(row.get("basis"), str) and row["basis"].strip()
                    and i.get("peer") == "VERIFIED_DATED_ROSTER", "unverified sector row")
            if row["sector_evidence"]:
                require(i.get("verified") is True and i.get("leading") is True,
                        "no verified leading operating segment")
    output = []
    for code, i in sorted(source.items()):
        s = reviewed.get(code)
        output.append(dict(code=code, business=i.get("business"),
                           filing=i.get("filing"), prior_filing=i.get("prior_filing"),
                           industry=i.get("industry"), peer_coverage=i.get("peer"),
                           business_relationship_verified=i.get("verified") is True,
                           sector_input={k: s[k] for k in ("code", "official", "source_url", "basis",
                                                         "sector_evidence")} if s is not None else None))
    return dict(schema="ULTIMATE_V3_CONFIRMED_WEIGHT_INPUTS_V1", asof=asof,
                source_artifact=artifact, source_sha256=pin, expected_weights=dict(WEIGHTS),
                score_applied=False, ranking_ready=False, trade_approved=False,
                delivery_authorized=False, rows=output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("issuer", type=Path)
    p.add_argument("asof")
    p.add_argument("artifact", type=int)
    p.add_argument("pin")
    p.add_argument("--reviewed-sector", type=Path)
    a = p.parse_args()
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(prepare(read(a.issuer), a.asof, a.artifact, a.pin,
                             read(a.reviewed_sector) if a.reviewed_sector else None),
                     ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
