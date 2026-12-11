import json
from datetime import datetime
from pathlib import Path
import os
import unittest
from ultimate_work_preview import pinned_work, run
from unittest.mock import patch
import socket, urllib.request
class WorkPreviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture_dir = os.environ.get('WORK_PREVIEW_FIXTURE_DIR')
        if not fixture_dir:
            raise unittest.SkipTest('WORK_PREVIEW_FIXTURE_DIR is a local, authenticated fixture directory')
        base=Path(fixture_dir)
        cls.p=base/'work-48709874445-raw.zip'
        cls.v=json.loads((base/'verified-work-48709874445.json').read_bytes())
        cls.pin='b585247eb2efbde291ca0e85c61a71717a9d2f1a9e61a824fbd61c5dc0cfca42'
        cls.raw='7f2bbd47d85fc48d5b7c7e7d3bbf6d55726d07a322483cc510762c40ff948953'
    at=datetime.fromisoformat('2026-12-11T13:05:00+09:00')
    def test_claimed_native_rejected(self):
        with self.assertRaisesRegex(ValueError,'WORK_ONLY'):
            pinned_work(self.p, self.v|{'native_production_receipt':True},self.pin,self.raw)
    def test_wrong_hash_rejected(self):
        with self.assertRaisesRegex(ValueError,'WORK_ZIP_SHA'):
            pinned_work(self.p,self.v|{'archive_sha256':'1'*64},'1'*64,self.raw)
    def test_forged_target_timestamp_rejected(self):
        data=[r|{'observed_at':'2026-12-11T00:00:00+00:00'} for r in self.v['data']]
        with self.assertRaisesRegex(ValueError,'WORK_TARGET_METADATA'):
            pinned_work(self.p,self.v|{'data':data},self.pin,self.raw)
    def test_timezone_required(self):
        with self.assertRaisesRegex(ValueError,'TIME_ZONE'):
            run(self.p,self.v,self.pin,self.raw,cutoff=self.at.replace(tzinfo=None))
    def test_future_source_rejected(self):
        with self.assertRaisesRegex(ValueError,'SOURCE_AFTER_PREVIEW'):
            run(self.p,self.v,self.pin,self.raw,cutoff=datetime.fromisoformat('2026-12-11T12:00:00+09:00'))
    def test_real_same_raw_fails_closed(self):
        with patch.object(socket.socket,'connect',side_effect=AssertionError('NETWORK')),patch.object(urllib.request,'urlopen',side_effect=AssertionError('NETWORK')):
            r=run(self.p,self.v,self.pin,self.raw,cutoff=self.at)
        assert r['raw_symbols']==2770 and r['nextgen_full_history_symbols']==2521
        assert r['nextgen_technical_states']=={'NEAR_ENTRY':2,'WATCH':17}
        assert r['decision']=='REVIEW_MISSING_APPROVAL_EVIDENCE' and not r['top']
        assert all(r[k] is False for k in ('trade_approved','native_production_receipt','orders_enabled','delivery_enabled'))
        assert len(r['nextgen_price_references'])==4 and not r['ultimate_extra_technical_review']
        assert {x['code'] for x in r['nextgen_price_references'] if x['state']=='REVIEW_MISSING_APPROVAL_EVIDENCE'}=={'002790','439260'}
        print(json.dumps(r,ensure_ascii=False,sort_keys=True,allow_nan=False))
if __name__ == '__main__':
    unittest.main()
