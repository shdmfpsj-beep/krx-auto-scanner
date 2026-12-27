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
                  patch.dict(os.environ,AUTHENTICATED_GPT_APP="ATEST1")]:
            p.start()
            self.addCleanup(p.stop)
        a="20261224"
        self.a=a
        r=dict(code="123456",name="fixture",total=80,selected=False,technical_rank=1,technical_blocks=[],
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
        messages=[dict(ts=root)]
        for i,(role,app) in enumerate(self.roles.items()):
            data=dict(role=role,trigger="AUTO",fingerprint=req["fingerprint"],packet_id=p.get("packet_id",p.get("request_id")),
                      source_cutoff=p.get("cutoff"),rows=[dict(code="123456",tag="UNKNOWN",status="OK",finding="fixture",evidence="PACKET_ONLY")])
            messages.append(dict(ts=f"{self.now.timestamp()+i+1:.6f}",thread_ts=root,app_id=app,text=encoded(data).decode()))
        page=dict(cursor="",slack_data=dict(channel_id=self.channel,message_ts=root,messages=messages,ok=True,has_more=False))
        Path("pages.json").write_bytes(encoded([page]))
        self.now+=timedelta(minutes=21)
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
