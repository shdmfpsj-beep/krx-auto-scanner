import unittest
from datetime import date,timedelta
from work_krx_mobile_png import growth,validate_bars

class MobileChart(unittest.TestCase):
    def bars(self):
        return [dict(date=(date(2026,10,12)+timedelta(days=i)).strftime('%Y%m%d'),open=100,high=102,low=98,close=101,volume=20) for i in range(60)]
    def test_valid(self):
        validate_bars(self.bars(),'20261210')
    def test_wrong_date(self):
        with self.assertRaisesRegex(ValueError,'WINDOW'):validate_bars(self.bars(),'20261211')
    def test_duplicate_date(self):
        b=self.bars();b[1]['date']=b[0]['date']
        with self.assertRaisesRegex(ValueError,'WINDOW'):validate_bars(b,'20261210')
    def test_impossible_price(self):
        b=self.bars();b[0]['high']=90
        with self.assertRaisesRegex(ValueError,'VALUE'):validate_bars(b,'20261210')
    def test_growth_evidence(self):
        rec='20260323000620';digest='a'*64
        row=dict(annual_receipt_no=rec,filing_date='2026-03-23',decision_basis=dict(source_validated=True,annual_sha256=digest),
                 source_observations=[dict(sha256=digest,expected_receipt=rec,returned_receipts=[rec])],
                 annual_trend=dict(revenue=150,previous_revenue=100,operating_profit=30,previous_operating_profit=20))
        self.assertEqual(growth(row,'20261210'),(50,50,20))
        self.assertIsNone(growth(row,'20260301'))
        row['source_observations'][0]['returned_receipts']=[]
        self.assertIsNone(growth(row,'20261210'))
