import unittest
from work_krx_proof_audit import research_selection, audit

class ResearchHoldTests(unittest.TestCase):
    def setUp(self):
        self.selection=dict(asof='20261210',trade_approved=False,
            operational_status='CASH_NO_ELIGIBLE',selected=[],selection_approval_complete=True)
        self.fin=dict(asof='20261210',trade_approved=False,financial_data_complete=False)
    def test_unverified_cash_becomes_hold(self):
        r=research_selection(self.selection,self.fin)
        self.assertEqual(r['operational_status'],'HOLD_FINANCIAL_UNVERIFIED')
        self.assertEqual(r['native_operational_status'],'CASH_NO_ELIGIBLE')
        self.assertFalse(r['selection_approval_complete'])
        self.assertEqual(self.selection['operational_status'],'CASH_NO_ELIGIBLE')
    def test_verified_cash_unchanged(self):
        r=research_selection(self.selection,{**self.fin,'financial_data_complete':True})
        self.assertEqual(r['operational_status'],'CASH_NO_ELIGIBLE')
    def test_selected_not_overwritten(self):
        r=research_selection({**self.selection,'operational_status':'TOP5_READY','selected':[{'code':'123456'}]},self.fin)
        self.assertEqual(r['operational_status'],'TOP5_READY')
    def test_wrong_date(self):
        with self.assertRaises(ValueError):research_selection(self.selection,{**self.fin,'asof':'20261209'})
    def test_wrong_authorization(self):
        with self.assertRaises(ValueError):research_selection(self.selection,{**self.fin,'trade_approved':True})
    def test_wrong_archive_hash(self):
        with self.assertRaises(ValueError):audit(b'not the pinned archive')
