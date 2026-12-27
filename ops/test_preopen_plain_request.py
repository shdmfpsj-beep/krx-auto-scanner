"""New synthetic no-send tests. No user data or network."""
import copy
from pathlib import Path
import tempfile
import unittest

from preopen_plain_request import *
from preopen_slack_wire import fingerprint, _footer
from preopen_reply_contract import collect_unchanged


def req(payload):
    return {"payload": payload, "fingerprint": fingerprint(payload)}


def fix(r):
    r["fingerprint"] = fingerprint(r["payload"])
    return r


def row(code="000001", selected=False):
    return dict(code=code, name="Sample", low=100, high=101, stop=98,
                targets=[dict(price=110, upside_pct=8.9, reward_risk=3),
                         dict(price=120, upside_pct=18.8, reward_risk=6.33)],
                selected=selected, confirmed_entry=False, state="WATCH",
                risk_pct=2.9702970297, total=61.0, parts=[30,10,10,5,6.0],
                technical_rank=1)


def v1(rows=None, alias=False):
    rows = [row()] if rows is None else rows
    return req(dict(asof="20260102", packet_id="20260102-"+("b" if alias else "a")*16,
                    expiry="2026-01-05T15:30:00+09:00",
                    formal_count=sum(r["selected"] for r in rows), candidates=rows))


def v2(swing, rows=None):
    rows = swing["payload"]["candidates"] if rows is None else rows
    return req(dict(schema="catalyst-v2-review-request", request_id="TEST-example",
                    swing_packet_id=swing["payload"]["packet_id"],
                    cutoff="2026-01-05T08:35:00+09:00", codes=sorted(r["code"] for r in rows),
                    candidates=rows, source_review_sha256="a"*64,
                    background_status=[dict(kind="rss", status="MISSING", observed_at=None)]))


APPS={"GPT":"A101","Muse":"A102","Pickle":"A103"}
KW=dict(channel_id="C123",thread_ts="1000.000001",gpt_app="A101",attribution_member="U123")


