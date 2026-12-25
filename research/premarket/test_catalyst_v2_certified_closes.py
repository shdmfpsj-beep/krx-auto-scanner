import csv
import io
import json
import tempfile
import unittest
import zipfile
from datetime import datetime,timedelta
from pathlib import Path
from test_global_catalyst_v2 import DAY,NOW,make_archive
from global_catalyst_v2 import encoded,digest
from catalyst_v2_bridge import prepare
from catalyst_v2_day import PrivateDay,freeze
from catalyst_v2_certified_closes import certified_day,accumulate,ENDPOINTS,KRX,CSV

def zipped(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for name,value in files.items():z.writestr(name,value)
    return b.getvalue()

def pair(day,close,seen,wrong=False):
    files={};stream=io.StringIO();writer=csv.writer(stream)
    writer.writerow(["종목코드","종목명","시장구분",*CSV])
    for market,start,n in [("KOSPI",1,500),("KOSDAQ",501,800)]:
        rows=[]
        for i in range(start,start+n):
            code=f"{i:06d}"
            values=[close,close+1,close-1,close,10,close*10]
            rows.append(dict(ISU_CD=code,ISU_NM="fixture",BAS_DD=day,MKT_NM=market,**dict(zip(KRX,values))))
            if wrong and i==1:values[3]+=1
            writer.writerow([code,"fixture",market,*values])
        files[ENDPOINTS[market]+"_"+day+".json"]=encoded({"OutBlock_1":rows})
    raw=zipped(files)
    data=stream.getvalue().encode("cp949")
    receipt=encoded({"trdDd":day,"active_screen":"12001","mktId":"ALL","sha256":digest(data),
                     "count":1300,"observed_at":seen,"source":"MDCSTAT01501","market":"ALL"})
    manifest=encoded({"asof":day,"price_set":digest(raw),"session":{"asof":day,"complete":True,
                      "sha256":digest(data),"download_receipt_sha256":digest(receipt)}})
    return raw,zipped({"manifest.json":manifest,"session.csv":data,digest(receipt):receipt}),files

class CloseAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.archive=Path(self.tmp.name)/"a.zip";make_archive(self.archive)
        self.bundle=prepare(self.archive,DAY,now=NOW)
        self.rec=freeze(PrivateDay(Path(self.tmp.name)/"ledger","20261224"),self.bundle,now=NOW)
        self.base=pair(DAY,100,"2026-12-24T08:10:00+09:00")
        self.future=pair("20261224",110,"2026-12-25T08:10:00+09:00")
        end=datetime.fromisoformat("2026-12-24")
        days=[(end-timedelta(days=i)).strftime("%Y%m%d") for i in range(59,-1,-1)]
        # This is a synthetic calendar, NOT an assertion about actual trading sessions.
        files={e+"_"+d+".json":b"fixture previous session" for d in days for e in ENDPOINTS.values()}
        files.update(self.base[2]);files.update(self.future[2])
        manifest=encoded({"asof":days[-1],"session_dates":days,
                         "files":[{"file":k,"sha256":digest(v)} for k,v in files.items()]})
        self.panel=zipped({"krx_source_manifest.json":manifest,**{"krx_live_attempt/"+k:v for k,v in files.items()}})
        self.pairs={DAY:self.base[:2],"20261224":self.future[:2]}
        self.when="2026-12-25T09:00:00+09:00"
    def tearDown(self):self.tmp.cleanup()
    def test_real_contract_certification_and_outcome_adapter(self):
        r=accumulate(self.rec,self.panel,self.pairs,expected_panel_sha=digest(self.panel),observed_at=self.when)
        self.assertEqual(len(r["results"]),20)
        self.assertAlmostEqual(r["results"]["000001:1"]["return_pct"],10)
        self.assertEqual(r["basis"],"PRIOR_CLOSE_TO_FUTURE_CLOSE_NOT_TRADE_RETURN")
        self.assertEqual(len(r["evidence_batches"]),1)
    def test_session_csv_mismatch_refused(self):
        raw,session,files=pair(DAY,100,"2026-12-24T08:10:00+09:00",wrong=True)
        with self.assertRaisesRegex(ValueError,"SESSION_RAW_MISMATCH"):
            certified_day(DAY,raw,session,{k:digest(v) for k,v in files.items()},observed_at=self.when)
    def test_late_baseline_and_panel_hash_refused(self):
        with self.assertRaisesRegex(ValueError,"PANEL_ARCHIVE_HASH"):
            accumulate(self.rec,self.panel,self.pairs,expected_panel_sha="0"*64,observed_at=self.when)
        rec=dict(self.rec,prospective=False)
        with self.assertRaisesRegex(ValueError,"PROSPECTIVE_FREEZE_REQUIRED"):
            accumulate(rec,self.panel,self.pairs,expected_panel_sha=digest(self.panel),observed_at=self.when)
    def test_future_receipt_unavailable_refused(self):
        raw,session,files=self.future
        with self.assertRaisesRegex(ValueError,"RECEIPT_TIME"):
            certified_day("20261224",raw,session,{k:digest(v) for k,v in files.items()},
                          observed_at="2026-12-24T15:31:00+09:00")

if __name__=="__main__":unittest.main()
