import copy, unittest, os
os.environ["V2_SLACK_CHANNEL"]="CTESTONLY"
os.environ["V2_SLACK_APP_IDS"]='{"GPT":"ATESTGPT","Muse":"ATESTMUSE","Pickle":"ATESTPICKLE"}'
from datetime import datetime, timezone
from unittest.mock import patch
from catalyst_v2_live import SharedDay, SCHEMA, claim, import_freeze, record_post, CHANNEL, TRIAL
from global_catalyst_v2 import encoded, digest

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.state={"schema":SCHEMA,"revision":0,"days":{}}
        self.store=SharedDay(TRIAL,lambda:copy.deepcopy(self.state),self.write)
    def write(self,s):self.state=copy.deepcopy(s)
    def test_restart_persistent_claim(self):
        self.assertTrue(self.store.once("claim",{"x":1}))
        again=SharedDay(TRIAL,lambda:copy.deepcopy(self.state),self.write)
        self.assertFalse(again.once("claim",{"x":2}))
        self.assertEqual(again.read("claim"),{"x":1})
        self.assertEqual(self.state["revision"],1)
    def test_rejected_readback(self):
        stale=SharedDay(TRIAL,lambda:copy.deepcopy(self.state),lambda x:None)
        with self.assertRaisesRegex(ValueError,"LEDGER_READBACK"):stale.once("claim",{})
    def test_changed_revision(self):
        it=iter([copy.deepcopy(self.state),dict(self.state,revision=1)])
        d=SharedDay(TRIAL,lambda:next(it),lambda s:self.fail("must not write"))
        with self.assertRaisesRegex(ValueError,"LEDGER_CHANGED"):d.once("claim",{})
    def mock_record(self,candidates):
        report={"trade_date":TRIAL,"cutoff":"2026-12-28T08:35:00+09:00","deep_count":candidates}
        req={"fingerprint":"hash"}
        return {"prospective":True,"report_sha256":"sha"},report,req
    def test_cash_terminal_no_claim(self):
        now=datetime.fromisoformat("2026-12-28T10:30:00+09:00")
        with patch("catalyst_v2_live.frozen",return_value=self.mock_record(0)),patch("catalyst_v2_live.bridge_v1",return_value={"status":"NO_CANDIDATES"}):
            self.assertEqual(claim(self.store,{"candidates":[]},{},now),"NO_CANDIDATES")
            self.assertEqual(self.store.read("cash")["status"],"NO_CANDIDATES")
            self.assertIsNone(self.store.read("slack_claim"))
    def test_wait_v1_durable(self):
        now=datetime.fromisoformat("2026-12-28T10:30:00+09:00")
        with patch("catalyst_v2_live.frozen",return_value=self.mock_record(1)),patch("catalyst_v2_live.bridge_v1",return_value={"status":"POSTED"}):
            with self.assertRaisesRegex(ValueError,"V1_NOT_DELIVERED"):claim(self.store,{"candidates":[{}]},{},now)
            self.assertIsNone(self.store.read("slack_claim"))
    def test_post_once_and_receipt(self):
        now=datetime.fromisoformat("2026-12-28T10:30:00+09:00")
        with patch("catalyst_v2_live.frozen",return_value=self.mock_record(1)),patch("catalyst_v2_live.bridge_v1",return_value={"status":"DELIVERED"}):
            self.assertEqual(claim(self.store,{"candidates":[{}]},{},now),"POST_CLAIMED")
            self.assertEqual(claim(self.store,{"candidates":[{}]},{},now),"DUPLICATE_BLOCKED")
            self.assertEqual(record_post(self.store,{"ok":True,"channel":CHANNEL,"ts":str(now.timestamp())},now),"POSTED")
            with self.assertRaisesRegex(ValueError,"POST_ALREADY_RECORDED"):record_post(self.store,{"ok":True,"channel":CHANNEL,"ts":str(now.timestamp())},now)
    def test_wrong_day_no_claim(self):
        with patch("catalyst_v2_live.frozen",return_value=self.mock_record(1)):
            with self.assertRaisesRegex(ValueError,"NOT_CURRENT_DAY"):claim(self.store,{}, {},datetime.fromisoformat("2026-12-29T10:30:00+09:00"))
if __name__=="__main__":unittest.main()
