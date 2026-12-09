from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from krx_historical_ohlc_check import SCREEN_URL, digest, load_comparison, price_row, reconcile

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

    def test_actual_hashed_export_parsed_and_capture_binds_query(self):
        with TemporaryDirectory() as d:
            raw,meta=Path(d)/'original.csv',Path(d)/'capture.json'
            header='종목코드,시장구분,시가,고가,저가,종가\n'
            line='000001,KOSDAQ GLOBAL,10,12,9,11\n'
            raw.write_bytes((header+line).encode('cp949'))
            def read(**changes):
                m={'source_url':SCREEN_URL,'query_date':'20261208','query_market':'ALL',
                   'payload_sha256':digest(raw),'observed_at':'2026-12-09T08:05+09:00'}|changes
                meta.write_text(json.dumps(m))
                return load_comparison(raw,digest(raw),'20261208',date(2026,12,9),meta,digest(meta))
            self.assertEqual(read()[0],{('KOSDAQ','000001'):(10,12,9,11)})
            for changes,reason in [
                ({'query_date':'20261209'},'QUERY_OR_PAYLOAD'),
                ({'source_url':'https://example.com'},'QUERY_OR_PAYLOAD'),
                ({'query_market':'KOSPI'},'QUERY_OR_PAYLOAD'),
                ({'payload_sha256':'mismatch'},'QUERY_OR_PAYLOAD'),
                ({'observed_at':'2026-12-09T07:59+09:00'},'AFTER_0800')]:
                with self.subTest(changes=changes), self.assertRaisesRegex(ValueError,reason):
                    read(**changes)
            with self.assertRaisesRegex(ValueError,'CAPTURE_DIGEST'):
                load_comparison(raw,digest(raw),'20261208',date(2026,12,9),meta,'x')
            with self.assertRaisesRegex(ValueError,'EXPORT_DIGEST'):
                load_comparison(raw,'x','20261208',date(2026,12,9),meta,digest(meta))
            raw.write_text(header)
            with self.assertRaisesRegex(ValueError,'EMPTY'):
                read()
            raw.write_text(header+line+'000001,KOSDAQ,10,12,9,11\n')
            with self.assertRaisesRegex(ValueError,'DUPLICATE'):
                read()
            raw.write_text('session,market,code,open,high,low,close\n20261208,KOSDAQ,000001,10,12,9,11\n')
            with self.assertRaisesRegex(ValueError,'HEADERS'):
                read()
