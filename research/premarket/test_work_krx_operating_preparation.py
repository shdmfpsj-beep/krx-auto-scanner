from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
import json
import sys

from nextgen_resume_source import approved_capture_start
from work_krx_run_mode import mode
from work_krx_public_evidence import statement, export
from work_krx_financial_resume import digest
from work_krx_checkpoint import work_pins, BRANCH, WORKFLOW, ANCHOR_RUN, ANCHOR_ARTIFACT, ANCHOR_DIGEST
from c3_source_archive import ENDPOINTS

class CapturePolicy(TestCase):
    def test_weekend_boundary(self):
        cal=Mock()
        cal.is_session.side_effect=lambda d:d in ('2026-12-10','2026-12-11')
        with patch.dict(sys.modules,{'exchange_calendars':Mock(get_calendar=Mock(return_value=cal))}):
            self.assertEqual(approved_capture_start('20261210').isoformat(),'2026-12-11T08:00:00+09:00')
            self.assertEqual(approved_capture_start('20261211').isoformat(),'2026-12-12T08:00:00+09:00')
            cal.next_session.assert_not_called()
            with self.assertRaisesRegex(ValueError,'NOT_TRADING_SESSION'):
                approved_capture_start('20261212')
            with self.assertRaisesRegex(ValueError,'INVALID_CAPTURE_DATE'):
                approved_capture_start('2026-12-11')
    def test_run_mode(self):
        self.assertEqual(mode('push',{'head_commit':{'message':'ordinary code audit'}}),(False,'20261210'))
        self.assertEqual(mode('push',{'head_commit':{'message':'Work: validate source 20261211'}}),(True,'20261211'))
        self.assertEqual(mode('push',{'head_commit':{'message':'Work: validate source 20261211\nextra'}}),(False,'20261210'))
        self.assertEqual(mode('workflow_dispatch',{'inputs':{'asof':'20261211'}}),(True,'20261211'))
        with self.assertRaises(ValueError): mode('workflow_dispatch',{'inputs':{'asof':'20261211\nX=1'}})
        with self.assertRaises(ValueError): mode('push',{'head_commit':{'message':'Work: validate source 20261311'}})
    def test_anchor_after_audit_pushes(self):
        from zipfile import ZipFile
        now=datetime.fromisoformat('2026-12-12T08:05:00+09:00')
        def run(i):
            return dict(id=i,workflow_id=8,path=WORKFLOW,head_branch=BRANCH,
              repository={'full_name':'shdmfpsj-beep/krx-auto-scanner'},
              head_repository={'full_name':'shdmfpsj-beep/krx-auto-scanner'},
              head_sha='a'*40,event='push',status='completed',created_at='2026-12-11T00:00:00Z')
        item=dict(id=ANCHOR_ARTIFACT,name=f'c3-work-krx-checkpoint-{ANCHOR_RUN}-1',expired=False,
                  workflow_run=dict(id=ANCHOR_RUN,head_sha='a'*40,head_branch=BRANCH),
                  created_at='2026-12-11T00:00:00Z',expires_at='2027-01-10T00:00:00Z',digest=ANCHOR_DIGEST)
        def call(path):
            if path==f'actions/runs/{ANCHOR_RUN}': return run(ANCHOR_RUN)
            if 'workflows/' in path: return {'workflow_runs':[run(i) for i in range(100,120)]}
            if path.startswith(f'actions/runs/{ANCHOR_RUN}/artifacts'): return {'artifacts':[item]}
            if '/artifacts' in path: return {'artifacts':[]}
            return run(999)
        with TemporaryDirectory() as td:
            p=Path(td)/'anchor.zip'
            with ZipFile(p,'w') as z:z.writestr('receipt.json',json.dumps({'asof':'20261210'}))
            with patch('work_krx_checkpoint.expected_sessions',return_value=['20261210','20261211']),patch('work_krx_checkpoint.inspect',return_value=({'run_id':ANCHOR_RUN,'run_attempt':1,'status':'COMPLETE'},{('20261210',ENDPOINTS['KOSPI']):[None,None,None,'a']})):
                pins=work_pins(Mock(call=call),'20261211',now,lambda _:p,999,1)
            self.assertEqual([pin[3] for pin in pins],[str(ANCHOR_ARTIFACT)])

class PublicEvidence(TestCase):
    def setUp(self):
        self.receipt='20260301000001'
        row=dict(rcept_no=self.receipt,sj_div='BS',account_id='ifrs-full_IssuedCapital',currency='KRW',thstrm_amount='123400',secret_field='never')
        payload=dict(status='000',list=[row,dict(row,account_id='not_whitelisted')])
        self.record=dict(identity=dict(endpoint='fnlttSinglAcntAll.json',receipt=self.receipt,
                    params=dict(corp_code='12345678',fs_div='CFS',reprt_code='11011',crtfc_key='never')),
                    sha256=digest(payload),payload=payload,observed_at='2026-12-11T00:00:00+00:00')
        self.row=dict(ticker='123456',corp_code='12345678',statement_division='CFS',
                 decision_basis=dict(source_validated=True,annual_sha256=digest(payload)),
                 annual_receipt_no=self.receipt,filing_date='2026-03-01')
        self.cutoff=datetime.fromisoformat('2026-12-11T01:00:00+00:00')
    def test_receipt_bound_projection(self):
        doc=statement(self.record,self.row,'annual','20261210',self.cutoff)
        self.assertEqual(doc['issued_capital_krw'],123400)
        self.assertEqual(len(doc['rows']),1)
        self.assertNotIn('never',json.dumps(doc))
    def test_invalid_hash_receipt_and_future_not_accepted(self):
        self.assertIsNone(statement(dict(self.record,sha256='a'*64),self.row,'annual','20261210',self.cutoff))
        self.assertIsNone(statement(self.record,dict(self.row,annual_receipt_no='20260302000001'),'annual','20261210',self.cutoff))
        self.assertIsNone(statement(self.record,self.row,'annual','20261210',datetime.fromisoformat('2026-12-10T00:00:00+00:00')))
    def test_missing_observation_remains_explicitly_unknown(self):
        with TemporaryDirectory() as td:
            root=Path(td); doc=export(dict(asof='20261210',researched=[],excluded=[self.row]),root,root/'evidence.json',self.cutoff)
            self.assertIsNone(doc['rows'][0]['annual'])
            self.assertTrue(doc['independent_raw_verification_required'])
