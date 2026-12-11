import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from work_krx_financial_resume import collect, MODEL, POLICY, digest, identity

DAY='2026-12-11'
RECEIPT=dict(asof='20261210',request_scope='TECHNICAL_INTEREST_POOL_V1',
    candidates=[dict(code='000001',name='A'),dict(code='000002',name='B'),dict(code='000003',name='C')])


class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)
        self.calls=[]
        self.faults={}
        self.day=DAY

    def execute(self,cmd,**kwargs):
        inp=json.loads(Path(cmd[cmd.index('--receipt')+1]).read_text())
        stock=inp['candidates'][0]
        code=stock['code'];self.calls.append(code)
        fault=self.faults.get(code)
        if fault=='timeout':raise subprocess.TimeoutExpired(cmd,kwargs['timeout'])
        result=dict(asof=inp['asof'],model=MODEL,aggregate_policy=POLICY,
            request_scope=inp['request_scope'],financial_observed_on=self.day,
            trade_approved=False,researched=[],excluded=[])
        row=dict(ticker=code,name=stock['name'],financial_model=MODEL,
            financial_verdict='QUALIFIED',financial_risk_gate_pass=True,financial_evidence_complete=True,
            financial_evidence_state='COMPLETE',annual_status='DATED_ANNUAL_RESEARCH_ONLY',
            interim_status='DATED_INTERIM_YTD_RESEARCH_ONLY',filing_date='2026-03-31',
            interim_filing_date='2026-11-14',risk_assessment={'state':'PASS'},
            annual_receipt_no='20260331000001',interim_receipt_no='20261114000001',
            decision_basis={'source_validated':True,'annual_sha256':'a'*64,'interim_sha256':'b'*64},
            quality_100={'score':70,'comparison_signature':['a']},exclusion_reasons=[])
        if fault=='shared':
            result['error']='CORPCODE_URLError'
        elif fault=='identity':
            result['asof']='20261209';result['researched']=[row]
        elif fault=='review':
            row.update(financial_verdict='REVIEW_REQUIRED',financial_evidence_complete=False,financial_risk_gate_pass=False)
            result['excluded']=[row]
        else:result['researched']=[row]
        Path(cmd[cmd.index('--out')+1]).write_text(json.dumps(result))
        return SimpleNamespace(returncode=0)

    def collect(self,receipt=RECEIPT,**kw):
        return collect(receipt,self.path/'work',self.path/'checkpoints',{},Path('bridge'),
            execute=self.execute,day=self.day,**kw)

    def test_timeout_does_not_erase_other_issuers_and_resume(self):
        self.faults={'000002':'timeout'}
        first=self.collect()
        self.assertEqual(self.calls,['000001','000002','000003'])
        self.assertEqual(first['status'],'ERROR')
        self.assertEqual(len(first['researched']),2)
        self.assertFalse(first['financial_data_complete'])
        self.assertFalse(first['trade_approved'])
        self.calls.clear();self.faults={}
        second=self.collect()
        self.assertEqual(self.calls,['000002'])
        self.assertTrue(second['financial_data_complete'])
        self.assertEqual(second['status'],'FINANCIAL_RESEARCH_GATE_PASSED')
        self.assertEqual([x['state'] for x in second['resume_diagnostics']],['REUSED_OBSERVATION','FETCH','REUSED_OBSERVATION'])

    def test_review_is_retried(self):
        self.faults={'000002':'review'}
        self.assertEqual(self.collect()['status'],'REVIEW_REQUIRED')
        self.calls.clear();self.collect()
        self.assertEqual(self.calls,['000002'])

    def test_new_day_or_cohort_not_reused(self):
        self.collect()
        self.day='2026-12-12';self.calls.clear();self.collect()
        self.assertEqual(len(self.calls),3)
        self.calls.clear();self.collect({**RECEIPT,'candidates':RECEIPT['candidates'][:2]})
        self.assertEqual(len(self.calls),2)

    def test_integrity_failure_is_fail_closed(self):
        self.collect()
        path=self.path/'checkpoints'/digest(identity(RECEIPT,DAY))/'000001.json'
        obj=json.loads(path.read_text());obj['sha256']='bad';path.write_text(json.dumps(obj))
        self.calls.clear();result=self.collect()
        self.assertEqual(self.calls,[])
        self.assertEqual(result['error'],'FINANCIAL_CHECKPOINT_INTEGRITY_ERROR')
        self.assertFalse(result['financial_data_complete'])

    def test_global_failure_no_repeated_requests(self):
        self.faults={'000001':'shared'}
        r=self.collect()
        self.assertEqual(self.calls,['000001'])
        self.assertEqual(r['decision_counts']['ERROR'],3)
        self.assertFalse(r['financial_data_complete'])

    def test_wrong_date_fails_closed(self):
        self.faults={'000001':'identity'}
        r=self.collect()
        self.assertEqual(self.calls,['000001'])
        self.assertEqual(r['status'],'ERROR')

    def test_budget_defers_without_faking_cash(self):
        r=self.collect(budget=0)
        self.assertEqual(self.calls,[])
        self.assertEqual(r['decision_counts']['ERROR'],3)
        self.assertEqual(r['status'],'ERROR')

    def test_missing_exact_receipt_not_reused(self):
        self.collect()
        path=self.path/'checkpoints'/digest(identity(RECEIPT,DAY))/'000001.json'
        obj=json.loads(path.read_text())
        obj['result']['researched'][0]['annual_receipt_no']='20260401000001'
        obj['sha256']=digest(obj['result']);path.write_text(json.dumps(obj))
        self.calls.clear();self.collect()
        self.assertEqual(self.calls,['000001'])

    def test_empty_cohort(self):
        r=self.collect({**RECEIPT,'candidates':[]})
        self.assertEqual(r['status'],'NO_CANDIDATES')
        self.assertTrue(r['financial_data_complete'])


if __name__=='__main__':unittest.main()
