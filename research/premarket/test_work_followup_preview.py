import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from work_followup_preview import RAW, PROOF, DOTS, NEXTGEN

class PreviewTests(unittest.TestCase):
    def test_cli_provenance_and_mobile_output(self):
        source=dict(asof="20261210",raw_sha256=RAW,proof_sha256=PROOF,dots_commit=DOTS,nextgen_commit=NEXTGEN,
            payloads=120,sessions=60,telegram_sends=0,new_krx_requests=0,new_dart_requests=0,
            trade_approved=False,production_applied=False,status="RESEARCH_HOLD_DATA_INCOMPLETE",top_a=0,top_b=0,
            rows=[dict(code="002790",name="<watch>",ultimate="WATCH",trade_approved=False)],
            independent_watch_rows=[dict(code="035720",name="카카오",trade_approved=False)])
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"work.json"; data=json.dumps(source).encode(); p.write_bytes(data)
            build=Path(__file__).with_name("work_followup_preview.py"); out=Path(temp)/"output"
            args=[sys.executable,str(build),"--work-json",str(p),"--out",str(out),"--comparison-sha256"]
            self.assertNotEqual(subprocess.run(args+["0"*64],capture_output=True).returncode,0)
            self.assertFalse(out.exists())
            subprocess.run(args+[hashlib.sha256(data).hexdigest()],check=True)
            report=(out/"watch-followup.html").read_text()
            self.assertIn("&lt;watch&gt;",report)
            self.assertIn("거래대금·상대강도와 가격 신호의 교차 확인",report)
            self.assertIn("새 지지 구조가 확인될 때까지 관찰",report)
            self.assertIn("같은 근거를 갖춘 비교 집단이 없습니다",report)
            self.assertFalse(json.loads((out/"followup.json").read_text())["trade_approved"])
            data=json.dumps(source|{"asof":"20261211"}).encode(); p.write_bytes(data)
            self.assertNotEqual(subprocess.run(args+[hashlib.sha256(data).hexdigest()],capture_output=True).returncode,0)
