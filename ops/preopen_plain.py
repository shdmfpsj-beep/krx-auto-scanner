"""Offline only. Pair with DOTS preopen_slack_wire at 63ae397."""
from datetime import datetime
from decimal import Decimal
import math
import re
from zoneinfo import ZoneInfo
from preopen_slack_wire import checked_request, adapt_replies, _footer, _unescape_slack

KST = ZoneInfo("Asia/Seoul")


def limit(stamp, v2):
    """Keep the original 20 minute ceiling and reserve time for downstream work."""
    start = Decimal(stamp)
    date = datetime.fromtimestamp(int(start), KST)
    end = date.replace(hour=8, minute=54 if v2 else 51, second=0, microsecond=0)
    if date.hour != 8 or date.minute < 35 or start >= int(end.timestamp()):
        raise ValueError("OUTSIDE_REVIEW_WINDOW")
    return min(start + 1200, Decimal(int(end.timestamp())).quantize(Decimal("0.000001")))


def token(s):
    if not isinstance(s, str) or not re.fullmatch(r"[\w가-힣.:+()-]{1,100}", s):
        raise ValueError("INVALID_TOKEN")
    return s


def price(x):
    if x is None:
        return "-"
    if type(x) not in (int, float) or not math.isfinite(x) or x <= 0:
        raise ValueError("INVALID_PRICE")
    return str(x)


def plain(req):
    p = checked_request(req)["payload"]
    v2 = p.get("schema") == "catalyst-v2-review-request"
    rows = p["candidates"]
    codes = [x["code"] for x in rows]
    if (not 1 <= len(rows) <= (5 if v2 else 10) or len(set(codes)) != len(rows)
            or any(not re.fullmatch("[0-9]{6}", c) for c in codes)):
        raise ValueError("INVALID_CODES")
    ident = token(p["request_id" if v2 else "packet_id"])
    lines = ["강현AI PRO " + ("V2" if v2 else "V1"),
             "packet_id=" + ident, "fingerprint=" + req["fingerprint"]]
    if v2:
        if sorted(codes) != sorted(p["codes"]):
            raise ValueError("CODE_MISMATCH")
        lines += ["source_cutoff=" + token(p["cutoff"]),
                  "swing_packet_id=" + token(p["swing_packet_id"]),
                  "배경 " + " ".join(token(s["kind"])+"="+token(s["status"])
                                    for s in p["background_status"])]
        fields = "tag finding source published_at available_at valid_until priced_in"
    else:
        lines += ["기준일 " + token(p["asof"]) + " 실전 " + str(int(p["formal_count"]))
                  + (" CASH" if p["formal_count"] == 0 else "")]
        fields = "finding status evidence source"
    lines.append("코드 종목 구간 손절 R1 R2 선정 진입확정")
    for x in rows:
        name = " ".join(token(w) for w in x["name"].split())
        flags = [x["selected"], x["confirmed_entry"]]
        if not name or any(type(f) is not bool for f in flags):
            raise ValueError("ROW")
        targets = [price(t["price"]) for t in (x["targets"] or [])[:2]]
        lines.append(" ".join([x["code"], name, price(x["low"])+"~"+price(x["high"]),
                               price(x["stop"]), *(targets+["-", "-"])[:2],
                               *["Y" if f else "N" for f in flags]]))
    lines += ["GPT Muse Pickle 각각 스레드 JSON 1회. 실제 무인만 AUTO. 미확인 근거 제외.",
              "role packet_id fingerprint trigger " + ("source_cutoff " if v2 else "")
              + "rows: code " + fields,
              r"URL 문자열의 : / . 각각 \u003a \u002f \u002e 사용"]
    text = "\n".join(lines)
    if len(text.encode("utf-16-le")) > 3000:
        raise ValueError("OVERSIZE")
    return text


def authenticated(messages, req, *, channel_id, thread_ts, gpt_app, attribution_member):
    roots = [m for m in messages if m["ts"] == thread_ts]
    if len(roots) != 1 or len({m["ts"] for m in messages}) != len(messages):
        raise ValueError("THREAD")
    root = roots[0]
    if (root.get("channel") != channel_id or root.get("app_id") != gpt_app
            or root.get("edited") is not None or (root.get("thread_ts") != thread_ts and
            not (len(messages) == 1 and not root.get("thread_ts")))):
        raise ValueError("ROOT_IDENTITY")
    text = _unescape_slack(root["text"])
    footer = _footer(attribution_member)
    if text.endswith(footer):
        text = text[:-len(footer)].rstrip()
    if text != plain(req):
        raise ValueError("ROOT_CHANGED")
    return adapt_replies(messages, channel_id=channel_id, thread_ts=thread_ts,
                         gpt_app=gpt_app, attribution_member=attribution_member)
