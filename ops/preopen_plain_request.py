"""Offline plain-text presentation of an immutable V1/V2 collaboration request.

No Slack/Telegram/ledger network operations; response collectors and their
existing identity, signature, link, source and duplicate rules are unchanged.
"""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re

from preopen_slack_wire import (
    canonical, checked_request, _footer, _unescape_slack, _unique, _bad_constant,
)

MAX_CHARS = 4800
CODE = re.compile(r"[0-9]{6}")
SHA = re.compile(r"[0-9a-f]{64}")
PACKET = re.compile(r"[A-Za-z0-9_-]{1,100}")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _day(value):
    _require(isinstance(value, str) and bool(re.fullmatch(r"[0-9]{8}", value)), "ASOF")
    datetime.strptime(value, "%Y%m%d")
    return value


def _instant(value):
    _require(isinstance(value, str), "TIME")
    dt = datetime.fromisoformat(value)
    _require(dt.utcoffset() is not None, "TIME_ZONE")
    return _field(value)


def _field(value):
    if value is None:
        return "미확인"
    _require(isinstance(value, str) and bool(value.strip())
             and all(c.isprintable() for c in value)
             and not any(c in value for c in "|={}<>\x5c"), "UNSAFE_PLAIN_FIELD")
    return value


def _number(value):
    if value is None:
        return "미확인"
    _require(type(value) in (int, float) and math.isfinite(value), "NUMBER")
    return str(value)


def _flag(value):
    _require(type(value) is bool or value is None, "FLAG")
    return "Y" if value is True else "N" if value is False else "미확인"


def _candidate_rows(rows, limit):
    _require(isinstance(rows, list) and len(rows) <= limit, "CANDIDATES")
    codes = [r["code"] for r in rows]
    _require(len(codes) == len(set(codes))
             and all(isinstance(c, str) and CODE.fullmatch(c) for c in codes), "CODES")
    return codes


def _formal(p):
    _require("asof" in p and "formal_count" in p and "expiry" in p, "V1_CONTEXT")
    day = _day(p["asof"])
    exp = _instant(p["expiry"])
    ident = p["packet_id"]
    _require(isinstance(ident, str) and re.fullmatch(day+r"-[0-9a-f]{16}", ident), "PACKET_ID")
    _candidate_rows(p["candidates"], 10)
    n = p["formal_count"]
    _require(type(n) is int and 0 <= n <= 5 and
             all(type(r["selected"]) is bool for r in p["candidates"])
             and n == sum(r["selected"] for r in p["candidates"]), "FORMAL_COUNT")
    return day, exp, n


def _row(r):
    t = r["targets"]
    _require(t is None or (isinstance(t, list) and len(t) <= 2), "TARGETS")
    targets = []
    for i in range(2):
        target = (t or [])[i] if i < len(t or []) else None
        _require(target is None or isinstance(target, dict), "TARGET")
        target = target or {}
        targets.append("/".join(_number(target.get(k))
                                for k in ("price", "upside_pct", "reward_risk")))
    parts = r["parts"]
    _require(parts is None or isinstance(parts, list), "PARTS")
    part_text = "미확인" if parts is None else ",".join(_number(x) for x in parts)
    return " | ".join((
        r["code"], _field(r["name"]),
        f"구간:{_number(r['low'])}~{_number(r['high'])}",
        f"손절:{_number(r['stop'])}",
        f"R1:{targets[0]}", f"R2:{targets[1]}",
        f"실전:{_flag(r['selected'])}", f"진입확정:{_flag(r['confirmed_entry'])}",
        f"상태:{_field(r['state'])}", f"위험%:{_number(r['risk_pct'])}",
        f"순위:{_number(r['technical_rank'])}", f"총점:{_number(r['total'])}",
        f"배점:{part_text}",
    ))


