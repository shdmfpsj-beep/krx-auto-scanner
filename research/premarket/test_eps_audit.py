from copy import deepcopy
from datetime import datetime
import unittest
from eps_audit import card, verified_eps
from swing_core_finance import payload_hash

class TestEps(unittest.TestCase):
    def setUp(self):
        self.r='20261116000011'
        self.d='20261208'
        self.cut=datetime.fromisoformat('2026-12-09T08:30:00+09:00')
        self.p={'status':'000','list':[{'account_id':'ifrs-full_BasicEarningsLossPerShare',
              'sj_div':'CIS','rcept_no':self.r,'currency':'KRW','corp_code':'00001234',
              'reprt_code':'11014','bsns_year':'2026',
              'thstrm_amount':'1477','frmtrm_q_amount':'906','frmtrm_add_amount':'2669'}]}
        self.e={'sha256':payload_hash(self.p),'observed_at':'2026-11-30T00:00:00+09:00',
                'identity':{'endpoint':'fnlttSinglAcntAll.json','receipt':self.r,'params':{
                    'reprt_code':'11014','corp_code':'00001234','fs_div':'CFS','bsns_year':'2026'}},
                'payload':self.p}
        self.i={'corp_code':'00001234','statement_division':'CFS','interim_receipt_no':self.r,
                'interim_filing_date':'2026-11-16','decision_basis':{
                    'source_validated':True,'interim_sha256':self.e['sha256']}}
    def v(self):
        return verified_eps(self.e,self.i,self.d,self.cut,False)
    def rehash(self):
        self.e['sha256']=payload_hash(self.p)
        self.i['decision_basis']['interim_sha256']=self.e['sha256']

    def test_same_quarter_does_not_use_ytd_or_grant_rank(self):
        x=card({self.e['sha256']:[self.e]},self.i,self.d,self.cut)
        self.assertEqual(x['quarter_evidence']['eps'],(906,1477))
        self.assertAlmostEqual(x['quarter_yoy_pct'],63.02428256)
        self.assertFalse(x['rank_applied'])
        self.p['list'][0]['thstrm_amount']='-966'
        self.rehash()
        x=card({self.e['sha256']:[self.e]},self.i,self.d,self.cut)
        self.assertIsNone(x['quarter_yoy_pct'])
        self.assertEqual(x['quarter_evidence']['eps'],(906,-966))

    def test_future_bytes_and_non_basic_eps_do_not_count(self):
        self.e['observed_at']='2026-12-09T08:30:01+09:00'
        self.assertIsNone(self.v())
        self.e['observed_at']='2026-11-30T00:00:00+09:00'
        self.p['list'][0]['account_id']='ifrs-full_DilutedEarningsLossPerShare'
        self.rehash()
        self.assertIsNone(self.v())

    def test_conflicting_cell_and_unavailable_amendment_fail_closed(self):
        row=deepcopy(self.p['list'][0]);row['thstrm_amount']='1500'
        self.p['list'].append(row);self.rehash()
        self.assertIsNone(self.v())
        self.p['list'].pop();self.rehash()
        self.i['disclosure_version']={'attachment_review_required':True}
        self.assertIsNone(self.v())
