import unittest
from work_ultimate_compare import growth,financial_comparison,archive
from pathlib import Path
import tempfile
class Contract(unittest.TestCase):
    def test_no_source_no_growth(self):
        self.assertEqual(growth({'annual_trend':{'revenue':100,'previous_revenue':50}}),{})
    def test_missing_capital_never_passes(self):
        r=financial_comparison({'financial_verdict':'REVIEW_REQUIRED','risk_assessment':{'mandatory_missing':['interest_bearing_debt_excluding_leases']}})
        self.assertEqual(r['core']['status'],'REVIEW_REQUIRED')
        self.assertIn('interest_bearing_debt_excluding_leases',r['core']['optional_missing'])
        self.assertIn('ANNUAL_CAPITAL_EVIDENCE_MISSING',r['core']['pending'])
        self.assertIn('KRX_RESTRICTION_STATUS_UNVERIFIED',r['core']['pending'])
        self.assertFalse(r['trade_approved'])
    def test_archive_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.zip';p.write_bytes(b'bad')
            with self.assertRaises(ValueError):archive(p,'0'*64)
