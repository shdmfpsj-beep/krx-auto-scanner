import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from c3_source_archive import LiveKRX

DAY = "20261201"
ENDPOINT = "stk_bydd_trd"

def rows(n=500, day=DAY):
    return [dict(BAS_DD=day,MKT_NM="KOSPI",ISU_CD=f"{i:06d}",ISU_NM="test",
        TDD_OPNPRC="100",TDD_HGPRC="110",TDD_LWPRC="90",TDD_CLSPRC="105",
        ACC_TRDVOL="10",ACC_TRDVAL="1050") for i in range(n)]

class Response:
    status=200
    headers={"Content-Type":"application/json"}
    def __init__(self, data): self.data=data
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self,*args): return json.dumps({"OutBlock_1":self.data}).encode()

class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.diag={"requests":[]}
        self.delays=[]
    def provider(self, events):
        events=iter(events)
        def opener(request,timeout):
            self.assertEqual(timeout,45)
            event=next(events)
            if isinstance(event,Exception): raise event
            return Response(event)
        return LiveKRX("test",self.root,self.diag,opener,self.delays.append)
    def test_empty_then_partial_then_success(self):
        self.assertEqual(len(self.provider([[],rows(1),rows()]).fetch(DAY,ENDPOINT)),500)
        self.assertEqual(self.delays,[10,30])
        self.assertEqual(len(list((self.root/"rejected").iterdir())),2)
        self.assertTrue((self.root/(ENDPOINT+"_"+DAY+".json")).exists())
    def test_timeout_then_success(self):
        self.assertEqual(len(self.provider([TimeoutError(),rows()]).fetch(DAY,ENDPOINT)),500)
        self.assertEqual(self.delays,[10])
    def test_permanent_empty(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_MARKET_MISSING"):
            self.provider([[],[],[],[]]).fetch(DAY,ENDPOINT)
        self.assertEqual(self.delays,[10,30,60])
        self.assertFalse((self.root/(ENDPOINT+"_"+DAY+".json")).exists())
    def test_permanent_timeout(self):
        with self.assertRaisesRegex(ValueError,"KRX_TRANSPORT_TimeoutError"):
            self.provider([TimeoutError() for _ in range(4)]).fetch(DAY,ENDPOINT)
        self.assertEqual(self.delays,[10,30,60])
    def test_wrong_date_fails_closed(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_ROW_DATE_MISMATCH"):
            self.provider([rows(day="20261130")]).fetch(DAY,ENDPOINT)
        self.assertEqual(self.delays,[])
    def test_auth_failure_not_retried(self):
        with self.assertRaisesRegex(ValueError,"KRX_HTTP_403"):
            self.provider([urllib.error.HTTPError("https://example.invalid",403,"",{},None)]).fetch(DAY,ENDPOINT)
        self.assertEqual(self.delays,[])

if __name__=="__main__":
    unittest.main()