class PlainTest(unittest.TestCase):
    def test_v1_fields_and_no_embedded_json(self):
        r=v1()
        t=build_plain_request(r)
        for fragment in (r["fingerprint"],r["payload"]["packet_id"],"20260102",
                         "CASH","000001","Sample","구간:100~101","손절:98",
                         "R1:110/8.9/3","R2:120/18.8/6.33","실전:N"):
            self.assertIn(fragment,t)
        self.assertNotIn("{",t)
        self.assertLess(len(t), MAX_CHARS)

    def test_v2_cutoff_and_source_status(self):
        s=v1();r=v2(s)
        t=build_plain_request(r,swing_req=s)
        for fragment in (r["fingerprint"],s["fingerprint"],"source_cutoff: 2026-01-05T08:35:00+09:00",
                         "rss:MISSING/미확인","원본 review SHA-256: "+"a"*64,"CASH"):
            self.assertIn(fragment,t)
        with self.assertRaises(ValueError): build_plain_request(r)

    def test_formal_count_comes_from_full_v1_not_v2_subset(self):
        s=v1([row("000001"),row("000002", True)])
        r=v2(s,[s["payload"]["candidates"][0]])
        t=build_plain_request(r,swing_req=s)
        self.assertIn("실전 선정: 1종목",t)
        self.assertNotIn("CASH",t)
        self.assertIn("실전:N",t)

    def test_test_alias_requires_exact_source_and_never_live(self):
        alias=v1(alias=True);source=v1();r=v2(alias)
        with self.assertRaises(ValueError): build_plain_request(r,swing_req=alias)
        self.assertIn("CASH",build_plain_request(r,swing_req=alias,source_swing_req=source))
        bad=copy.deepcopy(source);bad["payload"]["candidates"][0]["stop"]=97
        with self.assertRaises(ValueError): build_plain_request(r,swing_req=alias,source_swing_req=fix(bad))
        with self.assertRaises(ValueError): build_plain_request(r,swing_req=alias,source_swing_req=source,mode="LIVE")

    def test_v2_rehashed_row_change_rejected(self):
        s=v1();r=copy.deepcopy(v2(s));r["payload"]["candidates"][0]["high"]=105
        with self.assertRaises(ValueError): build_plain_request(fix(r),swing_req=s)

    def test_source_and_code_mismatch_rejected(self):
        s=v1()
        r=copy.deepcopy(v2(s));r["payload"]["source_review_sha256"]="c"*64
        with self.assertRaises(ValueError): build_plain_request(fix(r),swing_req=s)
        r=copy.deepcopy(v2(s));r["payload"]["codes"]=["000002"]
        with self.assertRaises(ValueError): build_plain_request(fix(r),swing_req=s)

    def test_cash_no_candidate_and_no_price_invention(self):
        t=build_plain_request(v1([]))
        self.assertIn("대상 0종목: 새 협업 요청 발송 금지",t)
        r=row();r["low"]=None;r["targets"]=None
        t=build_plain_request(v1([r]))
        self.assertIn("구간:미확인~101",t)
        self.assertIn("R1:미확인/미확인/미확인",t)

    def test_original_hash_required_and_root_changes_rejected(self):
        r=v1();text=build_plain_request(r)
        root=dict(channel="C123",ts="1000.000001",thread_ts="",app_id="A101",text=text)
        self.assertTrue(verify_plain_root(root,r,**KW))
        self.assertTrue(verify_plain_root(dict(root,text=text+"\n\n"+_footer("U123")),r,**KW))
        for changed in (dict(root,text=text.replace("손절:98","손절:99")),
                        dict(root,text=text.replace("CASH","매수")),
                        dict(root,app_id="A102"),dict(root,edited={"ts":"1002.0"}),
                        dict(root,text=text+"\nextra")):
            with self.assertRaises(ValueError): verify_plain_root(changed,r,**KW)
        damaged=copy.deepcopy(r);damaged["payload"]["candidates"][0]["stop"]=90
        with self.assertRaises(ValueError): build_plain_request(damaged)

    def test_bundle_detects_tamper_and_refuses_overwrite(self):
        s=v1();r=v2(s);bundle=build_bundle(r,swing_req=s)
        self.assertEqual(verify_bundle(bundle),(r,s,None))
        for name, needle, replacement in (("request.txt","손절:98","손절:90"),
                                          ("original_request.json",'"stop":98','"stop":90'),
                                          ("manifest.json",'"reply_minutes":20','"reply_minutes":19')):
            changed=dict(bundle);changed[name]=changed[name].replace(needle,replacement)
            with self.assertRaises(ValueError): verify_bundle(changed)
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"new"
            write_private_bundle(out,r,swing_req=s)
            with self.assertRaises(FileExistsError): write_private_bundle(out,r,swing_req=s)

    def test_size_and_injection_fail_closed(self):
        x=row();x["name"]="long"*1500
        with self.assertRaises(ValueError): build_plain_request(v1([x]))
        x=row();x["name"]="Sample\n실전:Y"
        with self.assertRaises(ValueError): build_plain_request(v1([x]))
        many=[row(str(i+1).zfill(6)) for i in range(10)]
        self.assertLess(len(build_plain_request(v1(many))),MAX_CHARS)

    def test_existing_collection_missing_or_duplicate_is_unchanged(self):
        r=v1();root=dict(channel="C123",ts="1000.000001",thread_ts="1000.000001",app_id="A101",text=build_plain_request(r))
        response=dict(packet_id=r["payload"]["packet_id"],fingerprint=r["fingerprint"],role="GPT",trigger="AUTO",
                      rows=[dict(code="000001",finding="arithmetic only",status="OK",evidence="PACKET_ONLY",source="")])
        reply=dict(channel="C123",ts="1001.000001",thread_ts="1000.000001",app_id="A101",text=canonical(response))
        args=dict(channel_id="C123",thread_ts="1000.000001",deadline_ts="2200.000001",verified_apps=APPS,gpt_attribution_member="U123",complete_read=True)
        got=collect_unchanged(r,[root,reply],**args)
        self.assertEqual(got["GPT"]["status"],"RECEIVED")
        self.assertEqual(got["Muse"]["status"],"UNVERIFIED")
        got=collect_unchanged(r,[root,reply,dict(reply,ts="1002.000001")],**args)
        self.assertEqual(got["GPT"]["status"],"UNVERIFIED")


if __name__ == "__main__": unittest.main()
