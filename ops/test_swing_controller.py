"""Synthetic transport-boundary test. Does not open any remote services."""
import os, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timedelta
import swing_controller as c
from global_catalyst_v2 import digest, encoded, KST

class Handoff(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir,os.getcwd())
        os.chdir(folder.name)
        self.now=datetime(2026,12,28,8,42,tzinfo=KST)
        self.roles={"GPT":"ATEST1","Muse":"ATEST2","Pickle":"ATEST3"}
        self.channel="CTEST"
        for p in [patch.object(c.live,"CHANNEL",self.channel),patch.object(c.live,"APPS",self.roles),
                  patch.dict(os.environ,AUTHENTICATED_GPT_APP="ATEST1",GPT_ATTRIBUTION_MEMBER="UTEST")]:
            p.start()
            self.addCleanup(p.stop)
        a="20261224"
        self.a=a
        r=dict(code="123456",name="fixture",total=80,selected=False,confirmed_entry=False,technical_rank=1,technical_blocks=[],
               low=99,high=100,stop=95,risk_pct=5,parts=[30,15,15,10,10],targets=[])
        raw=encoded(dict(asof=a,expiry="2026-12-28T15:30:00+09:00",orders_enabled=False,trade_approved=False,
                    stats=dict(top=0,technical_top=1,technical_eligible=1),candidates=[r],audit=[r]))
        path=f"delivery/swing-charts/{a}-aaaaaaaaaaaaaaaa/"
        with zipfile.ZipFile("swing.zip","w") as z:
            z.writestr(a+"/review.json",raw)
            z.writestr(a+"/r_123456.png",b"png")
            z.writestr(path+"claim.json",encoded(dict(asof=a,review_sha256=digest(raw),photos=[digest(b"png")])))
            z.writestr(path+"outcome.json",encoded(dict(status="DELIVERED",photos=1,message_ids=[1])))
        self.packet=c.current_packet("swing.zip",self.now)
        t="2026-12-28T08:30:00+09:00"
        rows=[dict(kind=k,status="MISSING") for k in ("macro","gdelt","rss","dart")]
        rows[2].update(status="BACKGROUND_ONLY",archive_sha256="a"*64,observation_count=1,
                       collection_observed_at=t,artifact_created_at=t,artifact_updated_at=t,run_completed_at=t)
        self.data=dict(audit=dict(schema="catalyst-v2-source-availability-v1",trade_date=c.live.TRIAL,
            cutoff="2026-12-28T08:35:00+09:00",checked_at=t.replace("30","39"),orders_enabled=False,
            delivery_authorized=False,sources=rows),macro=[])
        self.two=dict(schema=c.live.SCHEMA,revision=0,days={})
        self.one=c.daily.ledger()
    def runstep(self,action):
        v="one" if action.startswith("v1") else "two"
        with patch.object(c,"datetime") as dt:
            dt.now.return_value=self.now
            st,x=c.transition(action,getattr(self,v),self.packet,self.now)
        setattr(self,v,x)
        return st
    def post(self,v):
        root=f"{self.now.timestamp()+1:.6f}"
        self.now+=timedelta(seconds=2)
        Path("receipt.json").write_bytes(encoded(dict(ts=root,channel=self.channel,channel_verified=True,ok=True)))
        self.runstep(v+"-posted")
        req=(self.one["days"][self.a]["request"] if v=="v1" else self.two["days"][c.live.TRIAL]["freeze"]["bundle"]["request"])
        p=req["payload"]
        suffix=" *다음을 사용하여 보냄* <@UTEST>"
        messages=[dict(ts=root,thread_ts=root,app_id=self.roles["GPT"],text=c.plain(req)+suffix)]
        for i,(role,app) in enumerate(self.roles.items()):
            data=dict(role=role,trigger="AUTO",fingerprint=req["fingerprint"],packet_id=p.get("packet_id",p.get("request_id")),
                      source_cutoff=p.get("cutoff"),rows=[dict(code="123456",tag="UNKNOWN",status="OK",finding="fixture",evidence="PACKET_ONLY")])
            messages.append(dict(ts=f"{self.now.timestamp()+i+1:.6f}",thread_ts=root,app_id=app,text=encoded(data).decode()+(suffix if role=="GPT" else "")))
        page=dict(cursor="",slack_data=dict(channel_id=self.channel,message_ts=root,messages=messages,ok=True,has_more=False))
        Path("pages.json").write_bytes(encoded([page]))
        self.now+=timedelta(minutes=1)
        return page
    def test_full(self):
        self.runstep("v1-claim")
        with self.assertRaises(ValueError):self.runstep("v1-claim")
        Path("background.json").write_bytes(encoded(self.data))
        self.runstep("v2-freeze")
        page=self.post("v1")
        self.runstep("v1-ready")
        with self.assertRaises(ValueError):
            c.thread([dict(page,cursor="bad")],self.channel,page["slack_data"]["message_ts"])
        one=self.one["days"][self.a]
        self.assertTrue(all(r["status"]=="RECEIVED" for r in one["report"]["results"].values()))
        Path("v1.json").write_bytes(encoded(self.one))
        with self.assertRaises(ValueError):self.runstep("v2-claim")
        one.update(state="DELIVERED",delivery=dict(message_id=42))
        Path("v1.json").write_bytes(encoded(self.one))
        self.runstep("v2-claim")
        page=self.post("v2")
        prior=self.two
        message=page["slack_data"]["messages"][-1]
        message["edited"]={"ts":message["ts"]}
        Path("pages.json").write_bytes(encoded([page]))
        self.now=self.now.replace(minute=54)
        self.runstep("v2-collect")
        Path("gpt.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"MISSING_AUTO"):self.runstep("v2-final")
        self.two=prior
        del message["edited"]
        Path("pages.json").write_bytes(encoded([page]))
        self.runstep("v2-collect")
        d=self.two["days"][c.live.TRIAL]
        req=d["freeze"]["bundle"]["request"]
        Path("gpt.json").write_bytes(encoded(dict(fingerprint=req["fingerprint"],request_id=req["payload"]["request_id"],
            replies_sha256=digest(encoded(d["replies"]["received"])),summary="근거 부족")))
        self.assertEqual("READY",self.runstep("v2-final"))
        self.assertIn("123456 UNKNOWN",self.two["days"][c.live.TRIAL]["synthesis"]["message"])
        with self.assertRaises(ValueError):self.runstep("v2-final")
    def test_late(self):
        self.data["audit"]["sources"][2]["artifact_updated_at"]=self.now.isoformat()
        Path("background.json").write_bytes(encoded(self.data))
        with self.assertRaisesRegex(ValueError,"LATE"):self.runstep("v2-freeze")
        self.now+=timedelta(hours=1)
        with self.assertRaisesRegex(ValueError,"PREOPEN"):self.runstep("v2-freeze")
        with self.assertRaises(ValueError):c.current_packet("swing.zip",self.now+timedelta(days=1))

    def test_track(self):
        import io, track_trial as track
        from catalyst_v2_certified_closes import KRX,CSV,ENDPOINTS
        Path("background.json").write_bytes(encoded(self.data))
        self.runstep("v2-freeze")
        def zipped(files):
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,"w") as z:
                for k,v in files.items():z.writestr(k,v)
            return stream.getvalue()
        days=["20261224","20261228","20261229","20261230","20270104","20270105",
              "20270106","20270107","20270108","20270111","20270112","20270113"]
        files={}
        with zipfile.ZipFile("swing.zip","a") as z:
            for d,n in zip(days[1:],days[2:]):
                expiry=datetime.strptime(n,"%Y%m%d").replace(hour=15,tzinfo=KST)
                z.writestr(d+"/review.json",encoded(dict(asof=d,expiry=expiry.isoformat(),orders_enabled=False)))
        for h in (0,1,3,5,10):
            d=days[h]
            rawfiles={}
            csv=[",".join(["시장구분","종목코드",*CSV])]
            for market,ep in ENDPOINTS.items():
                rows=[]
                for i in range(800):
                    code=str((123456 if market=="KOSPI" else 223456)+i)
                    values=[100,112,99,100+h,1000,100000]
                    rows.append(dict(BAS_DD=d,MKT_NM=market,ISU_CD=code,ISU_NM="fixture",**dict(zip(KRX,values))))
                    csv.append(",".join([market,code,*map(str,values)]))
                rawfiles[f"{ep}_{d}.json"]=encoded(dict(OutBlock_1=rows))
            raw=zipped(rawfiles)
            body="\n".join(csv).encode("cp949")
            receipt=encoded(dict(trdDd=d,active_screen="12001",mktId="ALL",source="MDCSTAT01501",
                                 market="ALL",observed_at="2027-01-13T08:45:00+09:00",sha256=digest(body),count=1600))
            meta=dict(asof=d,price_set=digest(raw),session=dict(asof=d,complete=True,download_receipt_sha256=digest(receipt),sha256=digest(body)))
            files["SWING_RAW_"+d+".zip"]=raw
            files["KRX_session_"+d+".zip"]=zipped({"manifest.json":encoded(meta),"session.csv":body,digest(receipt):receipt})
        inputs=zipped(files)
        day=c.live.SharedDay(c.live.TRIAL,lambda:self.two,lambda s:setattr(self,"two",s))
        with zipfile.ZipFile(io.BytesIO(inputs)) as src,zipfile.ZipFile("swing.zip") as res,patch.dict(
                os.environ,INPUTS_SHA256=digest(inputs),RESULTS_SHA256=digest(Path("swing.zip").read_bytes())):
            when=datetime(2027,1,13,10,tzinfo=KST)
            key=track.observations(day,src,res,when)
            self.assertEqual(len(day.read(key)["results"]),4)
            self.assertAlmostEqual(day.read(key)["results"]["123456:10"]["return_pct"],10)
            self.assertEqual(track.observations(day,src,res,when),"DUPLICATE_BLOCKED")

    def start_parallel(self):
        self.runstep("v1-claim")
        Path("background.json").write_bytes(encoded(self.data))
        self.runstep("v2-freeze")
        self.page1=self.post("v1")
        Path("v1.json").write_bytes(encoded(self.one))
        Path("v1-pages.json").write_bytes(encoded([self.page1]))
        self.assertEqual(self.runstep("v2-parallel"),"POST_CLAIMED")
        self.page2=self.post("v2")

    def ready_one(self):
        Path("pages.json").write_bytes(encoded([self.page1]))
        self.assertEqual(self.runstep("v1-ready"),"READY")
        item=self.one["days"][self.a]
        self.assertTrue(item["early_complete"])
        self.assertNotEqual(item["deadline_ts"],item["max_deadline_ts"])
        Path("v1.json").write_bytes(encoded(self.one))

    def ready_two(self):
        Path("pages.json").write_bytes(encoded([self.page2]))
        self.runstep("v2-collect")
        d=self.two["days"][c.live.TRIAL]
        self.assertTrue(d["replies"]["early_complete"])
        req=d["freeze"]["bundle"]["request"]
        Path("gpt.json").write_bytes(encoded(dict(fingerprint=req["fingerprint"],request_id=req["payload"]["request_id"],
           replies_sha256=digest(encoded(d["replies"]["received"])),summary="공시 근거 미확인")))

    def delivered(self):
        self.one["days"][self.a].update(state="DELIVERED",delivery=dict(message_id=29))
        Path("v1.json").write_bytes(encoded(self.one))

    def test_parallel_before_open(self):
        self.start_parallel()
        self.now=self.now.replace(minute=48)
        self.ready_one()
        self.ready_two()
        with self.assertRaisesRegex(ValueError,"V1_RECEIPT_CHANGED"):self.runstep("v2-final")
        self.delivered()
        self.now=self.now.replace(minute=54)
        self.assertEqual("READY",self.runstep("v2-final"))
        with self.assertRaisesRegex(ValueError,"TERMINAL"):self.runstep("v2-final")

    def test_parallel_duplicate_and_partial(self):
        self.start_parallel()
        with self.assertRaisesRegex(ValueError,"TERMINAL"):self.runstep("v2-parallel")
        for action,page in [("v1-ready",self.page1),("v2-collect",self.page2)]:
            for mutation in ("missing","edited","extra","wrong","manual"):
                data=c.deepcopy(page)
                m=data["slack_data"]["messages"]
                if mutation=="missing":m.pop()
                if mutation=="edited":m[-1]["edited"]={"ts":m[-1]["ts"]}
                if mutation=="extra":m.append(dict(m[-1],ts=str(float(m[-1]["ts"])+2)))
                if mutation=="wrong":m[-1]["app_id"]="ABAD"
                if mutation=="manual":m[-1]["text"]=m[-1]["text"].replace("AUTO","MANUAL")
                Path("pages.json").write_bytes(encoded([data]))
                with self.subTest(action=action,mutation=mutation),self.assertRaisesRegex(ValueError,"WAIT"):
                    self.runstep(action)

    def test_changed_after_collect(self):
        self.start_parallel()
        self.ready_one()
        self.delivered()
        self.ready_two()
        self.page1["slack_data"]["messages"][-1]["edited"]={"ts":"1"}
        Path("v1-pages.json").write_bytes(encoded([self.page1]))
        with self.assertRaisesRegex(ValueError,"V1_REPLIES_CHANGED"):self.runstep("v2-final")
        self.page2["slack_data"]["messages"][-1]["edited"]={"ts":"1"}
        Path("pages.json").write_bytes(encoded([self.page2]))
        with self.assertRaisesRegex(ValueError,"WAIT"):self.runstep("v2-final")

    def test_wait_to_preopen_cap(self):
        self.start_parallel()
        self.page1["slack_data"]["messages"].pop()
        Path("pages.json").write_bytes(encoded([self.page1]))
        with self.assertRaisesRegex(ValueError,"WAIT"):self.runstep("v1-ready")
        self.now=self.now.replace(minute=51)
        self.assertEqual("READY",self.runstep("v1-ready"))
        self.assertEqual("UNVERIFIED",self.one["days"][self.a]["report"]["results"]["Pickle"]["status"])

    def test_requires_actual_post(self):
        self.runstep("v1-claim")
        Path("background.json").write_bytes(encoded(self.data))
        self.runstep("v2-freeze")
        Path("v1.json").write_bytes(encoded(self.one))
        with self.assertRaisesRegex(ValueError,"V1_NOT_POSTED"):self.runstep("v2-parallel")
        self.now=self.now.replace(hour=9)
        with self.assertRaisesRegex(ValueError,"PARALLEL_PREOPEN_ONLY"):self.runstep("v2-parallel")


    def test_plain_binding(self):
        self.start_parallel()
        for page, action in [(self.page1,"v1-ready"),(self.page2,"v2-collect")]:
            for field in ["packet_id=", "fingerprint=", "99~100", "UTEST"]:
                altered=c.deepcopy(page)
                root=altered["slack_data"]["messages"][0]
                self.assertIn(field,root["text"])
                self.assertIn(r"\u002e",root["text"])
                root["text"]=root["text"].replace(field,"changed")
                Path("pages.json").write_bytes(encoded([altered]))
                with self.assertRaisesRegex(ValueError,"ROOT_CHANGED"):
                    self.runstep(action)
        req=c.deepcopy(self.one["days"][self.a]["request"])
        req["payload"]["candidates"][0]["parts"][0]+=1
        with self.assertRaisesRegex(ValueError,"REQUEST_FINGERPRINT"):c.plain(req)

    def test_plain_reject_wrong_member(self):
        self.start_parallel()
        for page, action in [(self.page1,"v1-ready"),(self.page2,"v2-collect")]:
            gpt=page["slack_data"]["messages"][1]
            gpt["text"]=gpt["text"].replace("UTEST","UOTHER")
            Path("pages.json").write_bytes(encoded([page]))
            with self.assertRaisesRegex(ValueError,"WAIT"):self.runstep(action)

    def test_plain_late(self):
        self.start_parallel()
        self.now=self.now.replace(minute=54,second=10)
        self.page2["slack_data"]["messages"][2]["ts"]=c.daily.ts(self.now-timedelta(seconds=1))
        Path("pages.json").write_bytes(encoded([self.page2]))
        self.runstep("v2-collect")
        got=self.two["days"][c.live.TRIAL]["replies"]["received"]
        self.assertEqual(got["Muse"]["status"],"UNVERIFIED")
        self.now=self.now.replace(minute=57)
        with self.assertRaisesRegex(ValueError,"FINAL_WINDOW_CLOSED"):self.runstep("v2-final")
