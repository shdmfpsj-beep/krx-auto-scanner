import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from optional_market_data_audit import ENVELOPE, corpus_fields, provenance_preflight


class TestOptionalMarketData(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.payload=Path(self.tmp.name)/'capture.json'
        self.payload.write_bytes(b'{"synthetic_fixture":true}')
        self.sha=hashlib.sha256(self.payload.read_bytes()).hexdigest()
        self.mainurl='https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd'
        self.flow={'schema':ENVELOPE,'kind':'INVESTOR_FLOW','session':'20261201','code':'000001',
                   'market':'KOSPI','source_url':self.mainurl+'?screenId=MDCSTAT023',
                   'basis':'DAILY_NET_VALUE_KRW','session_scope':'REGULAR_SESSION_ONLY','capture_mode':'CONTEMPORANEOUS_SOURCE_CAPTURE',
                   'observed_at':'2026-12-01T17:00:00+09:00','raw_sha256':self.sha}

    def preflight(self,meta,close='2026-12-01T15:30:00+09:00',cutoff='2026-12-02T08:00:00+09:00',kind='INVESTOR_FLOW'):
        return provenance_preflight(meta,self.payload,self.sha,close,cutoff,kind,'20261201','000001','KOSPI')

    def test_listing_division_and_turnover_are_not_industry_or_flow(self):
        p=Path(self.tmp.name)/'daily.zip'
        with ZipFile(p,'w') as z:
            for ep,m in (('stk','KOSPI'),('ksq','KOSDAQ')):
                z.writestr(f'krx_source/{ep}_bydd_trd_20261201.json',json.dumps({'OutBlock_1':[
                    {'BAS_DD':'20261201','MKT_NM':m,'SECT_TP_NM':'시험용 소속부','ACC_TRDVAL':2000}]}))
        info=corpus_fields(p,hashlib.sha256(p.read_bytes()).hexdigest())
        self.assertTrue(info['listing_division_present_but_not_industry'])
        self.assertEqual(info['industry_field_names_seen_not_verified'],[])
        self.assertEqual(info['investor_field_names_seen_not_verified'],[])

    def test_provenance_preflight_is_only_shape_not_values(self):
        result=self.preflight(self.flow)
        self.assertEqual(result['state'],'PROVENANCE_FORMAT_ONLY_NO_PARSED_VALUE')
        self.assertFalse(result['market_context_used_for_selection'])
        self.assertNotIn('net_buy_krw',result)

    def test_timestamp_cannot_be_imputed_or_after_cutoff_or_before_close(self):
        with self.assertRaisesRegex(ValueError,'AWARE_CAPTURE'):
            self.preflight(self.flow|{'observed_at':'2026-12-01T17:00:00'})
        with self.assertRaisesRegex(ValueError,'OUTSIDE_ALLOWED_WINDOW'):
            self.preflight(self.flow|{'observed_at':'2026-12-02T09:30:00+09:00'})
        with self.assertRaisesRegex(ValueError,'OUTSIDE_ALLOWED_WINDOW'):
            self.preflight(self.flow,close='2026-12-01T17:30:00+09:00')
        with self.assertRaisesRegex(ValueError,'NO_INDEPENDENT_CONTEMPORANEOUS_CAPTURE'):
            self.preflight(self.flow|{'capture_mode':'BACKFILLED_CURRENT_QUERY'})

    def test_market_scope_not_same_as_a_single_stock(self):
        with self.assertRaisesRegex(ValueError,'INVESTOR_SCOPE_OR_UNIT_UNVERIFIED'):
            self.preflight(self.flow|{'source_url':self.mainurl+'?screenId=MDCSTAT022'})
        with self.assertRaisesRegex(ValueError,'UNAPPROVED_SOURCE_LOCATOR'):
            self.preflight(self.flow|{'source_url':'https://example.com/?screenId=MDCSTAT023'})
        with self.assertRaisesRegex(ValueError,'OPTIONAL_CAPTURE_ASOF_OR_SYMBOL_MISMATCH'):
            self.preflight(self.flow|{'session':'20261202'})

    def test_earlier_regular_release_cannot_be_called_final_after_hours(self):
        with self.assertRaisesRegex(ValueError,'FINAL_SCOPE_CAPTURE_PREDATES'):
            self.preflight(self.flow|{'session_scope':'FINAL_WITH_AFTER_HOURS'})
        r=self.preflight(self.flow|{'session_scope':'FINAL_WITH_AFTER_HOURS',
                                    'observed_at':'2026-12-01T20:05:00+09:00'})
        self.assertEqual(r['declared_session_scope'],'FINAL_WITH_AFTER_HOURS')
        self.assertEqual(r['state'],'PROVENANCE_FORMAT_ONLY_NO_PARSED_VALUE')

    def test_industry_adapter_is_disabled_until_historical_semantics_confirm(self):
        with self.assertRaisesRegex(ValueError,'INDUSTRY_SOURCE_DATE_SEMANTICS_UNVERIFIED'):
            self.preflight(self.flow|{'kind':'INDUSTRY_CLASSIFICATION'},kind='INDUSTRY_CLASSIFICATION')

    def test_mismatched_raw_payload_cannot_be_enabled(self):
        self.payload.write_bytes(b'altered capture')
        with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA256_MISMATCH'):
            self.preflight(self.flow)

if __name__=='__main__':
    unittest.main()
