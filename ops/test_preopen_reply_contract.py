"""Synthetic no-send tests: no actual channel IDs, messages or market data."""
import json
import unittest
from preopen_reply_contract import build_strict_post, diagnose, collect_unchanged
from preopen_slack_wire import canonical, fingerprint, verify_root

APPS={"GPT":"AGPT","Muse":"AMUSE","Pickle":"APICKLE"}
KW=dict(channel_id="CTEST",thread_ts="1000.0",deadline_ts="2200.0",
        verified_apps=APPS,gpt_attribution_member="UTEST")
def req(v2=False):
    p={"schema":"catalyst-v2-review-request","request_id":"TEST-unique","swing_packet_id":"WRONG","cutoff":"2026-01-01T08:35:00+09:00","codes":["000001"]} if v2 else {"asof":"20260101","packet_id":"20260101-0000000000000000","formal_count":0,"candidates":[{"code":"000001"}]}
    return {"payload":p,"fingerprint":fingerprint(p)}
def response(r,role="Pickle",v2=False):
    p=r["payload"]
    x={"code":"000001","finding":"synthetic only"}
    if v2:x.update(tag="UNKNOWN",source=None,published_at=None,available_at=None,valid_until=None,priced_in="UNKNOWN")
    else:x.update(status="OK",evidence="PUBLIC_SOURCE",source="https://example.invalid/test")
    body=dict(role=role,packet_id=p.get("request_id",p.get("packet_id")),fingerprint=r["fingerprint"],trigger="AUTO",rows=[x])
    if v2:body["source_cutoff"]=p["cutoff"]
    return body
def msg(body,role="Pickle",ts="1100.0",edited=False):
    return dict(channel=KW["channel_id"],thread_ts=KW["thread_ts"],app_id=APPS[role],ts=ts,edited=edited,text=body)
class Contract(unittest.TestCase):
    def test_packet_identity_explicit_and_root_unchanged(self):
        for v2 in (False,True):
            r=req(v2); t=build_strict_post(r)
            self.assertIn("EXACT response packet_id = "+r["payload"].get("request_id",r["payload"].get("packet_id")),t)
            self.assertIn("Return one raw JSON object only",t)
            self.assertIn(r"\u003a",t)
            self.assertTrue(verify_root(dict(channel="CTEST",ts="1000.0",thread_ts="1000.0",app_id="AGPT",text=t),r,channel_id="CTEST",thread_ts="1000.0",gpt_app="AGPT",attribution_member="UTEST"))
    def test_url_escape_preserves_valid_source(self):
        r=req(); body=canonical(response(r)).replace("https://",r"https\u003a\u002f\u002f")
        self.assertNotIn("https://",body)
        result=collect_unchanged(r,[msg(body)],**KW,complete_read=True)
        self.assertEqual(result["Pickle"]["status"],"RECEIVED")
        self.assertEqual(result["Pickle"]["rows"][0]["source"],"https://example.invalid/test")
    def test_bad_wrapper_never_repaired(self):
        r=req(); m=msg(canonical(response(r))+">")
        self.assertEqual(diagnose(r,[m],**KW)["Pickle"]["observations"][0]["issues"],["INVALID_JSON_OR_WRAPPER"])
        self.assertEqual(collect_unchanged(r,[m],**KW,complete_read=True)["Pickle"]["status"],"UNVERIFIED")
    def test_late_wrong_manual_muse(self):
        r=req(True); b=response(r,"Muse",True);b.update(packet_id="WRONG",trigger="MANUAL")
        m=msg(canonical(b),"Muse","2500.0")
        self.assertEqual(diagnose(r,[m],**KW)["Muse"]["observations"][0]["issues"],["LATE_REPLY","PACKET_ID_MISMATCH","NOT_CLAIMED_AUTO"])
        self.assertEqual(collect_unchanged(r,[m],**KW,complete_read=True)["Muse"]["status"],"UNVERIFIED")
    def test_edit_never_upgraded(self):
        for v2 in (False,True):
            r=req(v2);m=msg(canonical(response(r,v2=v2)),edited=True)
            self.assertEqual(collect_unchanged(r,[m],**KW,complete_read=True)["Pickle"]["status"],"UNVERIFIED")
    def test_manual_not_labelled_auto(self):
        r=req(); b=response(r,"GPT");b["trigger"]="MANUAL";m=msg(canonical(b),"GPT")
        self.assertEqual(diagnose(r,[m],**KW)["GPT"]["observations"][0]["issues"],["NOT_CLAIMED_AUTO"])
    def test_missing_and_partial(self):
        r=req();self.assertEqual(diagnose(r,[],**KW)["Muse"]["status"],"NO_REPLY")
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_SLACK_READ"):
            collect_unchanged(r,[],**KW)
    def test_three_valid_v2_fixture_receipts_not_content_verification(self):
        r=req(True);ms=[msg(canonical(response(r,role,True)),role,str(1100+i)+".0") for i,role in enumerate(APPS)]
        result=collect_unchanged(r,ms,**KW,complete_read=True)
        self.assertTrue(all(x["status"]=="RECEIPT_ATTESTED_CONTENT_UNVERIFIED" for x in result.values()))

if __name__=="__main__":unittest.main()
