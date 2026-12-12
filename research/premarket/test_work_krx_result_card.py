import copy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from work_krx_result_card import build

class ResultCard(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.chart=self.root/'all_candidate_report'; self.chart.mkdir()
        self.now=datetime.fromisoformat('2026-12-11T20:00:00+09:00')
        self.until='2026-12-11T15:30:00+09:00'
        self.hold='HOLD_FINANCIAL_UNVERIFIED'
        self.common=dict(asof='20261210',trade_approved=False)
        self.counts=dict(market_symbols=2770,valid_60_session_symbols=2521,technical_candidates=2,final_top5=0,financial_processed=2,financial_decisions={'REVIEW_REQUIRED':2,'REJECTED_FINANCIAL_RISK':0})
        self.proof=dict(**self.common,operational_status=self.hold,telegram_sends=0,production_applied=False,technical_count=3,duplicate_removed=1,png_verified=3,decision=self.counts,regular_session_certified=False,corporate_actions_certified=False)
        self.sel=dict(**self.common,operational_status=self.hold,selected=[])
        self.near=dict(code='439260',name='대한조선',technical_status='NEAR_ENTRY',financial_verdict='REVIEW_REQUIRED',entry_low=37300,entry_high=38100,stop_ref=36200,risk_pct=100*1900/38100,reasons=['interest_bearing_debt_excluding_leases'])
        self.watch=dict(code='138040',name='메리츠금융지주',technical_status='WATCH',financial_verdict='REVIEW_REQUIRED',reasons=[])
        self.ds=dict(**self.common,operational_status=self.hold,summary=self.counts,candidates=[self.near,self.watch])
        b=b'\x89PNG\r\n\x1a\nfixture'
        (self.chart/'test.png').write_bytes(b)
        m=dict(**self.near,image='test.png',image_sha256=sha256(b).hexdigest(),geometry_validated=True,entry_valid_until=self.until,r1_ref=40650,r2_ref=41850)
        self.manifest=dict(**self.common,entry_valid_until=self.until,selected_codes=[],candidates=[m,{'code':'138040'},{'code':'002790'}])
    def write(self):
        for p,x in [(self.root/'proof.json',self.proof),(self.root/'selection.json',self.sel),(self.root/'candidate_decisions.json',self.ds),(self.chart/'manifest.json',self.manifest)]:
            p.write_text(json.dumps(x))
        return build(self.root,self.now)
    def test_hold_expired_no_watch_or_duplicate(self):
        s=self.write()
        self.assertIn('정상 CASH 아님',s)
        self.assertIn('대한조선',s)
        self.assertIn('유효기간 종료',s)
        self.assertNotIn('메리츠금융지주',s)
        self.assertNotIn('002790',s)
        self.assertEqual(s.count('data:image/png'),1)
    def test_no_geometry_no_card(self):
        self.manifest['candidates'][0]['geometry_validated']=False
        self.assertIn('표시할 적격 연구 가격구간 없음',self.write())
    def test_mixed_dates(self):
        self.sel['asof']='20261211'
        with self.assertRaisesRegex(ValueError,'SCOPE'):self.write()
    def test_hold_cannot_have_selected(self):
        self.sel['selected']=[{'code':'439260'}]
        self.manifest['selected_codes']=['439260']
        self.counts['final_top5']=1
        with self.assertRaisesRegex(ValueError,'RECONCILIATION'):self.write()
    def test_image_hash_mismatch(self):
        (self.chart/'test.png').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'IMAGE_HASH'):self.write()
    def test_open_risk_excess(self):
        self.near['risk_pct']=5.001
        self.manifest['candidates'][0]['risk_pct']=5.001
        self.assertNotIn('data:image/png',self.write())
    def test_research_selected_is_not_trade_approval(self):
        self.proof['operational_status']=self.ds['operational_status']=self.sel['operational_status']='TOP5_READY'
        self.near['financial_verdict']='PASS'
        self.sel['selected']=[{'code':'439260'}]
        self.manifest['selected_codes']=['439260']
        self.counts['final_top5']=1
        s=self.write()
        self.assertIn('TOP5 연구 선정',s)
        self.assertIn('현재 매매 지시 아님',s)
    def test_sent_rejected(self):
        self.proof['telegram_sends']=1
        with self.assertRaisesRegex(ValueError,'NOT_NO_SEND'):self.write()


class KRXIdentity(unittest.TestCase):
    def test_alphanumeric_identity(self):
        from work_krx_result_card import indexed
        self.assertEqual(list(indexed([{'code':'0126Z0'}])), ['0126Z0'])
        for code in ['0126z0','012/Z0','0126Z','0126Z00','０126Z0']:
            with self.assertRaises(ValueError):
                indexed([{'code':code}])
        with self.assertRaises(ValueError):
            indexed([{'code':'0126Z0'}]*2)
