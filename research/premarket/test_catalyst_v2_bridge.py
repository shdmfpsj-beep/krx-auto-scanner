"""New integration tests only, no external calls or real records."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from test_global_catalyst_v2 import DAY,NOW,APP,make_archive
from global_catalyst_v2 import load_swing, encoded
from swing_crosscheck_collect import request as v1_request
from catalyst_v2_bridge import prepare,collect_v2,finalize,deliver_once

class BridgeTest(unittest.TestCase):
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
            "formal_count":0,"advisory_only":True,"orders_enabled":False,
            "results":{"Muse":{"status":"RECEIVED"},"Pickle":{"status":"UNVERIFIED","reason":"EDITED_REPLY_REVIEW_REQUIRED"}}}}}}
        self.bundle=prepare(self.archive,DAY,v1_ledger=self.ledger,now=NOW)
    def tearDown(self):self.tmp.cleanup()
    def test_v1_binding_and_no_mutation(self):
        saved=encoded(self.ledger)
        self.assertEqual(self.bundle["report"]["crosscheck_v1"]["roles"]["Pickle"]["status"],"V1_UNVERIFIED")
        self.assertEqual(self.bundle["report"]["crosscheck_v1"]["roles"]["Muse"]["status"],"V1_RECEIPT_ONLY")
        self.assertEqual(len(self.bundle["request"]["payload"]["codes"]),5)
        self.assertEqual(self.bundle["report"]["screened_count"],20)
        self.assertIn("V2 미검증",self.bundle["preview"])
        self.assertEqual(encoded(self.ledger),saved)
        self.ledger["days"][DAY]["review_sha256"]="x"
        with self.assertRaisesRegex(ValueError,"V1_BINDING"):prepare(self.archive,DAY,v1_ledger=self.ledger,now=NOW)
    def test_missing_v1_and_pre_cutoff(self):
        b=prepare(self.archive,DAY,now=NOW)
        self.assertEqual(b["report"]["crosscheck_v1"]["status"],"V1_LEDGER_MISSING")
        with self.assertRaisesRegex(ValueError,"BEFORE_CUTOFF"):
            prepare(self.archive,DAY,now=datetime.fromisoformat("2026-12-24T08:34:00+09:00"))
    def message(self,role="Muse",**kw):
        req=self.bundle["request"];p=req["payload"]
        reply={"role":role,"packet_id":p["request_id"],"fingerprint":req["fingerprint"],
               "source_cutoff":p["cutoff"],"trigger":"AUTO",
               "rows":[{"code":c,"tag":"TAILWIND","finding":"fixture claim"} for c in p["codes"]]}
        return dict(channel="CTEST",thread_ts="1000.000000",ts="1001.000000",
                    app_id=APP[role],text=json.dumps(reply),**kw)
    def collect(self,*rows,complete=True):
        return collect_v2(self.bundle["request"],list(rows),channel_id="CTEST",thread_ts="1000.000000",
                          deadline_ts="2000.000000",verified_apps=APP,complete_read=complete)
    def test_receipt_not_source_verification(self):
        res=self.collect(self.message())
        done=finalize(self.bundle,res)
        self.assertEqual(res["Muse"]["status"],"RECEIPT_ATTESTED_CONTENT_UNVERIFIED")
        self.assertTrue(all(r["catalyst"]["tag"]=="UNKNOWN" for r in done["report"]["rows"]))
        self.assertEqual(res["GPT"]["status"],"UNVERIFIED")
        self.assertIn("RECEIPT_ATTESTED_CONTENT_UNVERIFIED",done["preview"])
    def test_edit_conflict_fingerprint_and_partial(self):
        self.assertEqual(self.collect(self.message(edited={"ts":"1002.0"}))["Muse"]["status"],"UNVERIFIED")
        a=self.message();b=dict(a,ts="1003.000000")
        self.assertEqual(self.collect(a,b)["Muse"]["reason"],"EDITED_OR_CONFLICTING")
        bad=json.loads(a["text"]);bad["fingerprint"]="bad"
        self.assertEqual(self.collect(dict(a,text=json.dumps(bad)))["Muse"]["status"],"UNVERIFIED")
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_SLACK_READ"):self.collect(a,complete=False)
    def test_no_send_and_duplicate(self):
        state={"schema":"catalyst-v2-delivery-v1","days":{}};calls=[]
        def read():return copy.deepcopy(state)
        def write(x):state.clear();state.update(copy.deepcopy(x))
        def chat():return {"id":-99,"type":"group","title":"강현AI"}
        def send(msg):calls.append(msg);return {"chat":{"id":-99},"message_id":2}
        args=(self.bundle,read,write,chat,send)
        self.assertEqual(deliver_once(*args,chat_id="-99",now=NOW),"NO_SEND")
        self.assertEqual(calls,[])
        self.assertEqual(deliver_once(*args,chat_id="-99",approved=True,destination_verified=True,now=NOW),"DELIVERED")
        self.assertEqual(deliver_once(*args,chat_id="-99",approved=True,destination_verified=True,now=NOW),"DUPLICATE_BLOCKED")
        self.assertEqual(len(calls),1)
    def test_uncertain_send_durable_block(self):
        state={"schema":"catalyst-v2-delivery-v1","days":{}}
        def read():return copy.deepcopy(state)
        def write(x):state.clear();state.update(copy.deepcopy(x))
        def chat():return {"id":-99,"type":"group","title":"강현AI"}
        def send(msg):raise TimeoutError()
        args=(self.bundle,read,write,chat,send)
        kw=dict(chat_id="-99",approved=True,destination_verified=True,now=NOW)
        with self.assertRaises(TimeoutError):deliver_once(*args,**kw)
        self.assertEqual(deliver_once(*args,**kw),"DUPLICATE_BLOCKED")
    def test_zero_candidates(self):
        make_archive(self.archive,0)
        b=prepare(self.archive,DAY,now=NOW)
        self.assertEqual(b["request"]["payload"]["codes"],[])
        self.assertEqual(deliver_once(b,None,None,None,None,chat_id="unused",approved=True,destination_verified=True,now=NOW),"NO_CANDIDATES")

if __name__=="__main__":unittest.main()
