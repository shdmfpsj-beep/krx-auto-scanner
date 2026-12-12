import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from work_krx_minrisk import audit_evidence, disclosures, meritz_statement, validate_replay, classify, ASOF

ISSUER=dict(ticker='138040',corp_code='00860332',requested_annual_receipt_no='20260331004202',requested_interim_receipt_no='20261116002099')
AUD=dict(corp_code='00860332',rcept_no='20260331004202',stlm_dt='2025-12-31',adt_opinion='적정의견',emphs_matter='-',secret='never')
class MinimumRisk(unittest.TestCase):
    def test_audit_no_absence_inference(self):
        a=audit_evidence(ISSUER,dict(status='000',list=[AUD]))
        self.assertEqual(a['state'],'UNMODIFIED_OPINION_OBSERVED')
        self.assertEqual(a['going_concern'],'UNKNOWN')
        self.assertNotIn('secret',a['rows'][0])
        self.assertFalse(a['last_amendment_chain_certified'])
    def test_audit_adverse_or_wrong_filing(self):
        a=audit_evidence(ISSUER,dict(status='000',list=[dict(AUD,adt_opinion='의견거절')]))
        self.assertEqual(a['state'],'ADVERSE_OPINION_OBSERVED')
        self.assertEqual(classify(a,dict(sector_observation='UNKNOWN'),{},[]),'CORE_RISK_OBSERVATION_REQUIRES_REVIEW')
        self.assertEqual(audit_evidence(ISSUER,dict(status='000',list=[dict(AUD,rcept_no='20261213000001')]))['state'],'RECEIPT_OR_PERIOD_MISMATCH')
    def test_date_scope_empty_and_truncated(self):
        with patch('work_krx_minrisk.get',return_value=({'attempts':1},dict(status='013'))):
            d=disclosures('00860332','138040','I','test')
            self.assertTrue(d['complete']);self.assertEqual(d['events'],[])
            self.assertIn('NOT_FULL_NEGATIVE',d['scope'])
        with patch('work_krx_minrisk.get',return_value=({'attempts':1},dict(status='000',list=[],total_count=400,total_page=4))):
            self.assertFalse(disclosures('00860332','138040','B','test')['complete'])
    def test_disclosure_risk_title_not_false_clearance(self):
        event=dict(corp_code='00860332',stock_code='138040',rcept_no='20261209000001',rcept_dt='20261209',report_nm='[정정]회생절차개시신청',secret='never')
        with patch('work_krx_minrisk.get',return_value=({'attempts':1},dict(status='000',list=[event],total_count=1,total_page=1))):
            d=disclosures('00860332','138040','B','test')
            self.assertEqual(d['events'][0]['category'],'RISK_TITLE_REQUIRES_REVIEW');self.assertNotIn('secret',d['events'][0])
        with patch('work_krx_minrisk.get',return_value=({'attempts':1},dict(status='000',list=[dict(event,rcept_dt='20261211')],total_count=1,total_page=1))):
            self.assertFalse(disclosures('00860332','138040','B','test')['complete'])
    def test_meritz_receipt_currency_identity(self):
        row=dict(rcept_no='20260331004202',corp_code='00860332',bsns_year='2025',reprt_code='11011',currency='KRW',fs_div='CFS',sj_div='BS',account_id='ifrs-full_Equity',thstrm_amount='1000')
        d=meritz_statement(ISSUER,'annual',dict(status='000',list=[row]))
        self.assertEqual(d['values_krw'],{'equity':1000})
        self.assertIsNone(meritz_statement(ISSUER,'annual',dict(status='000',list=[dict(row,currency='USD')])))
    def test_guard_actual_no_send_and_expiry(self):
        base=dict(asof=ASOF,trade_approved=False)
        r=dict(base,telegram_sends=0,raw_slots_reused=120)
        s=dict(base,selected=[],signals=[])
        m=dict(base,candidates=[{'code':'138040'}],selected_codes=[],entry_valid_until='2026-12-11T15:30:00+09:00')
        p=dict(base,telegram_sends=0,png_verified=1,duplicate_removed=2)
        now=datetime(2026,12,12,tzinfo=timezone.utc)
        self.assertTrue(validate_replay(r,s,m,p,now)['expired'])
        for args in [(dict(r,telegram_sends=1),s,m,p),(r,dict(s,selected=['138040']),m,p),(r,s,dict(m,candidates=[{'code':'138040'},{'code':'138040'}]),p),(dict(r,asof='20261211'),s,m,p),(r,s,m,dict(p,png_verified=2))]:
            with self.assertRaises(ValueError):validate_replay(*args,now)
    def test_unknown_no_admission(self):
        self.assertEqual(classify(dict(state='UNKNOWN'),dict(sector_observation='UNKNOWN'),{},[]),'REVIEW_REQUIRED')
if __name__=='__main__':unittest.main()