def build_plain_request(req, *, swing_req=None, source_swing_req=None, mode="TEST", reply_minutes=20):
    """Return deterministic text, never a new decision or a modified request.

    V2 must be bound to the original V1 request for the actual trade date and
    official formal count: V2 only carries a subset and cannot infer CASH.
    """
    _require(mode in ("TEST", "LIVE") and type(reply_minutes) is int
             and 1 <= reply_minutes <= 20, "MODE_OR_DEADLINE")
    checked_request(req)
    p = req["payload"]
    v2 = p.get("schema") == "catalyst-v2-review-request"
    if v2:
        _require(swing_req is not None, "V1_REQUIRED")
        checked_request(swing_req)
        swing = swing_req["payload"]
        day, exp, n = _formal(swing)
        ident = p["request_id"]
        _require(isinstance(ident, str) and PACKET.fullmatch(ident)
                 and not (mode=="LIVE" and ident.startswith("TEST-")), "REQUEST_ID")
        _require(p["swing_packet_id"] == swing["packet_id"]
                 and isinstance(p["source_review_sha256"], str)
                 and SHA.fullmatch(p["source_review_sha256"]),
                 "V2_SWING_BINDING")
        source_id = day+"-"+p["source_review_sha256"][:16]
        if swing["packet_id"] != source_id:
            # Historical TEST IDs can be isolated aliases, never live aliases.
            _require(mode == "TEST" and source_swing_req is not None, "TEST_SOURCE_REQUIRED")
            checked_request(source_swing_req)
            source = source_swing_req["payload"]
            _formal(source)
            _require(source["packet_id"] == source_id and
                     canonical(dict(swing, packet_id=source_id)) == canonical(source), "TEST_SOURCE_BINDING")
        else:
            _require(source_swing_req is None, "UNEXPECTED_SOURCE_REQUEST")
        codes = _candidate_rows(p["candidates"], 5)
        _require(p["codes"] == sorted(codes), "V2_CODE_BINDING")
        originals = {r["code"]: r for r in swing["candidates"]}
        _require(all(r["code"] in originals and canonical(r) == canonical(originals[r["code"]])
                     for r in p["candidates"]), "V2_ROW_BINDING")
    else:
        _require(swing_req is None and source_swing_req is None and "schema" not in p, "V1_REQUEST")
        day, exp, n = _formal(p)
        ident = p["packet_id"]
        codes = _candidate_rows(p["candidates"], 10)
    lines = [
        f"강현AI {mode} / {'V2' if v2 else 'V1'}",
        "기존 스레드 회신 1회 / "+str(reply_minutes)+"분 이내",
        "packet_id: "+ident,
        "fingerprint: "+req["fingerprint"],
        "기준 거래일: "+day,
        "실전 선정: "+str(n)+"종목 / "+("CASH" if n == 0 else "기존 선정 유지"),
        "매수 유효기간: "+exp,
        "원본 요청 SHA-256: "+_hash(canonical(req)),
    ]
    if v2:
        lines.extend(("SWING 검증 ID: "+p["swing_packet_id"],
                      "SWING fingerprint: "+swing_req["fingerprint"],
                      "source_cutoff: "+_instant(p["cutoff"]),
                      "원본 review SHA-256: "+p["source_review_sha256"]))
        sources = p["background_status"]
        _require(isinstance(sources, list), "SOURCE_STATUS")
        kinds = [_field(s["kind"]) for s in sources]
        _require(len(set(kinds)) == len(kinds), "SOURCE_DUPLICATE")
        lines.append("장전 자료: "+"; ".join(
            _field(s["kind"])+":"+_field(s["status"])+"/"+
            (_instant(s["observed_at"]) if s["observed_at"] is not None else "미확인")
            for s in sources))
    lines.append("코드·종목 / R1·R2=가격/여력%/손익비 / 원 단위")
    lines.extend(_row(r) for r in p["candidates"])
    if not codes:
        lines.append("대상 0종목: 새 협업 요청 발송 금지; 기존 CASH 처리")
    lines.extend((
        "GPT: 산술·상태(및 글로벌·뉴욕) / Muse: 차트·손익비 / Pickle: 뉴스·공시·기업연관",
        "원문·시각 및 차트 확인 없이 검증 주장 금지. 선정·가격·매매 변경 금지.",
        "회신: 기존 JSON 규격 그대로, packet_id/fingerprint/role/trigger/rows, 종목당 1행.",
        "실제 무인 실행만 AUTO, 나머지 MANUAL/UNKNOWN. 수정·중복 회신 금지.",
    ))
    if v2:
        lines.append("V2: source_cutoff 동일; tag/finding/source/published_at/available_at/valid_until/priced_in 유지; 출처·시점 미증빙은 UNKNOWN.")
    else:
        lines.append("V1: code/finding/status/evidence/source 유지; 미증빙 UNVERIFIED.")
    text = "\n".join(lines)
    _require(len(text) <= MAX_CHARS, "PLAIN_LENGTH")
    return text


