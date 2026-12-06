import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from evidence_pin import verify_native_evidence


class ArtifactEvidenceTest(TestCase):
    def fixture(self, path, *, regular=False, corrupt=False):
        day = '20261204'
        files = {f'{m}_bydd_trd_{day}{suffix}.json':b'{"fixture":true}'
                 for m in ('stk','ksq') for suffix in ('','.meta')}
        manifest = {'schema':'C3_VERIFIED_RAW_SOURCE_V1','source':'LIVE_KRX_API',
                    'asof':day,'session_dates':[day],
                    'verification':{'valid':True,'session_count':1,
                                    'regular_session_price_certified':regular},
                    'files':[{'file':p,'sha256':hashlib.sha256(data).hexdigest()}
                             for p,data in files.items()]}
        with ZipFile(path,'w') as z:
            z.writestr('krx_source_manifest.json',json.dumps(manifest))
            z.writestr('execution_outcome.json',json.dumps({'asof':day,'operational_status':'TOP5_READY'}))
            for n,b in files.items():
                z.writestr('krx_source/'+n,b'{}' if corrupt else b)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_digests_do_not_certify_regular_session(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'test.zip'
            evidence = verify_native_evidence(p,self.fixture(p),'20261204')
            self.assertEqual(evidence['raw_member_count'],2)
            self.assertEqual(evidence['verified_manifest_members'],4)
            self.assertFalse(evidence['regular_session_certified'])

    def test_mismatched_session_blocks(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'test.zip'
            with self.assertRaisesRegex(ValueError,'DATE_EVIDENCE'):
                verify_native_evidence(p,self.fixture(p),'20261203')

    def test_rehashed_zip_cannot_hide_corrupt_member(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'test.zip'
            with self.assertRaisesRegex(ValueError,'RAW_MEMBER_DIGEST_MISMATCH'):
                verify_native_evidence(p,self.fixture(p,corrupt=True),'20261204')
