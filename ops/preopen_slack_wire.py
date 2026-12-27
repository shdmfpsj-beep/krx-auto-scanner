"""No-network, fail-closed Slack wire adapter for a separate test branch.

Use the authoritative Python request object. Send the returned string verbatim;
never serialize its numbers again in a connector or a JavaScript object. A
verified root binds the original request. Receipt parsing does not certify an
AI's content or AUTO claim. No operational state or delivery is written here.
"""
import hashlib
import json
import re

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)

def fingerprint(payload):
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()

def checked_request(req):
    if not isinstance(req, dict) or req.get("fingerprint") != fingerprint(req["payload"]):
        raise ValueError("REQUEST_FINGERPRINT")
    return req

def build_post(req, header):
    checked_request(req)
    if not isinstance(header, str) or not header.strip() or "{" in header:
        raise ValueError("HEADER")
    return header.rstrip() + "\n" + canonical(req)

def _unique(pairs):
    out = {}
    for k,v in pairs:
        if k in out: raise ValueError("DUPLICATE_JSON_KEY")
        out[k]=v
    return out

def _bad_constant(value):
    raise ValueError("NONFINITE_JSON")

def _unescape_slack(text):
    # Slack documents these three control entities, not arbitrary HTML.
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")

def _footer(member):
    if not isinstance(member,str) or not re.fullmatch(r"[UW][A-Z0-9]{2,}",member):
        raise ValueError("ATTRIBUTION_CONFIG")
    return "*다음을 사용하여 보냄* <@" + member + ">"

def verify_root(root, req, *, channel_id, thread_ts, gpt_app, attribution_member):
    checked_request(req)
    if (root.get("channel") != channel_id or root.get("ts") != thread_ts
            or root.get("thread_ts") != thread_ts or root.get("app_id") != gpt_app
            or root.get("edited")):
        raise ValueError("ROOT_IDENTITY")
    text = root["text"]
    start = text.index("{")
    decoder=json.JSONDecoder(object_pairs_hook=_unique,parse_constant=_bad_constant)
    # Tail is Slack connector attribution only, exact known config.
    observed,end=decoder.raw_decode(_unescape_slack(text[start:]))
    tail=_unescape_slack(text[start:])[end:].strip()
    if tail not in ("",_footer(attribution_member)):
        raise ValueError("ROOT_WRAPPER")
    checked_request(observed)
    # canonical byte equality preserves integer/float distinctions.
    if canonical(observed) != canonical(req):
        raise ValueError("ROOT_REQUEST_CHANGED")
    return True

def adapt_replies(messages, *, channel_id, thread_ts, gpt_app, attribution_member):
    """Strip only a verified connector's exact GPT footer. Leave all others intact.

    No edits, sender changes, schema changes, or trigger upgrades. Existing
    pinned collectors still enforce timestamps, identity, duplicates and rows.
    """
    suffix=_footer(attribution_member)
    out=[]
    for message in messages:
        m=dict(message)
        t=m.get("text")
        if (m.get("channel")==channel_id and m.get("thread_ts")==thread_ts
                and m.get("ts")!=thread_ts and m.get("app_id")==gpt_app
                and not m.get("edited") and isinstance(t,str)):
            s=t.strip()
            if s.endswith(suffix):
                body=s[:-len(suffix)].rstrip()
                # Only pure JSON; never remove footer-like embedded text.
                try:
                    obj=json.loads(body,object_pairs_hook=_unique,parse_constant=_bad_constant)
                    if isinstance(obj,dict) and obj.get("role")=="GPT":
                        m["text"]=body
                except (ValueError,TypeError):
                    pass
        out.append(m)
    return out

if __name__ == "__main__":
    import sys
    if len(sys.argv)!=2: raise SystemExit("usage: preopen_slack_wire.py REQUEST.json")
    with open(sys.argv[1],encoding="utf-8") as f:
        req=json.load(f,object_pairs_hook=_unique,parse_constant=_bad_constant)
    print(build_post(req,"[PREOPEN TEST / frozen request]"))
