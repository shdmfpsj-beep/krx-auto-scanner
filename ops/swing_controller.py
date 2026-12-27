"""Single private connector handoff. No network, credentials, Slack or Telegram SDK.
Use only authenticated snapshots in a fresh private directory. Always upload the
next snapshot by exact ID and verify readback before any external side effect.
"""
import json, os, re, sys, zipfile
from copy import deepcopy
from datetime import datetime, timezone, time
from pathlib import Path
from decimal import Decimal

import swing_crosscheck_daily as daily
from swing_crosscheck import build
from swing_crosscheck_collect import page_messages, request
from global_catalyst_v2 import KST, digest, encoded, instant, require, aggregate
from catalyst_v2_bridge import prepare, make_request, render
from catalyst_v2_day import freeze, frozen, synthesize
import catalyst_v2_live as live
from catalyst_v2_source_proof import bind


def read(name):
    return json.loads(Path(name).read_bytes())


def current_packet(archive, now):
    local = now.astimezone(KST)
    require(local.weekday() < 5 and local.time() >= time(8,35), "OUTSIDE_WINDOW")
    with zipfile.ZipFile(archive) as z:
        dates = [n[:8] for n in z.namelist() if re.fullmatch(r"[0-9]{8}/review.json",n)]
        require(dates and len(dates)==len(set(dates)), "NO_UNIQUE_DATES")
        day = max(dates)
    packet = build(archive,day)
    expiry = instant(packet["expiry"])
    require(expiry and day < local.strftime("%Y%m%d") and
            expiry.astimezone(KST).date()==local.date() and now < expiry,"STALE_DELIVERY")
    return packet


def thread(pages, channel, root):
    iterator = iter(pages)
    def page(ch,ts,cursor):
        item = next(iterator)
        require(item["cursor"]==cursor,"CURSOR")
        reply = item["slack_data"]
        require(reply["channel_id"]==ch and reply["message_ts"]==ts and
                type(reply["has_more"]) is bool,"THREAD")
        return reply
    rows = page_messages(page,channel,root)
    require(next(iterator,None) is None and sum(x.get("ts")==root for x in rows)==1,"PAGES")
    # Preserve edits even when malformed edited text would otherwise be ignored.
    blocked = {x.get("app_id") for x in rows if x.get("edited") and x.get("ts")!=root}
    return [x for x in rows if x.get("app_id") not in blocked]


def background(bundle, packet, data, now):
    report = bundle["report"]
    audit = data["audit"]
    cutoff = instant(report["cutoff"])
    checked = instant(audit["checked_at"])
    require(audit["schema"]=="catalyst-v2-source-availability-v1" and
            audit["trade_date"]==live.TRIAL and instant(audit["cutoff"])==cutoff and
            cutoff<=checked<=now and audit["orders_enabled"] is False and
            audit["delivery_authorized"] is False,"BACKGROUND_TIME")
    require([s["kind"] for s in audit["sources"]]==["macro","gdelt","rss","dart"],"SOURCES")
    valid = 0
    for source,row in zip(report["sources"],audit["sources"]):
        if row["status"]=="BACKGROUND_ONLY":
            require(row["kind"]!="dart" and row["observation_count"]>0 and
                    instant(row["collection_observed_at"])<=instant(row["artifact_created_at"])
                    <=instant(row["artifact_updated_at"])<=cutoff and
                    instant(row["run_completed_at"])<=cutoff and
                    re.fullmatch("[a-f0-9]{64}",row["archive_sha256"]),"LATE_OR_INVALID")
            valid+=1
            source.update(observed_at=row["collection_observed_at"],count=row["observation_count"])
        source["status"]=row["status"]
    require(not data["macro"] or report["sources"][0]["status"]=="BACKGROUND_ONLY","MACRO")
    report["usable_background_sources"]=valid
    bundle["source_availability"]=data
    report["source_availability_sha256"]=digest(encoded(data))
    req=make_request(report,packet)
    req["payload"].update(source_availability_sha256=report["source_availability_sha256"],
                          macro_background_only=data["macro"])
    req["fingerprint"]=digest(encoded(req["payload"]))
    report["v2_request_fingerprint"]=req["fingerprint"]
    bundle.update(request=req,preview=render(report,report["crosscheck_v1"]))


def verified_rows(items, replies, report, reviewer):
    # reviewer identity is supplied independently by the authenticated controller.
    rows=[]
    for item in items:
        row=item["row"]
        role=item["role"]
        if role not in live.APPS or live.APPS[role]!=item["review"]["claimant_id"]:
            continue
        if not any(x["code"]==row["code"] and x["tag"]==row["tag"] and
                   x.get("source")==row["source_url"] and x.get("priced_in")==row["priced_in"]
                   for x in replies[role]["rows"]):
            continue
        def raw(obj):
            h=obj["body_sha256"]
            require(re.fullmatch("[0-9a-f]{64}",h),"CAPTURE_HASH")
            return (Path("captures")/h).read_bytes()
        result=bind(row,item["original"],raw(item["original"]),item["business"],
                    raw(item["business"]),item["review"],instant(report["cutoff"]),
                    authenticated_reviewer=reviewer)
        if result["row"]:
            rows.append(result["row"])
    return rows


