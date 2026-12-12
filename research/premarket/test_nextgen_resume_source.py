from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from nextgen_resume_source import collect_resumed, ENDPOINTS, SCOPE
from official_raw_resume import RawResumeCache

ASOF='20261209'
START=datetime.fromisoformat('2026-12-10T08:00:00+09:00')
NOW=datetime.fromisoformat('2026-12-10T08:38:00+09:00')
S='a'*64


def response(market, observed=NOW):
    ep=ENDPOINTS[market]
    rows=[dict(BAS_DD=ASOF,MKT_NM=market,ISU_CD='012345')]
    raw=json.dumps({'OutBlock_1':rows}).encode()
    digest=sha256(raw).hexdigest()
    meta=json.dumps(dict(sha256=digest,asof=ASOF,endpoint=ep,rows=len(rows),http_status=200,
                         observed_at_utc=observed.isoformat())).encode()
    return raw, meta, rows, digest, observed


class ResumedCollectTests(TestCase):
    def setUp(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup);self.root=Path(d.name)
        p=patch('nextgen_resume_source.expected_sessions',return_value=[ASOF]);p.start();self.addCleanup(p.stop)
        p=patch('nextgen_resume_source.approved_capture_start',return_value=START);p.start();self.addCleanup(p.stop)
        p=patch('nextgen_resume_source.RawResumeCache',side_effect=lambda p,s:RawResumeCache(p,s,{'KOSPI':1,'KOSDAQ':1}));p.start();self.addCleanup(p.stop)
        p=patch('nextgen_resume_source.validate_payloads',return_value=dict(valid=True));p.start();self.addCleanup(p.stop)
        self.a=[('partial',ASOF,S,'11','pinned')]
        self.live=Mock();self.live.capture=self.root/'krx_live_attempt'

    def collect(self, captured, live=None):
        with patch('nextgen_resume_source.inspect',return_value=({},captured)):
            return collect_resumed(ASOF,self.root,self.a,NOW,live)

    def test_timeout_preserves_other_market(self):
        def get(day,ep):
            if ep==ENDPOINTS['KOSPI']:raise ValueError('KRX_TRANSPORT_TimeoutError')
            raw,meta,rows,*_=response('KOSDAQ')
            dest=self.live.capture
            dest.mkdir(exist_ok=True)
            (dest/f'{ep}_{day}.json').write_bytes(raw)
            (dest/f'{ep}_{day}.meta.json').write_bytes(meta)
            return rows
        self.live.fetch.side_effect=get
        with self.assertRaisesRegex(ValueError,'KRX_TRANSPORT_'):
            self.collect({},self.live)
        doc=json.loads((self.root/'resume_source_diagnostics.json').read_text())
        self.assertEqual((doc['preserved_slots'],doc['pending_slots'],doc['failed_markets']),(1,1,['KOSPI']))
        self.assertFalse((self.root/'krx_source_manifest.json').exists())

    def test_only_miss_uses_original_provider_and_keeps_exact_bytes(self):
        full = { (ASOF, ENDPOINTS['KOSPI']):response('KOSPI') }
        def get(day, ep):
            raw,meta,rows,*_=response('KOSDAQ')
            dest=self.live.capture
            dest.mkdir(exist_ok=True)
            (dest/f'{ep}_{day}.json').write_bytes(raw)
            (dest/f'{ep}_{day}.meta.json').write_bytes(meta)
            return rows
        self.live.fetch.side_effect=get
        _, proof=self.collect(full,self.live)
        self.live.fetch.assert_called_once_with(ASOF,ENDPOINTS['KOSDAQ'])
        self.assertEqual((proof['requested'],proof['reused'],proof['delivery_authorized']),(1,1,False))
        kp=ENDPOINTS['KOSPI']
        self.assertEqual((self.root/'krx_source'/f'{kp}_{ASOF}.meta.json').read_bytes(),response('KOSPI')[1])

    def test_missing_or_transport_failure_never_produces_ready_manifest(self):
        self.live.fetch.side_effect=TimeoutError('test')
        with self.assertRaises(TimeoutError):
            self.collect({(ASOF,ENDPOINTS['KOSPI']):response('KOSPI')},self.live)
        doc=json.loads((self.root/'resume_source_diagnostics.json').read_text())
        self.assertEqual((doc['reused'],doc['requested'],doc['pending_slots']),(1,1,1))
        self.assertEqual(doc['state'],'SOURCE_DATA_PENDING_OR_ERROR_NO_SEND')
        self.assertTrue((self.root/'krx_live_attempt'/f"{ENDPOINTS['KOSPI']}_{ASOF}.json").is_file())
        self.assertFalse((self.root/'krx_source_manifest.json').exists())

    def test_wrong_origin_never_fetches(self):
        with self.assertRaisesRegex(ValueError,'INVALID_OR_DUPLICATE_CAPTURE_ORIGIN'):
            collect_resumed(ASOF,self.root,[('partial','20261210',S,'11','never-opened')],NOW,self.live)
        self.live.fetch.assert_not_called()
