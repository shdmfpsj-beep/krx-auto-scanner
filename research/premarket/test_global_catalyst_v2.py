"""Synthetic safety tests; real private archive replay is separate."""
import copy
import hashlib
import json
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from global_catalyst_v2 import build, aggregate, assessment_row, check_snapshot, performance, adapt_dart, adapt_rss
from catalyst_v2_outcomes import build_ledger

DAY="20261223"
CUT=datetime.fromisoformat("2026-12-24T08:35:00+09:00")
NOW=datetime.fromisoformat("2026-12-24T08:40:00+09:00")
APP={"GPT":"A_TEST_GPT".replace("_",""),"Muse":"A_TEST_MUSE".replace("_",""),"Pickle":"A_TEST_PICKLE".replace("_","")}

def make_archive(path,n=22,formal=0):
    rows=[]
    for i in range(n):
        rank=i+1 if i<5 else None
        rows.append(dict(code=f"{i+1:06d}",name=f"fixture {i+1}",technical_rank=rank,
            total=90-i/10,parts=[40-i/10,20,15,10,5],
            selected=i<formal,confirmed_entry=i<formal,state="ENTRY_READY",
            low=100,high=101,stop=97,risk_pct=400/101,
            targets=[dict(price=111,upside_pct=1000/101,reward_risk=2.5)],
            technical_blocks=[]))
    picks=rows[:min(5,n)]
    review=dict(asof=DAY,expiry="2026-12-24T15:30:00+09:00",orders_enabled=False,trade_approved=False,
        stats=dict(top=formal,technical_top=len(picks),technical_eligible=n),audit=rows,candidates=picks)
    raw=json.dumps(review).encode()
    photos=[]
    prefix=f"delivery/swing-charts/{DAY}-0123456789abcdef/"
    with zipfile.ZipFile(path,"w") as z:
        z.writestr(DAY+"/review.json",raw)
        for row in picks:
            img=row["code"].encode();photos.append(hashlib.sha256(img).hexdigest())
            z.writestr(f"{DAY}/x_{row['code']}.png",img)
        z.writestr(prefix+"claim.json",json.dumps(dict(asof=DAY,review_sha256=hashlib.sha256(raw).hexdigest(),photos=photos)))
        z.writestr(prefix+"outcome.json",json.dumps(dict(status="DELIVERED",photos=len(photos),message_ids=list(range(1,max(1,len(photos))+1)))))
    return review

def evidence(**kw):
    r=dict(code="000001",source_url="https://example.com/original",
           business_source_url="https://example.com/company",event_id="event-1",
           published_at="2026-12-24T06:30:00+09:00",available_at="2026-12-24T06:31:00+09:00",
           observed_at="2026-12-24T07:00:00+09:00",business_observed_at="2026-12-23T17:30:00+09:00",
           valid_until="2026-12-25T09:00:00+09:00",source_kind="OFFICIAL",
           tag="TAILWIND",priced_in="UNKNOWN",business_relation="fixture relevant contract",
           original_content_verified=True,business_link_verified=True)
    r.update(kw);return r

class CatalystTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"archive.zip"
        make_archive(self.path)
    def tearDown(self):self.tmp.cleanup()
    def test_actual_top5_and_20_caps_no_changes(self):
        r=build(self.path,DAY,now=NOW)
        self.assertEqual((r["screened_count"],r["deep_count"],r["swing_formal_count"]), (20,5,0))
        self.assertEqual(r["swing_state"],"CASH")
        self.assertFalse(r["selection_changed"]);self.assertFalse(r["delivery_authorized"])
        self.assertTrue(all(x["catalyst"]["tag"]=="UNKNOWN" for x in r["rows"]))
        self.assertTrue(all(x["risk_check"]["status"]=="OK" for x in r["rows"]))
        self.assertEqual(r["timing"],"POST_CUTOFF_PREOPEN")
    def test_zero_candidates_cash(self):
        make_archive(self.path,0)
        r=build(self.path,DAY,now=NOW)
        self.assertEqual(r["rows"],[]);self.assertEqual(r["swing_state"],"CASH")
        self.assertEqual(r["collaboration"]["deep_codes"],[])
    def test_formal_unchanged(self):
        make_archive(self.path,5,1)
        r=build(self.path,DAY,now=NOW)
        self.assertEqual(r["swing_formal_count"],1);self.assertTrue(r["rows"][0]["selected_unchanged"])
    def test_future_and_expired(self):
        for x in (evidence(observed_at="2026-12-24T08:36:00+09:00"),
                  evidence(valid_until="2026-12-24T08:35:00+09:00"),
                  evidence(business_observed_at="2026-12-24T08:36:00+09:00")):
            self.assertEqual(aggregate([x],CUT,"000001")["tag"],"UNKNOWN")
    def test_missing_and_bare_claim(self):
        for x in (evidence(published_at="2026-12-24"),evidence(original_content_verified=False),
                  evidence(business_link_verified=False),evidence(source_kind="GDELT")):
            self.assertEqual(aggregate([x],CUT,"000001")["tag"],"UNKNOWN")
    def test_dedup_and_conflict(self):
        r=aggregate([evidence(),evidence(source_url="https://example.org/duplicate")],CUT,"000001")
        self.assertEqual((r["event_count"],r["tag"]),(1,"TAILWIND"))
        self.assertEqual(aggregate([evidence(),evidence(tag="HEADWIND")],CUT,"000001")["tag"],"UNKNOWN")
    def test_no_new_gate_even_on_negative(self):
        r=build(self.path,DAY,rows=[evidence(tag="HEADWIND")],now=NOW)
        self.assertEqual(r["rows"][0]["catalyst"]["tag"],"HEADWIND")
        self.assertEqual(r["rows"][0]["technical_rank"],1)
    def test_late_macro_and_gdelt(self):
        for kind, schema, k in (("macro","C3_K100_GLOBAL_MACRO_US_EQUITIES_V618_RESEARCH","generated_at_kst"),
                                ("gdelt","global_sector_discovery_v1","collected_at_utc")):
            r=check_snapshot(kind,dict(schema=schema,**{k:"2026-12-24T12:00:00+09:00"}),CUT)
            self.assertEqual(r["status"],"AFTER_CUTOFF");self.assertEqual(r["observations"],[])
    def test_dart_date_only_and_rss(self):
        notes=[[],[["000001","corp","fixture","title","20261223000001"]]]
        r=check_snapshot("dart",adapt_dart(notes,{"observed_at":"2026-12-24T08:00:00+09:00"}),CUT)
        self.assertEqual(r["tag"],"UNKNOWN");self.assertEqual(len(r["observations"]),1)
        r=check_snapshot("rss",adapt_rss({"schema":"C3_DAILY_20K_FULL_MARKET_AND_NEWS_V1",
               "run_kst":"2026-12-24T08:00:00+09:00"},[{"title":"x","url":"https://example.com","published_at":"2026-12-24T08:40:00+09:00"}]),CUT)
        self.assertFalse(r["observations"])
    def test_reply_distinct_and_edited(self):
        r=build(self.path,DAY,now=NOW)
        packet=r["collaboration"]["request_id"]
        row=dict(role="Muse",code="000001",app_id=APP["Muse"],packet_id=packet,edited=False,
                 receipt_verified=True,posted_at=NOW.isoformat(),source_cutoff=CUT.isoformat(),tag="TAILWIND")
        r=build(self.path,DAY,replies=[row],verified_apps=APP,now=NOW)
        self.assertEqual(r["rows"][0]["role_reviews"]["Muse"]["status"],"RECEIPT_ATTESTED_CONTENT_UNVERIFIED")
        self.assertEqual(r["rows"][0]["role_reviews"]["Muse"]["tag"],"UNKNOWN")
        row["edited"]=True
        self.assertEqual(build(self.path,DAY,replies=[row],verified_apps=APP,now=NOW)["rows"][0]["role_reviews"]["Muse"]["status"],"UNVERIFIED")
    def test_outcomes_delayed_and_immutable(self):
        r=build(self.path,DAY,now=NOW)
        days=["20261223","20261224","20261228","20261229","20261230","20270104","20270105","20270106","20270107","20270108","20270111"]
        data={"000001":{d:100+i for i,d in enumerate(days)}}
        inputs=dict(schema="catalyst-krx-official-closes-v1",regular_session_certified=True,
            source_sha256="a"*64,observed_at="2026-12-24T15:29:59+09:00",sessions=days,closes=data)
        self.assertEqual(build_ledger(r,inputs)["results"],{})
        inputs["observed_at"]="2027-01-11T16:00:00+09:00"
        result=build_ledger(r,inputs)
        self.assertEqual(set(result["results"]),{"000001:1","000001:3","000001:5","000001:10"})
        self.assertEqual(build_ledger(r,inputs,result),result)
        inputs["closes"]["000001"]["20261224"]=999
        with self.assertRaisesRegex(ValueError,"IMMUTABLE_OUTCOME_CONFLICT"):build_ledger(r,inputs,result)
    def test_late_replay_not_prospective(self):
        r=build(self.path,DAY,now=datetime.fromisoformat("2026-12-24T09:01:00+09:00"))
        with self.assertRaisesRegex(ValueError,"REPLAY_NOT_PROSPECTIVE"):
            performance(r,{},[DAY,"20261224"],observed_at="2026-12-24T16:00:00+09:00")
    def test_bad_date_or_receipt(self):
        with self.assertRaises(ValueError):build(self.path,"20261222",now=NOW)
        p=Path(self.tmp.name)/"bad.zip"
        with zipfile.ZipFile(self.path) as a,zipfile.ZipFile(p,"w") as b:
            for n in a.namelist():
                if not n.endswith("outcome.json"):b.writestr(n,a.read(n))
        with self.assertRaisesRegex(ValueError,"DELIVERY_NOT_UNIQUELY_VERIFIED"):build(p,DAY,now=NOW)

if __name__=="__main__":unittest.main()
