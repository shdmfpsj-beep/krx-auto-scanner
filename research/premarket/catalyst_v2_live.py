"""V2-only persistent ledger transport adapter. No V1 writes, no scheduling.
Connector controller uses snapshots with exact readback before any Slack call.
Workflow uses the same ledger after controller hands off; no concurrent writers.
"""
import argparse, copy, json, os, sys, urllib.parse, urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from global_catalyst_v2 import datestr, digest, encoded, instant, require, KST
from catalyst_v2_day import frozen, current_day, validate_bundle, synthesize, deliver_once
from catalyst_v2_bridge import bridge_v1, collect_v2

SCHEMA="global-catalyst-v2-private-ledger-v1"
APPS=json.loads(os.environ.get("V2_SLACK_APP_IDS","{}"))
CHANNEL=os.environ.get("V2_SLACK_CHANNEL","")
TRIAL="20261228"

def check(state):
    require(state.get("schema")==SCHEMA and type(state.get("revision")) is int
            and state["revision"]>=0 and isinstance(state.get("days"),dict),"LEDGER_SCHEMA")
    return state

class SharedDay:
    """Single serialized writer only; readback is NOT cross-writer CAS."""
    def __init__(self, day, read, write):
        datestr(day); self.day=day; self.get=read; self.put=write
    def read(self,key):
        return check(self.get())["days"].get(self.day,{}).get(key)
    def once(self,key,obj):
        old=check(self.get())
        if key in old["days"].get(self.day,{}):return False
        new=copy.deepcopy(old)
        new["days"].setdefault(self.day,{})[key]=obj
        new["revision"]+=1
        require(self.get()==old,"LEDGER_CHANGED")
        self.put(new)
        require(self.get()==new,"LEDGER_READBACK")
        return True

def import_freeze(day,record):
    report,req=validate_bundle(record["bundle"],day.day)
    clock=instant(record["frozen_at"])
    require(clock and record.get("prospective") is True and
            instant(report["cutoff"])<=clock and clock.astimezone(KST).hour==8 and
            digest(encoded(report))==record["report_sha256"] and
            req["fingerprint"]==record["request_fingerprint"],"INVALID_FREEZE")
    if not day.once("freeze",record):require(day.read("freeze")==record,"FREEZE_CONFLICT")
    return "FROZEN"

def assert_trial(day,report,now):
    require(day.day==TRIAL,"ONE_TIME_DATE")
    current_day(report,now)

def claim(day,packet,v1,now):
    rec,report,req=frozen(day);assert_trial(day,report,now)
    require(rec["prospective"] is True,"NOT_PROSPECTIVE")
    v=bridge_v1(report,packet,v1)
    if not packet["candidates"] and report["deep_count"]==0:
        require(v["status"]=="NO_CANDIDATES","CASH_NOT_CERTIFIED")
        day.once("cash",{"status":"NO_CANDIDATES","report_sha256":rec["report_sha256"]})
        return "NO_CANDIDATES"
    require(v["status"]=="DELIVERED" and report["deep_count"]>0,"V1_NOT_DELIVERED")
    require(CHANNEL.startswith("C") and set(APPS)=={"GPT","Muse","Pickle"} and len(set(APPS.values()))==3,"PRIVATE_SLACK_CONFIG")
    require(day.read("cash") is None,"CASH_TERMINAL")
    row={"channel":CHANNEL,"report_sha256":rec["report_sha256"],"fingerprint":req["fingerprint"],
         "claimed_at":now.isoformat()}
    return "POST_CLAIMED" if day.once("slack_claim",row) else "DUPLICATE_BLOCKED"

