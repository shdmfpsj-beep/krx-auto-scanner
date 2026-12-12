import json
from datetime import date,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from audit_work_history_scope import audit, RECEIPTS, LEDGER


class HistoryScopeTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.main,self.work=[Path(tmp.name)/n for n in ('main','work')]
        start=date(2026,11,11)
        self.days=[(start+timedelta(days=i)).strftime('%Y%m%d') for i in range(21)]
        for root in (self.main,self.work):
            (root/RECEIPTS).mkdir(parents=True)
            (root/LEDGER).parent.mkdir(parents=True)
            (root/LEDGER).write_text('{"positions":{}}')

    def receipt(self,root,i=-2,asof=None):
        d=self.days[i]
        (root/RECEIPTS/(d+'.json')).write_text(json.dumps(
            {'asof':asof or d,'selected_codes':['002790'],'status':'RESERVED_BEFORE_SEND'}))

    def compare(self):
        return audit(self.days[-1],self.days,self.main,self.work)

    def test_missing_reserved_receipt_is_a_missed_block(self):
        self.receipt(self.main)
        self.assertEqual(self.compare()['missed_blocks'],['002790'])
        self.assertFalse(self.compare()['snapshots_match'])

    def test_matched_does_not_clear_scope(self):
        self.receipt(self.main)
        self.receipt(self.work)
        self.assertTrue(self.compare()['snapshots_match'])
        self.assertFalse(self.compare()['duplicate_scope_verified'])

    def test_asof_session_does_not_count(self):
        self.receipt(self.main,-1)
        self.assertTrue(self.compare()['snapshots_match'])

    def test_filename_and_declared_date_must_match(self):
        self.receipt(self.work,asof=self.days[-3])
        with self.assertRaisesRegex(ValueError,'BAD_RECEIPT_DATE_OR_CODES'):
            self.compare()

    def test_ledger_only_deviation_is_detected(self):
        (self.main/LEDGER).write_text(json.dumps({'positions':{'one':{'plan':{
            'ticker':'002790','selection_date':self.days[-2]}}}}))
        self.assertFalse(self.compare()['ledger_bytes_match'])
        self.assertEqual(self.compare()['missed_blocks'],['002790'])