def finish(day, packet, one, decision, reviewer, proofs):
    rec,report,req=frozen(day)
    replies=day.read("replies")["received"]
    require(report["usable_background_sources"]>0,"NO_BACKGROUND")
    require(all(replies[r]["status"]=="RECEIPT_ATTESTED_CONTENT_UNVERIFIED" and
                replies[r]["claimed_trigger"]=="AUTO" for r in live.APPS),"MISSING_AUTO_RECEIPT")
    require(reviewer==live.APPS["GPT"] and decision["fingerprint"]==req["fingerprint"] and
            decision["replies_sha256"]==digest(encoded(replies)) and
            decision["request_id"]==req["payload"]["request_id"],"GPT_BINDING")
    rows=verified_rows(proofs,replies,report,reviewer)
    summary=[]
    for code in req["payload"]["codes"]:
        facts=aggregate(rows,instant(report["cutoff"]),code)
        tags={x["tag"] for r in replies.values() for x in r["rows"] if x["code"]==code}
        tag=facts["tag"] if tags=={facts["tag"]} else "UNKNOWN"
        if len(tags)>1: tag+=" (의견 불일치)"
        summary.append(code+" "+tag)
    comment=decision["summary"]
    require(isinstance(comment,str) and 1<=len(comment)<=300 and "\n" not in comment,"SUMMARY")
    result=synthesize(day,packet,one)
    # Frozen report stays unchanged. Replace only the local, not yet persisted synthesis.
    text=result["message"].split("AI 회신 내용은")[0]
    text+="GPT 종합 검토 (참고)\n"+" · ".join(summary)+"\n"+comment
    text+="\n원문·기업 연관성 미확인 시 UNKNOWN. 배점·매매 조건 유지."
    require(len(text)<=3900,"TOO_LONG")
    result.update(message=text,message_sha256=digest(text.encode()),gpt_decision=decision,
                  verified_rows=rows,reviewer=reviewer)
    return result


def transition(action, state, packet, now):
    day=packet["asof"]
    channel=live.CHANNEL
    apps=live.APPS
    require(channel.startswith("C") and set(apps)=={"GPT","Muse","Pickle"} and
            len(set(apps.values()))==3 and all(re.fullmatch(r"A[A-Z0-9]{3,}",a)
                                               for a in apps.values()),"APP_CONFIG")
    cell=[deepcopy(state)]
    def get():return deepcopy(cell[0])
    def put(value):cell[0]=deepcopy(value)
    if action=="v1-claim":
        status=daily.claim_day("swing.zip",day,day,get,put,channel_id=channel,
                               verified_senders=apps,now=now)
        require(status!="DAY_ALREADY_CLAIMED","DUPLICATE")
    elif action.startswith("v1-"):
        row=daily.check_ledger(state)["days"][day]
        require(row["request"]==request(packet) and row["channel_id"]==channel and
                row["verified_senders"]==apps,"REQUEST_CHANGED")
        if action=="v1-posted":
            status=daily.record_posted(day,get,put,read("receipt.json"))
        elif action=="v1-ready":
            messages=thread(read("pages.json"),channel,row["thread_ts"])
            status=daily.prepare(day,get,put,messages,complete_read=True,now=now)
            require(status=="READY","NOT_READY")
        else:raise ValueError("ACTION")
    else:
        require(now.astimezone(KST).strftime("%Y%m%d")==live.TRIAL,"NOT_TRIAL")
        d=live.SharedDay(live.TRIAL,get,put)
        if action=="v2-freeze":
            require(not d.read("freeze") and now.astimezone(KST).hour==8,"PREOPEN_ONLY")
            bundle=prepare("swing.zip",day,now=now)
            background(bundle,packet,read("background.json"),now)
            clock=datetime.now(timezone.utc)
            require(clock.astimezone(KST).strftime("%Y%m%d%H")==live.TRIAL+"08","LATE")
            require(freeze(d,bundle,now=clock)["prospective"],"NO_FREEZE")
            return "FROZEN",get()
        rec,report,req=frozen(d)
        require(report["source_review_sha256"]==packet["review_sha256"] and
                report["asof"]==day and rec["prospective"] is True,"DIFFERENT_SWING")
        if action=="v2-claim":
            require(report["usable_background_sources"] or not packet["candidates"],"NO_BACKGROUND")
            status=live.claim(d,packet,read("v1.json"),now)
        elif action=="v2-posted":
            status=live.record_post(d,read("receipt.json"),now)
        elif action=="v2-collect":
            root=d.read("slack_outcome")["thread_ts"]
            messages=thread(read("pages.json"),channel,root)
            status=live.collect(d,dict(channel=channel,thread_ts=root,complete_read=True,
                                       messages=messages),now)
        elif action=="v2-final":
            require(not any(d.read(k) is not None for k in
                    ("synthesis","telegram_claim","telegram_outcome","cash")),"TERMINAL")
            result=finish(d,packet,read("v1.json"),read("gpt.json"),
                          os.environ["AUTHENTICATED_GPT_APP"],
                          read("proofs.json") if Path("proofs.json").exists() else [])
            cell[0]["days"][live.TRIAL]["synthesis"]=result
            status="READY"
        else:raise ValueError("ACTION")
    require(state!=get(),"NO_CHANGE")
    return status,get()


def main(action):
    os.umask(0o077)
    now=datetime.now(timezone.utc)
    src=Path(action[:2]+".json")
    before=src.read_bytes()
    packet=current_packet("swing.zip",now)
    status,value=transition(action,json.loads(before),packet,now)
    target=encoded(value)+b"\n"
    with Path("next.json").open("xb") as handle:
        handle.write(target)
    print(json.dumps(dict(status=status,asof=packet["asof"],expected_sha256=digest(before),
                          next_sha256=digest(target))))


if __name__=="__main__":
    main(sys.argv[1])