def record_post(day,receipt,now):
    rec,report,req=frozen(day);assert_trial(day,report,now)
    c=day.read("slack_claim")
    require(c and c["fingerprint"]==req["fingerprint"],"NO_POST_CLAIM")
    require(receipt.get("ok") is True and receipt.get("channel")==CHANNEL,"INVALID_RECEIPT")
    ts=Decimal(receipt["ts"])
    require(ts.is_finite() and Decimal(str(instant(c["claimed_at"]).timestamp()))-2<=ts<=Decimal(str(now.timestamp()))+2,
            "SLACK_RECEIPT_TIME")
    require(day.once("slack_outcome",{"status":"POSTED","channel":CHANNEL,"thread_ts":receipt["ts"],
        "deadline_ts":str(ts+1200),"fingerprint":req["fingerprint"]}),"POST_ALREADY_RECORDED")
    return "POSTED"

def collect(day,wrapped,now):
    rec,report,req=frozen(day);assert_trial(day,report,now)
    post=day.read("slack_outcome")
    require(post and post["status"]=="POSTED" and post["fingerprint"]==req["fingerprint"],"NOT_POSTED")
    require(Decimal(str(now.timestamp()))>=Decimal(post["deadline_ts"]),"WAITING")
    require(wrapped.get("complete_read") is True and wrapped.get("channel")==CHANNEL and
            wrapped.get("thread_ts")==post["thread_ts"],"INCOMPLETE_OR_WRONG_THREAD")
    replies=collect_v2(req,wrapped["messages"],channel_id=CHANNEL,thread_ts=post["thread_ts"],
                       deadline_ts=post["deadline_ts"],verified_apps=APPS,complete_read=True)
    row={"request_fingerprint":req["fingerprint"],"report_sha256":rec["report_sha256"],
         "received":replies,"collected_at":now.isoformat()}
    require(day.once("replies",row),"REPLIES_ALREADY_RECORDED")
    return "REPLIES_RECORDED"

def api(url,*,headers=None,body=None,method=None):
    req=urllib.request.Request(url,data=body,headers=headers or {},method=method)
    with urllib.request.urlopen(req,timeout=30) as response:return json.load(response)

def drive_callbacks(token,file_id,sa,owner):
    path="https://www.googleapis.com/drive/v3/files/"+urllib.parse.quote(file_id,safe="")
    auth={"Authorization":"Bearer "+token}
    def verify():
        meta=api(path+"?fields=id,name,permissions(type,role,emailAddress),capabilities(canEdit)",headers=auth)
        p=meta.get("permissions",[])
        require(meta.get("id")==file_id and meta.get("name")=="CATALYST_V2_DAILY.private.json"
                and meta.get("capabilities",{}).get("canEdit") is True and len(p)==2
                and {(x.get("type"),x.get("role"),x.get("emailAddress")) for x in p}==
                {("user","owner",owner),("user","writer",sa)},"V2_PRIVATE_ACL")
    def read():return check(api(path+"?alt=media",headers=auth))
    def write(state):
        verify()
        api("https://www.googleapis.com/upload/drive/v3/files/"+urllib.parse.quote(file_id,safe="")+"?uploadType=media",
            headers={**auth,"Content-Type":"application/json"},body=encoded(state),method="PATCH")
    verify()
    return read,write

def worker(mode):
    token,file_id,sa,owner=(os.environ[k] for k in ("DRIVE_TOKEN","V2_LEDGER_FILE_ID","V2_DRIVE_SA","V2_OWNER_EMAIL"))
    require(all((token,file_id,sa,owner)),"V2_CONFIG")
    read,write=drive_callbacks(token,file_id,sa,owner)
    if mode=="probe":
        state=read()
        print("V2_PRIVATE_ACL_AND_LEDGER_READ_OK revision="+str(state["revision"]))
        return
    bot,chat=(os.environ[k] for k in ("TELEGRAM_BOT_TOKEN","TELEGRAM_CHAT_ID"))
    require(bot and chat,"V2_TELEGRAM_CONFIG")
    now=datetime.now(timezone.utc)
    day=SharedDay(TRIAL,read,write)
    rec,report,_=frozen(day);assert_trial(day,report,now)
    require(rec.get("prospective") is True and day.read("cash") is None,"NOT_PROSPECTIVE_OR_CASH")
    require(day.read("synthesis") and day.read("slack_outcome") and day.read("replies"),"NOT_READY")
    def telegram(method,payload):
        r=api("https://api.telegram.org/bot"+bot+"/"+method,body=encoded(payload),
              headers={"Content-Type":"application/json"},method="POST")
        require(r.get("ok") is True and isinstance(r.get("result"),dict),"TELEGRAM_REJECTED")
        return r["result"]
    result=deliver_once(day,lambda:telegram("getChat",{"chat_id":chat}),
        lambda msg:telegram("sendMessage",{"chat_id":chat,"text":msg,"link_preview_options":{"is_disabled":True}}),
        chat_id=chat,approved=True,destination_verified=True,now=now)
    print(result)
    if result=="DELIVERED":print("V2_MESSAGE_ID="+str(day.read("telegram_outcome")["message_id"]))
    require(result in {"DELIVERED","DUPLICATE_BLOCKED"},"DELIVERY_UNCERTAIN")

