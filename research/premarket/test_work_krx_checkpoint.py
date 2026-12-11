from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import json
from work_krx_checkpoint import collect_panel, run_matches, BRANCH, WORKFLOW
from nextgen_resume_source import collect_resumed
import test_nextgen_resume_source as prior
from test_nextgen_resume_source import ASOF, NOW, response, ENDPOINTS

class WorkCheckpointTests(TestCase):
    def test_before_cutoff_never_contacts_source_or_catalog(self):
        with TemporaryDirectory() as td:
            client=Mock()
            with patch('work_krx_checkpoint.approved_capture_start',return_value=datetime.fromisoformat('2026-12-11T08:00:00+09:00')):
                with self.assertRaisesRegex(ValueError,'WAIT_FOR_NEXT_CALENDAR_DAY'):
                    collect_panel('20261210',Path(td),client=client,key='not-used',now=datetime.fromisoformat('2026-12-11T07:59:59+09:00'))
            client.call.assert_not_called()
            self.assertEqual(json.loads((Path(td)/'gate.json').read_text())['krx_requests'],0)

    def test_research_artifact_run_policy(self):
        r=dict(id=123,path=WORKFLOW,head_branch=BRANCH,event='push',status='completed',
            repository={'full_name':'shdmfpsj-beep/krx-auto-scanner'},
            head_repository={'full_name':'shdmfpsj-beep/krx-auto-scanner'},
            created_at='2026-12-09T00:00:00+00:00')
        self.assertTrue(run_matches(r,NOW,99))
        for key,val in [('head_branch','main'),('path','untrusted.yml'),('event','pull_request')]:
            self.assertFalse(run_matches({**r,key:val},NOW,99))

    def test_historical_archive_guard_prevents_mass_refetch(self):
        with TemporaryDirectory() as td, patch('work_krx_checkpoint.approved_capture_start',return_value=NOW),              patch('work_krx_checkpoint.expected_sessions',return_value=['20261208','20261210']),              patch('work_krx_checkpoint.work_pins',return_value=[]),              patch('work_krx_checkpoint.initial_pins',return_value=[]),              patch('work_krx_checkpoint.LiveKRX') as live:
            with self.assertRaisesRegex(ValueError,'HISTORICAL_SLOT_MISSING'):
                collect_panel('20261210',Path(td),client=Mock(),key='ignored',now=NOW)
            live.assert_not_called()

class PreservationTests(TestCase):
    setUp=prior.ResumedCollectTests.setUp
    collect=prior.ResumedCollectTests.collect
    def test_other_market_preserved_even_if_first_request_fails(self):
        self.live.fetch.side_effect=TimeoutError('test')
        with self.assertRaises(TimeoutError):
            self.collect({(ASOF, ENDPOINTS['KOSDAQ']):response('KOSDAQ')},self.live)
        self.assertTrue((self.root/'krx_live_attempt'/f"{ENDPOINTS['KOSDAQ']}_{ASOF}.json").is_file())
        diag=json.loads((self.root/'resume_source_diagnostics.json').read_text())
        self.assertEqual((diag['preserved_slots'],diag['pending_slots']),(1,1))
        self.assertFalse((self.root/'krx_source_manifest.json').exists())

class AnalysisBoundaryTests(TestCase):
    def test_native_archive_can_read_restored_files(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile
        from work_krx_checkpoint import restore_analysis_panel
        from c3_source_archive import archive_payloads
        with TemporaryDirectory() as td:
            p=Path(td)/'panel'; dest=Path(td)/'engine'
            (p/'krx_source').mkdir(parents=True)
            (p/'shared_panel.json').write_text(json.dumps(dict(schema='C3_WORK_SHARED_RAW_PANEL_V1',
                asof=ASOF,trade_approved=False,source={'delivery_authorized':False})))
            for market,ep in ENDPOINTS.items():
                raw,meta,*_=response(market)
                meta=json.loads(meta); name=f'{ep}_{ASOF}.json'
                meta.update(file=name,source_url=f'https://data-dbg.krx.co.kr/svc/apis/sto/{ep}?basDd={ASOF}')
                (p/'krx_source'/name).write_bytes(raw)
                (p/'krx_source'/f'{ep}_{ASOF}.meta.json').write_text(json.dumps(meta))
            with patch('work_krx_checkpoint.expected_sessions',return_value=[ASOF]), patch('work_krx_checkpoint.validate_payloads',return_value={'valid':True}):
                payloads,_=restore_analysis_panel(ASOF,p,dest)
                self.assertEqual(len(list((dest/'krx_source').glob('*.json'))),4)
                mem=BytesIO()
                with ZipFile(mem,'w') as z:
                    z.writestr('receipt.json',json.dumps(dict(asof=ASOF, source_integrity=dict(
                        session_count=60,first_session=ASOF,last_session=ASOF))))
                    for f in (dest/'krx_source').glob('*.json'):
                        z.write(f,'krx_source/'+f.name)
                binary=mem.getvalue()
                with patch('c3_source_archive.expected_sessions',return_value=[ASOF]), patch('c3_source_archive.validate_payloads',return_value={'valid':True}):
                    actual,_,_=archive_payloads(binary,sha256(binary).hexdigest(),ASOF)
                self.assertEqual(payloads,actual)
                # A corrupt input must fail without creating a native source directory.
                (p/'krx_source'/f'{ENDPOINTS["KOSDAQ"]}_{ASOF}.json').write_text('{}')
                with self.assertRaisesRegex(ValueError,'PANEL_MEMBER_PIN_MISMATCH'):
                    restore_analysis_panel(ASOF,p,Path(td)/'corrupt')
                self.assertFalse((Path(td)/'corrupt'/'krx_source').exists())
