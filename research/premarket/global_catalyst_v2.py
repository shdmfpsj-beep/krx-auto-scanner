"""GLOBAL CATALYST V2: offline overlay, never changes SWING or sends messages.

Input is the existing private SWING results archive plus already-collected
source snapshots. The cutoff is the trading date 08:35 Asia/Seoul, NOT
the time a delayed workflow happens to run. No HTTP, credentials or trading.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import zipfile
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
SCHEMA = "global-catalyst-v2"
TAGS = {"TAILWIND", "NEUTRAL", "HEADWIND", "UNKNOWN"}
ROLES = {"GPT": "macro_us", "Muse": "chart_priced_in_rr", "Pickle": "news_filing_industry"}
WEIGHTS = (40, 20, 15, 15, 10)
HORIZONS = (1, 3, 5, 10)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def instant(x):
    try:
        d = datetime.fromisoformat(x.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc) if d.tzinfo is not None else None
    except (ValueError, TypeError, AttributeError):
        return None


def datestr(x):
    require(isinstance(x, str) and re.fullmatch(r"\d{8}", x), "DATE_FORMAT")
    return datetime.strptime(x, "%Y%m%d").date()


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode()


def safe_url(x):
    try:
        u = urlsplit(x)
        if (u.scheme != "https" or not u.hostname or u.username or u.password
                or u.port not in (None, 443) or len(x) > 1500
                or any(ch.isspace() for ch in x)):
            return None
        # Never execute or retrieve URLs. Strip fragments only, query may identify a filing.
        return urlunsplit((u.scheme, u.netloc.lower(), u.path, u.query, ""))
    except (ValueError, TypeError, AttributeError):
        return None


def load_swing(archive, day):
    """Bind original review bytes and delivery receipt using V1's proven reader.
    Technical eligible != already TOP5. Keep actual TOP5 membership unchanged.
    """
    from swing_crosscheck import build
    datestr(day)
    try:
        packet = build(archive, day)
        with zipfile.ZipFile(archive) as z:
            raw = z.read(day + "/review.json")
    except KeyError as exc:
        raise ValueError("MISSING_REVIEW_OR_RECEIPT") from exc
    require(digest(raw) == packet["review_sha256"], "REVIEW_DIGEST")
    review = json.loads(raw)
    asof = datestr(day)
    expiry = instant(review["expiry"])
    require(expiry is not None, "EXPIRY")
    trade_day = expiry.astimezone(KST).date()
    require(trade_day > asof, "TRADE_DATE")
    cutoff = datetime.combine(trade_day, time(8, 35), KST)
    audit = review.get("audit")
    require(isinstance(audit, list) and len(audit) == review["stats"]["technical_eligible"],
            "MISSING_FULL_ELIGIBLE_AUDIT")
    eligible = []
    for a in audit:
        require(re.fullmatch(r"[0-9]{6}", a["code"]) is not None
                and isinstance(a["technical_blocks"], list)
                and not a["technical_blocks"] and number(a["total"]), "BAD_ELIGIBLE")
        eligible.append(a)
    require(len({a["code"] for a in eligible}) == len(eligible), "DUPLICATE_CODE")
    eligible.sort(key=lambda a: (-a["total"], a["code"]))
    top = {a["code"] for a in packet["candidates"] if a["technical_rank"]}
    require(top == {a["code"] for a in eligible[:min(5, len(eligible))]}, "TOP5_ORDER_MISMATCH")
    require(all(a["code"] in {x["code"] for x in eligible[:20]}
                for a in packet["candidates"]), "PICK_OUTSIDE20")
    return review, packet, eligible[:20], cutoff


def risk_check(a):
    # Arithmetic only: not independent Muse and not new eligibility.
    try:
        low, high, stop = (a[k] for k in ("low", "high", "stop"))
        parts = a["parts"]
        require(len(parts) == 5 and all(number(x) and 0 <= x <= w
                for x, w in zip(parts, WEIGHTS)), "PARTS")
        require(0 < stop < low <= high and all(number(x) for x in (low, high, stop)), "BAND")
        risk = 100 * (high-stop)/high
        require(math.isclose(risk, a["risk_pct"], abs_tol=1e-5)
                and math.isclose(sum(parts), a["total"], abs_tol=1e-5), "ARITHMETIC")
        require(isinstance(a["targets"], list) and a["targets"], "TARGETS")
        for t in a["targets"]:
            p = t["price"]
            require(number(p) and math.isclose((p-high)*100/high, t["upside_pct"], abs_tol=1e-5)
                    and math.isclose((p-high)/(high-stop), t["reward_risk"], abs_tol=1e-5),
                    "TARGET_ARITHMETIC")
        return {"status": "OK" if risk <= 5 else "WARNING", "risk_pct": risk,
                "risk_cap_exceeded": risk > 5, "basis": "LOCAL_ARITHMETIC_ONLY"}
    except (ValueError, TypeError, KeyError, ZeroDivisionError):
        return {"status": "UNKNOWN", "basis": "LOCAL_ARITHMETIC_ONLY"}


def check_snapshot(kind, snapshot, cutoff):
    """Adapt existing collectors' genuine schemas. Late snapshots excluded.
    Date-only or GDELT first-seen data NEVER imply a verified catalyst.
    """
    if snapshot is None:
        return {"kind": kind, "status": "MISSING", "tag": "UNKNOWN", "observations": []}
    stamp = instant(snapshot.get({
        "macro": "generated_at_kst", "gdelt": "collected_at_utc",
        "rss": "observed_at", "dart": "observed_at"}[kind]))
    expected = {"macro": "C3_K100_GLOBAL_MACRO_US_EQUITIES_V618_RESEARCH",
                "gdelt": "global_sector_discovery_v1",
                "rss": "catalyst-rss-snapshot-v1", "dart": "catalyst-dart-snapshot-v1"}[kind]
    base = {"kind": kind, "tag": "UNKNOWN", "observed_at": stamp.isoformat() if stamp else None,
            "observations": [], "snapshot_sha256": digest(encoded(snapshot))}
    if snapshot.get("schema") != expected or stamp is None:
        return dict(base, status="BAD_SCHEMA_OR_TIMESTAMP")
    if stamp > cutoff:
        return dict(base, status="AFTER_CUTOFF")
    # One prior calendar week of market observations, news only 72 hours;
    # no guarantee of correct latest session without calendar proof.
    if cutoff-stamp > timedelta(hours=72 if kind != "macro" else 120):
        return dict(base, status="STALE")
    observations = []
    if kind == "macro":
        for symbol, row in sorted(snapshot.get("global_etf_data", {}).items()):
            t = instant(row.get("us_close_kst"))
            if t and t <= stamp and t <= cutoff and cutoff-t <= timedelta(days=5):
                observations.append({"symbol": symbol, "source_url": "https://finance.yahoo.com/quote/"+symbol+"/",
                    "event_at": t.isoformat(), "event_time_basis": "LEGACY_US_CLOSE_REFERENCE_NOT_EARLY_CLOSE_PROOF",
                    "ret1_pct": row.get("ret1_pct"), "ret5_pct": row.get("ret5_pct"),
                    "status": "BACKGROUND_ONLY_NOT_INDEPENDENT_VENDOR_VINTAGE"})
        for symbol, row in sorted(snapshot.get("fred_macro_data", {}).items()):
            try:
                observed = date.fromisoformat(row["date"])
            except (TypeError, ValueError, KeyError):
                continue
            if observed <= stamp.astimezone(KST).date():
                observations.append({"symbol": symbol, "source_url": "https://fred.stlouisfed.org/series/"+symbol,
                    "event_date": row["date"], "value": row.get("value"),
                    "status": "OBSERVATION_DATE_NOT_RELEASE_TIME"})
    elif kind == "gdelt":
        for row in snapshot.get("article_rows", []):
            seen = instant(row.get("seen_at_utc"))
            url = safe_url(row.get("url"))
            if seen and url and seen <= stamp and timedelta(0) <= cutoff-seen <= timedelta(hours=72):
                observations.append({"source_url":url,"title":str(row.get("title",""))[:200],
                    "sector":row.get("sector_id"),"seen_at":seen.isoformat(),
                    "status":"FIRST_SEEN_NOT_PUBLICATION_OR_BUSINESS_PROOF"})
        for sid, info in sorted(snapshot.get("sector_observations", {}).items()):
            observations.append({"sector": sid, "source_url": "https://www.gdeltproject.org/",
                                 "articles_observed": info.get("articles_observed"),
                                 "status": "DISCOVERY_ONLY_NOT_PUBLICATION_OR_BUSINESS_PROOF"})
    else:
        for row in snapshot.get("rows", []):
            url = safe_url(row.get("url"))
            pub = instant(row.get("published_at"))
            if not url or (pub and (pub > stamp or pub > cutoff)):
                continue
            if kind == "dart":
                try:
                    receipt_day = datestr(row["receipt_date"])
                except (ValueError, TypeError, KeyError):
                    continue
                if receipt_day >= cutoff.astimezone(KST).date():
                    continue
            observations.append({"source_url": url, "title": str(row.get("title", ""))[:240],
                "published_at": pub.isoformat() if pub else None,
                "receipt_date": row.get("receipt_date"),
                "status": "HEADLINE_ONLY_NOT_CONTENT_VERIFIED"})
    return dict(base, status="BACKGROUND_ONLY" if observations else "NO_VALID_OBSERVATIONS",
                observations=observations)


def adapt_rss(status, rows):
    """Use existing scripts/c3_daily_20k_review_v1.py output verbatim."""
    if not status or status.get("schema") != "C3_DAILY_20K_FULL_MARKET_AND_NEWS_V1":
        return None
    return {"schema":"catalyst-rss-snapshot-v1","observed_at":status.get("run_kst"),
            "rows":rows,"legacy_status_sha256":digest(encoded(status))}


def adapt_dart(notes, metadata):
    """Existing SWING public-notes only contain dates. Never invent time."""
    if not metadata or not isinstance(notes, list) or len(notes) != 2:
        return None
    rows = []
    for entry in notes[1]:
        if isinstance(entry, list) and len(entry)==5 and re.fullmatch(r"\d{14}",entry[4]):
            receipt = entry[4]
            rows.append({"code":entry[0],"title":entry[3],"receipt_date":receipt[:8],
                         "url":"https://dart.fss.or.kr/dsaf001/main.do?rcpNo="+receipt})
    return {"schema":"catalyst-dart-snapshot-v1","observed_at":metadata.get("observed_at"),
            "rows":rows,"legacy_notes_sha256":digest(encoded(notes))}


def assessment_row(row, cutoff, code):
    """Only explicit, independently checked evidence can drive qualitative tags.
    This function never follows a URL and never accepts a bare score or AI claim.
    The upstream recorder must attest original content, availability and issuer
    link; snapshots without such attestations remain UNKNOWN.
    """
    required = ("source_url", "business_source_url", "event_id", "published_at", "available_at",
                "observed_at", "valid_until", "business_observed_at", "tag", "priced_in",
                "business_relation", "source_kind", "original_content_verified", "business_link_verified")
    out = {k: row.get(k) for k in required}
    out["status"] = "UNVERIFIED"
    pub, avail, seen, expiry, business_seen = (instant(row.get(k)) for k in
        ("published_at", "available_at", "observed_at", "valid_until", "business_observed_at"))
    if row.get("code") != code:
        return dict(out, status="WRONG_ISSUER")
    if not all((pub, avail, seen, expiry, business_seen)):
        return dict(out, status="MISSING_TIME")
    if not pub <= avail <= seen <= cutoff < expiry or business_seen > cutoff:
        return dict(out, status="OUTSIDE_CUTOFF_OR_EXPIRED")
    if not safe_url(row.get("source_url")) or not safe_url(row.get("business_source_url")):
        return dict(out, status="SOURCE_MISSING")
    if (row.get("source_kind") not in {"OFFICIAL", "ORIGINAL_PUBLISHER"}
            or row.get("original_content_verified") is not True or row.get("business_link_verified") is not True
            or not str(row.get("business_relation", "")).strip()
            or not isinstance(row.get("event_id"), str) or not row["event_id"].strip()
            or row.get("tag") not in TAGS or row.get("priced_in") not in {"YES", "NO", "UNKNOWN"}):
        return out
    return dict(out, status="ATTESTED_INPUT_NOT_INDEPENDENTLY_AUTHENTICATED")


def aggregate(rows, cutoff, code):
    items = [assessment_row(x, cutoff, code) for x in rows if x.get("code") == code]
    valid = [x for x in items if x["status"] == "ATTESTED_INPUT_NOT_INDEPENDENTLY_AUTHENTICATED"]
    # Repeated sources/events are not counted as votes. Contradictions => UNKNOWN.
    by_event = {}
    for x in valid:
        by_event.setdefault(x["event_id"], set()).add(x["tag"])
    tags = set().union(*by_event.values()) if by_event else set()
    tag = next(iter(tags)) if len(tags) == 1 else "UNKNOWN"
    return {"tag": tag, "event_count": len(by_event), "evidence": items,
            "status": "ATTESTED_INPUT_ONLY" if len(tags) == 1 else
                      "CONFLICT" if len(tags)>1 else "NO_VERIFIED_CATALYST"}


def role_states(code, replies, packet_id, cutoff, verified_apps):
    result = {}
    for role, scope in ROLES.items():
        arr = [r for r in replies if r.get("role") == role and r.get("code") == code]
        state = "MISSING" if not arr else "UNVERIFIED"
        # Authenticated collector must supply original unedited metadata, bound to
        # request and source cutoff. Receipt does not prove the contents' truth.
        if len(arr) == 1:
            r = arr[0]
            posted = instant(r.get("posted_at"))
            source_cutoff = instant(r.get("source_cutoff"))
            if (role in verified_apps and r.get("app_id") == verified_apps[role] and r.get("packet_id") == packet_id
                    and r.get("edited") is False and r.get("receipt_verified") is True
                    and posted is not None and posted >= cutoff and source_cutoff == cutoff
                    and r.get("tag") in TAGS):
                state = "RECEIPT_ATTESTED_CONTENT_UNVERIFIED"
        result[role] = {"scope": scope, "status": state, "tag": "UNKNOWN"}
    return result


def build(archive, day, snapshots=None, rows=None, replies=None, *, verified_apps=None, now=None):
    review, packet, eligible, cutoff = load_swing(archive, day)
    now = now or datetime.now(timezone.utc)
    require(now.tzinfo is not None, "NOW_TZ")
    # A post-cutoff retrospective run may consume frozen earlier information
    # but cannot be represented as a pre-open report actually delivered on time.
    snapshots, rows, replies = snapshots or {}, rows or [], replies or []
    verified_apps = verified_apps or {}
    require(not verified_apps or (set(verified_apps)==set(ROLES) and len(set(verified_apps.values()))==3
                    and all(re.fullmatch(r"A[A-Z0-9]{2,}", x) for x in verified_apps.values())), "APP_IDS")
    opened = datetime.combine(cutoff.date(), time(9), KST)
    sources = [check_snapshot(k, snapshots.get(k), cutoff) for k in ("macro","gdelt","rss","dart")]
    request_id = "catalyst-v2-"+cutoff.strftime("%Y%m%d")+"-"+digest(encoded(
        [packet["review_sha256"], cutoff.isoformat(), [a["code"] for a in eligible]]))[:16]
    deep_codes = [a["code"] for a in eligible if a["technical_rank"] is not None]
    collaboration = {"request_id":request_id,"cutoff":cutoff.isoformat(),"deep_codes":deep_codes,
         "roles":ROLES,"no_send":True,"instructions":"Only information available by cutoff; give source URL, publication/availability/expiry, actual business relation and priced-in status. No score, order or ranking change."}
    out = []
    for a in eligible:
        deep = a["technical_rank"] is not None
        evidence = aggregate(rows, cutoff, a["code"])
        roles = role_states(a["code"], replies, request_id, cutoff, verified_apps) if deep else {}
        out.append({"code": a["code"], "name": a["name"], "swing_total": a["total"],
            "technical_rank": a["technical_rank"], "selected_unchanged": a["selected"],
            "scope": "TOP5_DEEP" if deep else "ELIGIBLE_SCREEN", "catalyst": evidence,
            "role_reviews": roles, "risk_check": risk_check(a)})
    return {"schema": SCHEMA, "asof": day, "trade_date": cutoff.strftime("%Y%m%d"),
        "cutoff": cutoff.isoformat(), "generated_at": now.isoformat(),
        "timing": ("POST_OPEN_REPLAY" if now >= opened else
                   "POST_CUTOFF_PREOPEN" if now > cutoff else "PREOPEN_BUILD"),
        "source_review_sha256": packet["review_sha256"], "swing_packet_id": packet["packet_id"],
        "collaboration":collaboration,
        "swing_formal_count": packet["formal_count"], "swing_technical_eligible": review["stats"]["technical_eligible"],
        "screened_count": len(out), "deep_count": sum(x["scope"]=="TOP5_DEEP" for x in out),
        "swing_state": "CASH" if packet["formal_count"]==0 else "UNCHANGED",
        "sources": sources, "rows": out, "selection_changed": False, "orders_enabled": False,
        "delivery_authorized": False, "score_added": False}


def performance(report, closes, sessions, *, observed_at, prior=None):
    """Append 1/3/5/10-session *close-to-close* observations, NOT fills or P&L.
    sessions is the certified ordered trading-day list, including baseline day.
    closes: {code: {YYYYMMDD: positive close}} from dated official KRX archive.
    No results for past reconstructions as prospective trades.
    """
    require(report["schema"] == SCHEMA and report["selection_changed"] is False, "REPORT")
    require(report["timing"] in {"PREOPEN_BUILD","POST_CUTOFF_PREOPEN"}, "REPLAY_NOT_PROSPECTIVE")
    cutoff, generated = instant(report["cutoff"]), instant(report["generated_at"])
    require(cutoff and generated and generated < datetime.combine(cutoff.astimezone(KST).date(), time(9), KST), "NOT_PREOPEN")
    at = instant(observed_at)
    require(at and at >= cutoff, "OBSERVED_AT")
    days = [datestr(d) for d in sessions]
    require(days == sorted(set(days)), "SESSIONS")
    i = sessions.index(report["asof"])
    require(i+1 < len(sessions) and sessions[i+1] == report["trade_date"], "TRADING_DAY_MISMATCH")
    key = digest(encoded(report))
    ledger = {} if prior is None else json.loads(json.dumps(prior))
    require(ledger.get("report_sha256", key) == key, "REPORT_MISMATCH")
    results = ledger.setdefault("results", {})
    ledger.update(report_sha256=key, schema="catalyst-v2-outcomes", basis="PRIOR_CLOSE_TO_FUTURE_CLOSE_NOT_TRADE_RETURN")
    for row in report["rows"]:
        code = row["code"]
        prices = closes.get(code, {})
        base = prices.get(report["asof"])
        for h in HORIZONS:
            if i+h >= len(sessions):
                continue
            d = sessions[i+h]
            if at < datetime.combine(days[i+h], time(15,30), KST):
                continue
            close = prices.get(d)
            if not number(base) or not number(close) or min(base, close) <= 0:
                continue
            k = f"{code}:{h}"
            result = {"code": code, "horizon_sessions": h, "date": d, "base_close": base,
                      "close": close, "return_pct": 100*(close/base-1), "tag": row["catalyst"]["tag"]}
            require(k not in results or results[k] == result, "IMMUTABLE_OUTCOME_CONFLICT")
            results.setdefault(k, result)
    return ledger


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--day", required=True)
    p.add_argument("--macro", type=Path)
    p.add_argument("--gdelt", type=Path)
    p.add_argument("--rss", type=Path)
    p.add_argument("--dart", type=Path)
    p.add_argument("--evidence", type=Path)
    p.add_argument("--replies", type=Path)
    p.add_argument("--verified-apps", type=Path)
    p.add_argument("--rss-csv", type=Path, help="Existing C3 RSS CSV (requires --rss status JSON)")
    p.add_argument("--gdelt-csv", type=Path, help="Existing GDELT article discovery CSV")
    p.add_argument("--dart-notes", type=Path, help="Existing SWING public-notes.json; observed time required in --dart metadata")
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    def read(path):
        return json.loads(path.read_text(encoding="utf-8")) if path else None
    sources = {k: read(getattr(args,k)) for k in ("macro","gdelt","rss","dart")}
    def csv_rows(path):
        return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
    if args.rss_csv:
        sources["rss"] = adapt_rss(sources["rss"], csv_rows(args.rss_csv))
    if args.gdelt_csv:
        sources["gdelt"] = dict(sources["gdelt"] or {}, article_rows=csv_rows(args.gdelt_csv))
    if args.dart_notes:
        sources["dart"] = adapt_dart(read(args.dart_notes), sources["dart"])
    report = build(args.archive, args.day, sources, read(args.evidence),
                   read(args.replies), verified_apps=read(args.verified_apps))
    # Create only an explicitly new private output, never overwrite originals.
    with args.output.open("xb") as f:
        f.write(encoded(report)+b"\n")
    print(json.dumps({k: report[k] for k in ("asof","trade_date","timing","screened_count","deep_count","swing_state","selection_changed","delivery_authorized")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
