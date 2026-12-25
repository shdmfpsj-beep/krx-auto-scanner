"""Private V2 day coordinator. No network by default, no production scheduling.

Use a persistent private directory on ONE serialized writer. A Drive sync
folder is not a distributed atomic store; across machines use a verified
single writer with durable readback before enabling real transport.
"""
import json
import os
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from decimal import Decimal

from global_catalyst_v2 import KST, digest, encoded, instant, require
from catalyst_v2_bridge import bridge_v1, collect_v2, finalize, render
from swing_crosscheck_collect import page_messages

ROLES=("GPT","Muse","Pickle")


def utcnow():return datetime.now(timezone.utc)


class PrivateDay:
    def __init__(self, root, trade_day):
        from global_catalyst_v2 import datestr
        datestr(trade_day)
        self.root=Path(root)/trade_day
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.day=trade_day

    def read(self,key):
        path=self.root/(key+".json")
        return json.loads(path.read_bytes()) if path.exists() else None

    def once(self,key,obj):
        """Atomic exclusive claim; never overwrite or retry uncertain operations."""
        path=self.root/(key+".json")
        try:
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        except FileExistsError:
            return False
        with os.fdopen(fd,"wb") as f:
            f.write(encoded(obj));f.flush();os.fsync(f.fileno())
        # This implementation is intended for Linux single-writer private storage.
        fd=os.open(self.root,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
        require(self.read(key)==obj,"PRIVATE_READBACK")
        return True


def validate_bundle(bundle, day):
    report,req=bundle["report"],bundle["request"]
    require(report["schema"]=="global-catalyst-v2" and report["trade_date"]==day
            and report["selection_changed"] is False and report["orders_enabled"] is False
            and report["delivery_authorized"] is False,"REPORT")
    require(req["fingerprint"]==digest(encoded(req["payload"]))==report["v2_request_fingerprint"]
            and req["payload"]["request_id"]==report["collaboration"]["request_id"]
            and req["payload"]["source_review_sha256"]==report["source_review_sha256"]
            and req["payload"]["cutoff"]==report["cutoff"],"REQUEST")
    if "source_availability" in bundle:
        require(digest(encoded(bundle["source_availability"]))==
                req["payload"]["source_availability_sha256"]==report["source_availability_sha256"],"SOURCE_BINDING")
    return report,req


def freeze(day,bundle,now=None):
    now=now or utcnow()
    report,req=validate_bundle(bundle,day.day)
    cutoff=instant(report["cutoff"])
    generated=instant(report["generated_at"])
    opened=datetime.combine(cutoff.astimezone(KST).date(),time(9),KST)
    require(generated and cutoff<=generated<=now,"FREEZE_CLOCK")
    record={"bundle":bundle,"report_sha256":digest(encoded(report)),"request_fingerprint":req["fingerprint"],
            "frozen_at":now.isoformat(),"prospective":now<opened and report["timing"] in
            {"PREOPEN_BUILD","POST_CUTOFF_PREOPEN"}}
    if not day.once("freeze",record):
        prior=day.read("freeze")
        require(prior and prior["report_sha256"]==record["report_sha256"] and
                prior["request_fingerprint"]==record["request_fingerprint"],"DAY_ALREADY_FROZEN")
        return prior
    return record


def frozen(day):
    rec=day.read("freeze")
    require(isinstance(rec,dict),"NO_FROZEN_REPORT")
    report,req=validate_bundle(rec["bundle"],day.day)
    require(digest(encoded(report))==rec["report_sha256"] and req["fingerprint"]==rec["request_fingerprint"],"FROZEN_DIGEST")
    return rec,report,req


def current_day(report,now):
    require(now.tzinfo and now.astimezone(KST).strftime("%Y%m%d")==report["trade_date"]
            and now>=instant(report["cutoff"]),"NOT_CURRENT_DAY")


def post_once(day,packet,v1_ledger,post,*,channel,approved=False,channel_verified=False,now=None):
    """Distinct V2 collaboration request; preserve V1 and claim the date once."""
    if not approved or not channel_verified:return "NO_POST"
    now=now or utcnow()
    rec,report,req=frozen(day)
    current_day(report,now)
    if report["screened_count"]==0:return "NO_CANDIDATES"
    require(report["deep_count"]>0,"NO_TOP5")
    require(bridge_v1(report,packet,v1_ledger)["status"]=="DELIVERED","V1_NOT_DELIVERED")
    require(channel.startswith("C"),"CHANNEL")
    # Claim is durable before external call; even an ambiguous timeout is terminal.
    claim={"channel":channel,"report_sha256":rec["report_sha256"],"fingerprint":req["fingerprint"]}
    if not day.once("slack_claim",claim):return "DUPLICATE_BLOCKED"
    try:
        result=post(encoded(req).decode())
        require(result.get("ok") is True and result.get("channel")==channel,"POST_RECEIPT")
        ts=result["ts"]
        stamp=Decimal(ts)
        require(stamp.is_finite() and stamp>0 and abs(stamp-Decimal(str(now.timestamp())))<=Decimal("120"),"POST_TIME")
        outcome={"status":"POSTED","channel":channel,"thread_ts":ts,
                 "deadline_ts":str(stamp+Decimal(1200)),"fingerprint":req["fingerprint"]}
    except Exception:
        outcome={"status":"REVIEW_REQUIRED_NO_REPOST"}
    require(day.once("slack_outcome",outcome),"POST_OUTCOME_EXISTS")
    return outcome["status"]


def receive(day,fetch_page,verified_apps,*,now=None):
    now=now or utcnow()
    rec,report,req=frozen(day)
    current_day(report,now)
    posted=day.read("slack_outcome")
    require(posted and posted["status"]=="POSTED","NOT_POSTED")
    require(posted["fingerprint"]==req["fingerprint"],"POST_BINDING")
    if Decimal(str(now.timestamp()))<Decimal(posted["deadline_ts"]):return "WAITING"
    prior=day.read("replies")
    if prior:return prior
    messages=page_messages(fetch_page,posted["channel"],posted["thread_ts"])
    # The complete authenticated callback is required. A disk replay is not a
    # live receipt and must not be passed to this operating adapter.
    replies=collect_v2(req,messages,channel_id=posted["channel"],thread_ts=posted["thread_ts"],
                       deadline_ts=posted["deadline_ts"],verified_apps=verified_apps,complete_read=True)
    row={"request_fingerprint":req["fingerprint"],"report_sha256":rec["report_sha256"],
         "received":replies,"collected_at":now.isoformat()}
    require(day.once("replies",row),"REPLIES_EXISTS")
    return row


def synthesize(day,packet,v1_ledger):
    """Later V1 receipt and V2 reviews kept outside frozen prospective report."""
    rec,report,req=frozen(day)
    bridge=bridge_v1(report,packet,v1_ledger)
    require(bridge["status"]=="DELIVERED","V1_NOT_DELIVERED")
    replies=day.read("replies")
    require(replies and replies["request_fingerprint"]==req["fingerprint"] and
            replies["report_sha256"]==rec["report_sha256"],"REPLIES_BINDING")
    received=replies["received"]
    # Rendering uses an ephemeral view; bytes/hash of frozen report unchanged.
    view=dict(report,crosscheck_v1=bridge)
    preview=render(view,bridge,received)
    lines=[preview,"AI 회신 내용은 출처 독립검증 전 참고 주장입니다."]
    for role in ROLES:
        if received[role]["status"]!="RECEIPT_ATTESTED_CONTENT_UNVERIFIED":continue
        for r in received[role]["rows"]:
            finding=" ".join(r["finding"].split())[:80]
            lines.append(f"{role} {r['code']}: {finding} (미검증)")
    msg="\n".join(lines)
    if len(msg)>3900:msg=preview+"\n상세 AI 주장: 비공개 회신 기록 참고. 출처 검증 전 미검증."
    result={"report_sha256":rec["report_sha256"],"request_fingerprint":req["fingerprint"],
            "v1_status":bridge["status"],"receipt_states":{k:v["status"] for k,v in received.items()},
            "advisory_only":True,"message":msg,"message_sha256":digest(msg.encode())}
    require(frozen(day)[0]["report_sha256"]==rec["report_sha256"],"FREEZE_CHANGED")
    old=day.read("synthesis")
    if old is not None:
        require(old==result,"SYNTHESIS_CONFLICT")
    else:
        require(day.once("synthesis",result),"SYNTHESIS_EXISTS")
    return result


def deliver_once(day,get_chat,send,*,chat_id,approved=False,destination_verified=False,now=None):
    if not approved or not destination_verified:return "NO_SEND"
    now=now or utcnow()
    rec,report,req=frozen(day)
    current_day(report,now)
    if report["screened_count"]==0:return "NO_CANDIDATES"
    result=day.read("synthesis")
    require(result and result["v1_status"]=="DELIVERED" and result["advisory_only"] is True and
            result["report_sha256"]==rec["report_sha256"] and result["request_fingerprint"]==req["fingerprint"]
            and result["message_sha256"]==digest(result["message"].encode()),"SYNTHESIS")
    # No Telegram lookup on an already claimed date.
    if day.read("telegram_claim") is not None:return "DUPLICATE_BLOCKED"
    chat=get_chat()
    import unicodedata
    require(str(chat.get("id"))==chat_id and chat.get("type") in ("group","supergroup") and
            "".join(unicodedata.normalize("NFKC",chat.get("title","")).split())=="강현AI","DESTINATION")
    claim={"report_sha256":rec["report_sha256"],"message_sha256":result["message_sha256"]}
    if not day.once("telegram_claim",claim):return "DUPLICATE_BLOCKED"
    try:
        receipt=send(result["message"])
        require(str(receipt.get("chat",{}).get("id"))==chat_id and type(receipt.get("message_id")) is int
                and receipt["message_id"]>0,"RECEIPT")
        outcome={"status":"DELIVERED","message_id":receipt["message_id"]}
    except Exception:outcome={"status":"REVIEW_REQUIRED_NO_RESEND"}
    require(day.once("telegram_outcome",outcome),"DELIVERY_OUTCOME_EXISTS")
    return outcome["status"]
