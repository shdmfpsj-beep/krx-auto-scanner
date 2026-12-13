"""Read-only DOTS contract probe. Pass a pinned WORK work_krx_evidence.py.
Fixtures are synthetic and must never be used as reviewed inputs or certificates.
"""
from datetime import datetime
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def probe(path):
    spec = spec_from_file_location("work_evidence_pinned", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    asof = "20261211"
    cutoff = datetime.fromisoformat("2026-12-14T15:30:00+09:00")
    raw = {"000001": ("KOSPI", 100), "000002": ("KOSDAQ", 200)}
    pin = "e" * 64
    manifest = {"asof": asof, "price_set": pin}
    documents = {
        "session": {"basis": "KRX_REGULAR_CLOSE",
                    "rows": {c: {"market": market, "close": close}
                             for c, (market, close) in raw.items()}},
        "rights": {"basis": "KRX_EFFECTIVE_CORPORATE_ACTIONS",
                   "rows": {c: {"market": market, "status": "NO_EVENT"}
                            for c, (market, _) in raw.items()}},
    }
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, doc in documents.items():
            payload = json.dumps(doc | {"asof": asof, "kind": name}).encode()
            (folder / (name + ".json")).write_bytes(payload)
            manifest[name] = {
                "asof": asof, "market_scope": ["KOSPI", "KOSDAQ"], "complete": True,
                "url": "https://data.krx.co.kr/synthetic-not-evidence",
                "observed_at": "2026-12-12T09:00:00+09:00",
                "sha256": sha256(payload).hexdigest(),
            }
        (folder / "manifest.json").write_text(json.dumps(manifest))
        matched = module.market_documents(folder, asof, pin, raw, cutoff)
        wrong_close = module.market_documents(folder, asof, pin, raw | {"000001": ("KOSPI", 101)}, cutoff)
    business = dict(code="000001", industry="synthetic", major_products=["test"],
                    source="KIND_OFFICIAL_PRIMARY_BUSINESS", asof=asof,
                    url="https://kind.krx.co.kr/synthetic-not-evidence",
                    document_sha256="0" * 64, business_match=True)
    return {
        "synthetic_only": True,
        "session_true_without_ohl": matched["session"] is True,
        "rights_true_without_effective_interval": matched["rights"] is True and not matched["unresolved"],
        "wrong_close_rejected": wrong_close["session"] is False,
        "business_match_without_document_bytes": module.business_match("000001", business, "synthetic", asof),
    }


if __name__ == "__main__":
    print(json.dumps(probe(Path(sys.argv[1])), indent=2))
