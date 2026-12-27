"""Strict, no-network pre-open reply contract and diagnostic adapter.

The immutable request, existing collectors, cutoff and sender identities do
not change. The added header disambiguates the reply ID and prevents Slack
from treating source URLs as formatting. Diagnostics never repair a reply.
"""
from decimal import Decimal
import json
from preopen_slack_wire import build_post, checked_request, adapt_replies, canonical
from swing_crosscheck_collect import parse_reply, collect, _ts

ROLES = ("GPT", "Muse", "Pickle")


def build_strict_post(req, *, mode="TEST", reply_minutes=20):
    checked_request(req)
    if mode not in ("TEST", "LIVE") or not 1 <= reply_minutes <= 20:
        raise ValueError("INVALID_POST_MODE")
    p = req["payload"]
    v2 = p.get("schema") == "catalyst-v2-review-request"
    ident = p["request_id"] if v2 else p["packet_id"]
    codes = p["codes"] if v2 else [r["code"] for r in p["candidates"]]
    if not codes or len(codes) != len(set(codes)):
        raise ValueError("INVALID_CODES")
    # No opening brace in header: the following canonical request is the
    # first JSON object, as required by the existing verified-root parser.
    lines = [
        "강현AI "+mode+" / "+("V2" if v2 else "V1"),
        "GPT, Muse, Pickle: reply independently once in THIS thread within "+str(reply_minutes)+" minutes.",
        "EXACT response packet_id = "+ident,
        "EXACT response fingerprint = "+req["fingerprint"],
        "EXACT rows codes (one each) = "+", ".join(codes),
        "Do not use the title, thread timestamp, or swing_packet_id as packet_id.",
        "Return one raw JSON object only. No Markdown, code fences, backticks, extra characters or message edits.",
        r"For source URL strings, escape colon as \u003a and each slash as \u002f in the RAW JSON text; this avoids literal URL link detection. JSON decodes the same URL.",
        "If you cannot verify a source, leave it empty/null and use UNVERIFIED or UNKNOWN; never fabricate evidence.",
        "trigger=AUTO only for actually unattended execution; otherwise MANUAL or UNKNOWN.",
        "Advisory only. No orders, changes to scoring, or new buy recommendations.",
    ]
    if v2:
        lines += ["EXACT response source_cutoff = "+p["cutoff"],
                  "Rows fields: code, tag, finding, source, published_at, available_at, valid_until, priced_in."]
    else:
        lines += ["Rows fields: code, finding, status, evidence, source."]
    return build_post(req, "\n".join(lines))


def diagnose(req, messages, *, channel_id, thread_ts, deadline_ts,
             verified_apps, gpt_attribution_member):
    """Read-only transport diagnostics. Does not promote claims or change collector results."""
    checked_request(req)
    start, end = _ts(thread_ts), _ts(deadline_ts)
    if not 0 < end-start <= Decimal(3600):
        raise ValueError("DEADLINE")
    if set(verified_apps) != set(ROLES) or len(set(verified_apps.values())) != 3:
        raise ValueError("APP_IDENTITIES")
    p = req["payload"]
    v2 = p.get("schema") == "catalyst-v2-review-request"
    expected = p["request_id"] if v2 else p["packet_id"]
    adapted = adapt_replies(messages, channel_id=channel_id, thread_ts=thread_ts,
                          gpt_app=verified_apps["GPT"], attribution_member=gpt_attribution_member)
    result = {role: [] for role in ROLES}
    for m in adapted:
        if m.get("channel") != channel_id or m.get("thread_ts") != thread_ts:
            continue
        role = next((r for r in ROLES if m.get("app_id") == verified_apps[r]), None)
        if not role:
            continue
        try: time = _ts(m.get("ts"))
        except (ValueError,ArithmeticError): continue
        if time <= start: continue
        issues=[]
        if time > end: issues.append("LATE_REPLY")
        if m.get("edited"): issues.append("EDITED_REPLY")
        trigger="UNKNOWN"
        try:
            reply=parse_reply(m.get("text"),role)
            if not isinstance(reply,dict): raise ValueError("NOT_OBJECT")
            if reply.get("role")!=role: issues.append("ROLE_MISMATCH")
            if reply.get("packet_id")!=expected: issues.append("PACKET_ID_MISMATCH")
            if reply.get("fingerprint")!=req["fingerprint"]: issues.append("FINGERPRINT_MISMATCH")
            if v2 and reply.get("source_cutoff")!=p["cutoff"]: issues.append("CUTOFF_TEXT_MISMATCH")
            trigger=reply.get("trigger","UNKNOWN")
            if trigger!="AUTO": issues.append("NOT_CLAIMED_AUTO")
        except (ValueError,TypeError,KeyError):
            issues.append("INVALID_JSON_OR_WRAPPER")
        result[role].append({"issues":issues,"claimed_trigger":trigger,"elapsed_seconds":float(time-start)})
    return {role:{"observations":found,"status":"NO_REPLY" if not found else
                   "DIAGNOSTIC_ONLY"} for role,found in result.items()}


def collect_unchanged(req, messages, *, channel_id, thread_ts, deadline_ts,
                      verified_apps, gpt_attribution_member, complete_read=False):
    """Exactly existing strict collectors. No malformed or edited reply repair."""
    if not complete_read:
        raise ValueError("INCOMPLETE_SLACK_READ")
    adapted=adapt_replies(messages,channel_id=channel_id,thread_ts=thread_ts,
                         gpt_app=verified_apps["GPT"],attribution_member=gpt_attribution_member)
    if req["payload"].get("schema")=="catalyst-v2-review-request":
        from catalyst_v2_bridge import collect_v2
        return collect_v2(req,adapted,channel_id=channel_id,thread_ts=thread_ts,
                          deadline_ts=deadline_ts,verified_apps=verified_apps,complete_read=True)
    return collect(req,adapted,channel_id=channel_id,thread_ts=thread_ts,
                   deadline_ts=deadline_ts,verified_senders=verified_apps)["results"]
