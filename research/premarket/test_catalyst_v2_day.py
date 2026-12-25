import copy
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timedelta
from test_global_catalyst_v2 import DAY,NOW,APP,make_archive
from global_catalyst_v2 import encoded,load_swing,digest
from catalyst_v2_bridge import prepare
from swing_crosscheck_collect import request as v1_request
from catalyst_v2_day import PrivateDay,freeze,post_once,receive,synthesize,deliver_once

class DayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.archive=Path(self.tmp.name)/"a.zip"
        make_archive(self.archive)
        _,self.packet,_,_=load_swing(self.archive,DAY)
        req=v1_request(self.packet)
        self.ledger={"schema":"crosscheck-daily-v1","days":{DAY:{
          "asof":DAY,"review_sha256":self.packet["review_sha256"],"request":req,
          "state":"DELIVERED","delivery":{"message_id":1},
          "report":{"packet_id":self.packet["packet_id"],"fingerprint":req["fingerprint"],
            "formal_count":0,"advisory_only":True,"orders_enabled":False,"results":{}}}}}
        self.bundle=prepare(self.archive,DAY,now=NOW)
        self.day=PrivateDay(Path(self.tmp.name)/"ledger","20261224")
        self.rec=freeze(self.day,self.bundle,now=NOW)
        self.sent=[]
        self.later=NOW+timedelta(minutes=50)
        self.ts=format(self.later.timestamp(),".6f")
        self.kw=dict(channel="CTEST",approved=True,channel_verified=True,now=self.later)
    def tearDown(self):self.tmp.cleanup()
    def post(self,msg):
        self.sent.append(msg)
        return {"ok":True,"channel":"CTEST","ts":self.ts}
    def do_post(self):
        return post_once(self.day,self.packet,self.ledger,self.post,**self.kw)
    def fetch(self,channel,ts,cursor):
        req=self.bundle["request"];p=req["payload"]
        reply={"role":"Muse","packet_id":p["request_id"],"fingerprint":req["fingerprint"],
               "source_cutoff":p["cutoff"],"trigger":"AUTO",
               "rows":[{"code":c,"tag":"TAILWIND","finding":"fixture claim"} for c in p["codes"]]}
        return {"ok":True,"messages":[{"thread_ts":self.ts,"ts":format(self.later.timestamp()+60,".6f"),
                 "app_id":APP["Muse"],"text":json.dumps(reply)}]}
    def test_v1_delivered_later_keeps_frozen_bytes(self):
        self.assertTrue(self.rec["prospective"])
        self.assertEqual(self.bundle["report"]["crosscheck_v1"]["status"],"V1_LEDGER_MISSING")
        self.assertEqual(self.do_post(),"POSTED")
        self.assertEqual(receive(self.day,self.fetch,APP,now=self.later),"WAITING")
        r=receive(self.day,self.fetch,APP,now=self.later+timedelta(minutes=21))
        self.assertEqual(r["received"]["Muse"]["status"],"RECEIPT_ATTESTED_CONTENT_UNVERIFIED")
        s=synthesize(self.day,self.packet,self.ledger)
        self.assertIn("fixture claim (미검증)",s["message"])
        self.assertEqual(self.day.read("freeze"),self.rec)
        self.assertEqual(s["report_sha256"],digest(encoded(self.bundle["report"])))
        self.assertTrue(all(a["catalyst"]["tag"]=="UNKNOWN" for a in self.bundle["report"]["rows"]))
        self.assertEqual(self.do_post(),"DUPLICATE_BLOCKED")
        self.assertEqual(len(self.sent),1)
    def test_day_fingerprint_cannot_be_replaced(self):
        other=prepare(self.archive,DAY,now=NOW+timedelta(seconds=1))
        with self.assertRaisesRegex(ValueError,"DAY_ALREADY_FROZEN"):
            freeze(self.day,other,now=NOW+timedelta(seconds=1))
    def test_no_approval_no_external_side_effect(self):
        self.assertEqual(post_once(self.day,self.packet,self.ledger,self.post,channel="CTEST"),"NO_POST")
        self.assertEqual(self.sent,[])
        self.assertEqual(deliver_once(self.day,None,None,chat_id="-99"),"NO_SEND")
    def test_delivery_claim_survives_uncertain_send(self):
        self.do_post()
        receive(self.day,self.fetch,APP,now=self.later+timedelta(minutes=21))
        synthesize(self.day,self.packet,self.ledger)
        calls=[]
        def chat():return {"id":-99,"type":"group","title":"강현AI"}
        def send(msg):
            calls.append(msg)
            raise TimeoutError()
        kw=dict(chat_id="-99",approved=True,destination_verified=True,now=self.later+timedelta(minutes=22))
        self.assertEqual(deliver_once(self.day,chat,send,**kw),"REVIEW_REQUIRED_NO_RESEND")
        self.assertEqual(deliver_once(self.day,chat,send,**kw),"DUPLICATE_BLOCKED")
        self.assertEqual(len(calls),1)
    def test_late_freeze_not_prospective(self):
        other=PrivateDay(Path(self.tmp.name)/"other","20261224")
        self.assertFalse(freeze(other,self.bundle,now=self.later)["prospective"])

if __name__=="__main__":unittest.main()
