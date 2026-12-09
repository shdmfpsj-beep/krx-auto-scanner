from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from krx_historical_ohlc_check import digest, load_comparison, price_row, reconcile

class TestHistoricalOHLC(unittest.TestCase):
    def test_match_can_never_certify_a_scope(self):
        rows={('KOSPI','000001'):(10,12,9,11),('KOSDAQ','000002'):(8,12,7,11)}
        result=reconcile('20261208', rows, rows)
        self.assertEqual(result['state'],'VALUES_MATCH_EXPORT')
        for field in ('regular_session_certified','corporate_actions_certified','trade_approved','live_delivery'):
            self.assertFalse(result[field])
        self.assertEqual(reconcile('20261208',rows,{})['state'],'REVIEW_REQUIRED')
        self.assertEqual(reconcile('20261208',rows,{**rows,('KOSPI','000001'):(10,12,9,10)})['mismatches'],
                         [['KOSPI','000001']])

    def test_no_execution_rows_are_not_matched_ohlc_or_halt_proof(self):
        self.assertIsNone(price_row(('0','0','0','4200')))
        o={('KOSPI','000001'):None,('KOSDAQ','000002'):(8,12,7,11)}
        d=reconcile('20261208',o,o)
        self.assertEqual((d['state'],d['matched_rows'],d['both_no_executable_ohlc']),('REVIEW_REQUIRED',1,1))

    def test_timing_integrity_and_duplicates(self):
        with TemporaryDirectory() as d:
            p,raw=Path(d)/'day.csv',Path(d)/'original.csv'
            raw.write_bytes(b'independently retained export')
            header='session,market,code,open,high,low,close\n'
            line='20261208,KOSPI,000001,10,12,9,11\n'
            p.write_text(header+line)
            with self.assertRaisesRegex(ValueError,'DIGEST_MISMATCH'):
                load_comparison(p,raw,'x','20261208','2026-12-09T08:05+09:00',date(2026,12,9))
            with self.assertRaisesRegex(ValueError,'AFTER_0800'):
                load_comparison(p,raw,digest(raw),'20261208','2026-12-09T07:59+09:00',date(2026,12,9))
            p.write_text(header+line+line)
            with self.assertRaisesRegex(ValueError,'DUPLICATE'):
                load_comparison(p,raw,digest(raw),'20261208','2026-12-09T08:05+09:00',date(2026,12,9))
