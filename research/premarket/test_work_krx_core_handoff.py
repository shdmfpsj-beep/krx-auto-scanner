import unittest
from work_krx_core_handoff import normalize, handoff, identity, archived, fetch, ASOF

ISSUER=dict(ticker='439260',name='test',corp_code='00182696',annual_receipt_no='20260323000620',
            interim_receipt_no='20261116000490', statement_division='CFS',financial_verdict='REVIEW_REQUIRED')
BASE=dict(stock_code='439260',rcept_no='20260323000620',fs_div='CFS',bsns_year='2025',
          reprt_code='11011',currency='KRW')
def row(name='자본금',amount='100',**kwargs):
    return BASE|dict(account_nm=name,thstrm_amount=amount,sj_div='BS')|kwargs
class Handoff(unittest.TestCase):
    def test_exact_receipt_cfs(self):
        self.assertEqual(normalize(ISSUER,'annual',dict(status='000',list=[row(),row(amount='200',fs_div='OFS')]))['values_krw'],{'issued_capital':100})
    def test_conflict_or_different_receipt(self):
        self.assertIsNone(normalize(ISSUER,'annual',dict(status='000',list=[row(),row(amount='200')])))
        self.assertIsNone(normalize(ISSUER,'annual',dict(status='000',list=[row(rcept_no='20261211000001')])))
    def test_reject_nonpublic_and_wrong_currency(self):
        self.assertIsNone(normalize(ISSUER,'annual',dict(status='000',list=[row(currency='USD'),row(corp_code='99999999')])))
        r=normalize(ISSUER,'annual',dict(status='000',list=[row(secret='x',corp_code=ISSUER['corp_code'])]))
        self.assertEqual(r['values_krw'],{'issued_capital':100})
        self.assertNotIn('secret',r['official_rows'][0])
        self.assertNotIn('corp_code',r['official_rows'][0])
    def test_ytd_not_quarter(self):
        r=row(name='매출액',sj_div='IS',rcept_no='20261116000490',bsns_year='2026',reprt_code='11014',
              thstrm_amount='25',thstrm_add_amount='98')
        self.assertEqual(normalize(ISSUER,'interim',dict(status='000',list=[r]))['values_krw'],{'sales':98})
    def test_no_missing_receipt_core_pass(self):
        h=handoff(dict(asof=ASOF,trade_approved=False,researched=[],excluded=[ISSUER]),{}, {}, {})
        self.assertEqual(h['rows'][0]['core_risk_evidence']['status'],'REVIEW_REQUIRED')
        self.assertFalse(h['trade_approved'])
    def test_no_key_no_request(self):
        self.assertEqual(fetch('annual',['00182696'],'')[0]['attempts'],0)
if __name__=='__main__':unittest.main()