def verify_plain_root(root, req, *, channel_id, thread_ts, gpt_app,
                      attribution_member, swing_req=None, source_swing_req=None, mode="TEST", reply_minutes=20):
    """Validate actual root exactly, using persisted original, not parsed prices.

    This reuses the established connector footer/Slack escaping helpers only;
    it never changes reply signatures or source links.
    """
    _require(root.get("channel") == channel_id and root.get("ts") == thread_ts
             and root.get("thread_ts") in (None, "", thread_ts)
             and root.get("app_id") == gpt_app and not root.get("edited"), "ROOT_IDENTITY")
    expected = build_plain_request(req, swing_req=swing_req, source_swing_req=source_swing_req, mode=mode, reply_minutes=reply_minutes)
    observed = _unescape_slack(root["text"])
    _require(observed in (expected, expected+"\n"+_footer(attribution_member),
                          expected+"\n\n"+_footer(attribution_member)), "PLAIN_ROOT_MISMATCH")
    return True


def build_bundle(req, *, swing_req=None, source_swing_req=None, mode="TEST", reply_minutes=20):
    text = build_plain_request(req, swing_req=swing_req, source_swing_req=source_swing_req, mode=mode, reply_minutes=reply_minutes)
    original = canonical(req)
    swing = canonical(swing_req) if swing_req is not None else None
    source = canonical(source_swing_req) if source_swing_req is not None else None
    manifest = {"mode": mode, "reply_minutes": reply_minutes, "fingerprint": req["fingerprint"],
                "original_request_sha256": _hash(original), "plain_sha256": _hash(text),
                "swing_request_sha256": _hash(swing) if swing is not None else None,
                "source_swing_request_sha256": _hash(source) if source is not None else None}
    return {"original_request.json": original, "request.txt": text,
            **({"swing_request.json": swing} if swing is not None else {}),
            **({"source_swing_request.json": source} if source is not None else {}),
            "manifest.json": canonical(manifest)}


def verify_bundle(files):
    """Reject changed private originals, manifests, or displayed fields."""
    def parse(name):
        raw = files[name]
        obj = json.loads(raw, object_pairs_hook=_unique, parse_constant=_bad_constant)
        _require(raw == canonical(obj), "NONCANONICAL_PRIVATE_JSON")
        return obj
    m = parse("manifest.json")
    req = parse("original_request.json")
    swing = parse("swing_request.json") if "swing_request.json" in files else None
    source = parse("source_swing_request.json") if "source_swing_request.json" in files else None
    expected = build_bundle(req, swing_req=swing, source_swing_req=source, mode=m["mode"], reply_minutes=m["reply_minutes"])
    _require(files == expected, "PRIVATE_BUNDLE_MISMATCH")
    return req, swing, source


def write_private_bundle(out, req, *, swing_req=None, source_swing_req=None, mode="TEST", reply_minutes=20):
    """Exclusive new local directory; caller retains existing private storage policy."""
    bundle = build_bundle(req, swing_req=swing_req, source_swing_req=source_swing_req, mode=mode, reply_minutes=reply_minutes)
    out = Path(out)
    out.mkdir(mode=0o700)  # No overwrite; no changes to existing directories or ledgers.
    for name, value in bundle.items():
        p = out / name
        with p.open("x", encoding="utf-8") as f:
            p.chmod(0o600)
            f.write(value)
    verify_bundle({name: (out/name).read_text(encoding="utf-8") for name in bundle})
    return out


def main():
    ap = argparse.ArgumentParser(description="Offline V1/V2 plain request preview; NEVER sends.")
    ap.add_argument("request", type=Path)
    ap.add_argument("private_output", type=Path)
    ap.add_argument("--swing-request", type=Path)
    ap.add_argument("--source-swing-request", type=Path)
    args = ap.parse_args()
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique, parse_constant=_bad_constant)
    write_private_bundle(args.private_output, read(args.request),
                         swing_req=read(args.swing_request) if args.swing_request else None,
                         source_swing_req=read(args.source_swing_request) if args.source_swing_request else None)
    print("PLAIN_PRIVATE_BUNDLE_OK")


if __name__ == "__main__":
    main()