def append_outcomes(day, panel, pairs_file, panel_sha, now):
    from catalyst_v2_certified_closes import accumulate
    rec, report, _ = frozen(day)
    pairs={d:tuple(Path(x).read_bytes() for x in names) for d,names in file_json(pairs_file).items()}
    require(all(d<=now.astimezone(KST).strftime("%Y%m%d") for d in pairs),"FUTURE_DAY")
    stored=check(day.get())["days"][day.day]
    keys=sorted(k for k in stored if k.startswith("outcomes_"))
    prior=stored[keys[-1]] if keys else None
    result=accumulate(rec,Path(panel).read_bytes(),pairs,expected_panel_sha=panel_sha,
                      observed_at=now.isoformat(),prior=prior)
    key="outcomes_"+max(pairs)
    if not day.once(key,result):require(day.read(key)==result,"OUTCOME_CONFLICT")
    return "CERTIFIED_OUTCOME_BATCH"

def file_json(path):return json.loads(Path(path).read_bytes())

def controller(a):
    initial=check(file_json(a.ledger))
    box=[copy.deepcopy(initial)]
    day=SharedDay(a.day,lambda:copy.deepcopy(box[0]),lambda x:box.__setitem__(0,copy.deepcopy(x)))
    now=datetime.now(timezone.utc)
    if a.action=="freeze":
        r=import_freeze(day,file_json(a.input))
    elif a.action=="claim":
        r=claim(day,file_json(a.packet),file_json(a.v1),now)
    elif a.action=="record-post":
        r=record_post(day,file_json(a.input),now)
    elif a.action=="collect":
        r=collect(day,file_json(a.input),now)
    elif a.action=="synthesize":
        assert_trial(day,frozen(day)[1],now)
        synthesize(day,file_json(a.packet),file_json(a.v1));r="READY"
    elif a.action=="outcomes":
        r=append_outcomes(day,a.panel,a.pairs,a.panel_sha,now)
    else:raise ValueError("ACTION")
    # Caller MUST re-read original revision/SHA and upload new snapshot with
    # readback before Slack posting or any subsequent phase. No public upload.
    Path(a.output).write_bytes(encoded(box[0])+b"\n")
    print(json.dumps({"status":r,"expected_revision":initial["revision"],
          "expected_sha256":digest(Path(a.ledger).read_bytes()),
          "output_sha256":digest(Path(a.output).read_bytes()),"revision":box[0]["revision"]}))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["probe","deliver","freeze","claim","record-post","collect","synthesize","outcomes"])
    p.add_argument("--ledger");p.add_argument("--day",default=TRIAL);p.add_argument("--input")
    p.add_argument("--output");p.add_argument("--packet");p.add_argument("--v1")
    p.add_argument("--panel");p.add_argument("--panel-sha");p.add_argument("--pairs")
    a=p.parse_args()
    try:
        if a.action in ("probe","deliver"):worker(a.action)
        else:controller(a)
    except Exception:
        print("V2_BLOCKED_OR_UNCERTAIN; NO_AUTOMATIC_RETRY",file=sys.stderr);sys.exit(1)

if __name__=="__main__":main()
