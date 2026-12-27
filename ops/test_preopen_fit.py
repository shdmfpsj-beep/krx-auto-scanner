"""New boundary tests for isolated Slack single-message transport only."""
from unittest import TestCase
from preopen_fit import post, assess, length
from preopen_slack_wire import canonical, fingerprint

class SingleRoot(TestCase):
    def setUp(self):
        data=dict(schema="catalyst-v2-review-request",request_id="TEST-v2-fixture",codes=["123456"],cutoff="2026-12-24T08:35:00+09:00")
        self.req=dict(payload=data,fingerprint=fingerprint(data),skills={"test":"A"*4180})
        self.roles={"GPT":"AGPT","Muse":"AMUSE","Pickle":"APICKLE"}
        self.root=dict(ts="100.0",thread_ts="",app_id="AGPT",text=post(self.req))
        self.page=dict(channel_id="CTEST",message_ts="100.0",ok=True,has_more=False,messages=[self.root])

    def evaluate(self):
        return assess(self.req,self.page,"CTEST","100.0",self.roles,"UTEST")

    def test_limit(self):
        self.assertLessEqual(length(self.root["text"]),4900)
        self.assertTrue(self.root["text"].endswith(canonical(self.req)))
        self.assertFalse(any(self.evaluate()[0].values()))
        self.req["skills"]["test"]+="A"*1000
        with self.assertRaisesRegex(ValueError,"OVER_LIMIT"):post(self.req)

    def test_no_implicit_thread_for_children(self):
        self.page["messages"].append(dict(ts="102.0",app_id="APICKLE",text="{}"))
        with self.assertRaisesRegex(ValueError,"ROOT_IDENTITY"):self.evaluate()

    def test_wrong_parent(self):
        self.root["thread_ts"]="102.0"
        with self.assertRaisesRegex(ValueError,"ROOT_IDENTITY"):self.evaluate()
        self.root["thread_ts"]=""
        self.page["message_ts"]="102.0"
        with self.assertRaisesRegex(ValueError,"INCOMPLETE"):self.evaluate()

    def test_non_test(self):
        p=self.req["payload"]
        p["request_id"]="REAL"
        self.req["fingerprint"]=fingerprint(p)
        with self.assertRaisesRegex(ValueError,"TEST_ONLY"):post(self.req)

    def test_actual_auto_required(self):
        self.root["thread_ts"]="100.0"
        p=self.req["payload"]
        for i,(role,app) in enumerate(self.roles.items()):
            body=dict(role=role,packet_id=p["request_id"],source_cutoff=p["cutoff"],
                      fingerprint=self.req["fingerprint"],trigger="AUTO",
                      rows=[dict(code="123456",finding="fixture",tag="UNKNOWN")])
            self.page["messages"].append(dict(ts=str(102+i)+".0",thread_ts="100.0",app_id=app,text=canonical(body)))
        self.assertTrue(all(self.evaluate()[0].values()))
        row=self.page["messages"][-1]
        row["text"]=row["text"].replace("AUTO","MANUAL")
        self.assertFalse(self.evaluate()[0]["Pickle"])
        row["text"]=row["text"].replace("MANUAL","AUTO")
        row["edited"]={"ts":"109.0"}
        self.assertFalse(self.evaluate()[0]["Pickle"])
