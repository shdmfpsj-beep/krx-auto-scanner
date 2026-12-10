from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile
from native_shared_panel_intake import shared_preview, WORKFLOW_ID, BRANCH, PATH, REPO
from c3_source_archive import ENDPOINTS

class SharedPanelTests(TestCase):
    def fixture(self, asof='20261210', complete=True):
        buf=BytesIO()
        with ZipFile(buf,'w') as z:
            receipt=dict(schema='C3_WORK_KRX_CHECKPOINT_V1',asof=asof,status='COMPLETE' if complete else 'PARTIAL',
                run_id='123',run_attempt='1',delivery_authorized=False,regular_session_certified=False,corporate_actions_certified=False)
            z.writestr('receipt.json',json.dumps(receipt))
            for market,ep in ENDPOINTS.items():
                stem=f'{ep}_{asof}'
                rows=[dict(BAS_DD=asof,MKT_NM=market,ISU_CD='000001')]
                raw=json.dumps({'OutBlock_1':rows}).encode()
                meta=dict(file=stem+'.json',endpoint=ep,asof=asof,
                    source_url=f'https://data-dbg.krx.co.kr/svc/apis/sto/{ep}?basDd={asof}',sha256=sha256(raw).hexdigest(),
                    http_status=200,rows=1,observed_at_utc='2026-12-11T08:01:00+09:00')
                z.writestr('krx_live_attempt/'+stem+'.json',raw)
                z.writestr('krx_live_attempt/'+stem+'.meta.json',json.dumps(meta))
        raw=buf.getvalue()
        run=dict(id=123,path=PATH,workflow_id=WORKFLOW_ID,head_branch=BRANCH,status='completed',
            repository={'full_name':REPO},head_repository={'full_name':REPO},head_sha='a'*40,
            event='push',created_at='2026-12-11T08:00:00+09:00')
        item=dict(id=456,name='c3-work-krx-checkpoint-123-1',expired=False,
            created_at='2026-12-11T08:05:00+09:00',expires_at='2027-01-10T08:05:00+09:00',
            workflow_run=dict(id=123,head_sha='a'*40,head_branch=BRANCH),size_in_bytes=len(raw),digest='sha256:'+sha256(raw).hexdigest())
        client=Mock();client.call.side_effect=[{'workflow_runs':[run]},{'artifacts':[item]}]
        return client,raw

    def read(self, client,raw,root):
        with patch('native_shared_panel_intake.expected_sessions',return_value=['20261210']),              patch('recover_official_panel.check_rows'),patch('native_shared_panel_intake.validate_payloads',return_value={'valid':True}):
            return shared_preview('20261210',root,datetime.fromisoformat('2026-12-11T08:10:00+09:00'),'',
                                  client=client,download=lambda c,i:raw)
    def test_exact_complete_is_read_only_unapproved(self):
        client,data=self.fixture()
        with TemporaryDirectory() as td:
            panel,proof=self.read(client,data,Path(td))
            self.assertEqual(len(panel),2)
            self.assertIs(proof['delivery_authorized'],False)
            self.assertEqual(len(list((Path(td)/'krx_source').glob('*.json'))),4)
    def test_partial_never_falls_back_to_live(self):
        client,data=self.fixture(complete=False)
        with TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'EXACT_DATE_SHARED_PANEL_NOT_READY'):
                self.read(client,data,Path(td))
            self.assertFalse((Path(td)/'krx_source').exists())
    def test_bad_archive_size(self):
        client,data=self.fixture()
        with TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'SHARED_ARTIFACT_SIZE'):
                self.read(client,data+b'X',Path(td))
