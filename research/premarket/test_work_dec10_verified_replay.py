import unittest
from work_dec10_verified_replay import access,digest,period,yoy

class WorkReplayTests(unittest.TestCase):
    def fixture(self):
        def row(sj,n,c,p):
            begin,end=(('2025.01.01 ~ 2025.12.31','2024.01.01 ~ 2024.12.31') if sj=='IS' else
                       ('2025.12.31 현재','2024.12.31 현재'))
            return dict(stock_code='439260',rcept_no='20260323000620',reprt_code='11011',
                        bsns_year='2025',fs_div='CFS',currency='KRW',sj_div=sj,account_nm=n,
                        thstrm_dt=begin,frmtrm_dt=end,thstrm_amount=str(c),frmtrm_amount=str(p))
        rows=[row('IS','매출액',120,100),row('IS','영업이익',10,-5),
              row('IS','당기순이익',15,5),row('BS','자본총계',110,90),
              row('BS','자본금',50,50)]
        return dict(receipt='20260323000620',filing_date='20260323',statement_division='CFS',
                    period='FY',rows_sha256=digest(rows),official_rows=rows,
                    source_url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260323000620',
                    latest_amendment_chain_verified=False,
                    values_krw=dict(sales=120,operating_profit=10,net_income=15,equity=110,issued_capital=50)), {
                    'annual_receipt_no':'20260323000620','statement_division':'CFS'}
    def test_receipt_finance_is_descriptive_even_with_positive_operating_turnaround(self):
        x,d=self.fixture(); r=period(x,'439260',d,'annual')
        self.assertEqual((r['sales_yoy_pct'],r['annual_roe_total_equity_pct']),(20,15))
        self.assertTrue(r['operating_turnaround'])
        self.assertFalse(r['score_eligible'])
        self.assertIsNone(r['operating_profit_yoy_pct'])
    def test_hash_tamper_and_receipt_identity(self):
        x,d=self.fixture()
        x['official_rows'][0]['stock_code']='000005'
        with self.assertRaisesRegex(ValueError,'IDENTITY'): period(x,'439260',d,'annual')
        x['rows_sha256']=digest(x['official_rows'])
        with self.assertRaisesRegex(ValueError,'ROW'): period(x,'439260',d,'annual')
    def test_comparative_date_mismatch_does_not_generate_growth(self):
        x,d=self.fixture()
        x['official_rows'][0]['frmtrm_dt']='2023.01.01 ~ 2023.12.31'
        x['rows_sha256']=digest(x['official_rows'])
        r=period(x,'439260',d,'annual')
        self.assertIsNone(r['sales_yoy_pct'])
    def test_ordinary_loss_and_invalid_inputs_remain_descriptive(self):
        self.assertIsNone(yoy(5,-5))
        self.assertEqual(yoy(-5,5),-200)
        self.assertIsNone(period(None,'439260',{},'annual'))
    def test_actual_price_not_fill_and_max_five(self):
        self.assertIsNone(access(102,98,100,94,112))
        self.assertEqual(access(102,98,100,95,112)['close_vs_band'],'ABOVE_NEEDS_RETRACE')
        self.assertEqual(access(97,98,100,95,112)['close_vs_band'],'BELOW_NEEDS_RECONFIRMATION')
        self.assertFalse(access(100,98,100,95,112)['fill_confirmed'])
