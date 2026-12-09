import hashlib
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from recover_official_panel import inspect, recover, URL

class RecoveryTests(unittest.TestCase):
    def test_invalid_pin_and_too_early_capture(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'fail.zip'; raw=b'{"OutBlock_1":[]}'
            n='ksq_bydd_trd_20261209'
            with ZipFile(p,'w') as z:
                z.writestr('receipt.json',json.dumps(dict(asof='20261209',stage='DATA_COLLECTION',status='SOURCE_DATA_ERROR')))
                z.writestr('krx_live_attempt/'+n+'.json',raw)
                z.writestr('krx_live_attempt/'+n+'.meta.json',json.dumps(dict(
                    file=n+'.json',endpoint='ksq_bydd_trd',asof='20261209',
                    source_url=URL+'ksq_bydd_trd?basDd=20261209',sha256=hashlib.sha256(raw).hexdigest(),
                    observed_at_utc='2026-12-10T07:59:59+09:00',http_status=200,rows=0)))
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError,'RAW_CAPTURE_BEFORE_POLICY_CUTOFF'):
                inspect(p,pin,'krx_live_attempt/','20261209')
            with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA_MISMATCH'):
                inspect(p,'0'*64,'krx_live_attempt/','20261209')
    def test_fresh_must_supply_both_target_markets_and_match_overlap(self):
        t=datetime.fromisoformat('2026-12-10T08:05:00+09:00')
        prior=['20261207','20261208'];days=['20261208','20261209']
        es=('ksq_bydd_trd','stk_bydd_trd')
        old={(d,e):(b'a',b'',[],None,t) for d in prior for e in es}
        wrong={(d,e):(b'b',b'',[],None,t) for d in days for e in es}
        for items,expected in [({},'FRESH_TARGET_REQUIRED_FOR_BOTH_MARKETS'),(wrong,'OVERLAP_DIFFERS')]:
            with patch('recover_official_panel.expected_sessions',side_effect=[days,prior]), patch(
                'recover_official_panel.inspect',side_effect=[({},old),({},items)]
            ):
                with self.assertRaisesRegex(ValueError,expected):
                    recover(None,'',None,'','20261209','20261208',None)
    def test_continuity_reports_and_does_not_rewrite(self):
        from recover_official_panel import continuity
        a=dict(ISU_CD='000001',TDD_CLSPRC='100',LIST_SHRS='40')
        b=dict(ISU_CD='000001',TDD_CLSPRC='50',LIST_SHRS='80',FLUC_RT='0')
        observed=continuity([a],[b])
        self.assertEqual(observed['share_count_changed'],['000001'])
        self.assertEqual(observed['close_change_reconciliation'],['000001'])
        self.assertEqual(b['TDD_CLSPRC'],'50')
