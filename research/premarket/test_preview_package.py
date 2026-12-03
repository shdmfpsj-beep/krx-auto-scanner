import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import preview_package as package


class TestPackage(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.kw={'enabled':True,'native':self.root/'native.zip','native_sha':'archive',
                 'sidecar':self.root/'frozen.json','sidecar_sha':'view','codes':('000001',),
                 'font':self.root/'font.ttc','out':self.root/'research-preview-test'}

    def test_default_off_invokes_no_io_even_if_invalid_flags_passed(self):
        with patch.object(package,'output_target',side_effect=AssertionError('unexpected I/O')), \
                patch.object(package,'digest_check',side_effect=AssertionError('unexpected hash')):
            result=package.run(out=Path('/production'),native=Path('/nonexistent'))
        self.assertEqual(result['state'],'DISABLED_NO_FILES_TOUCHED')
        self.assertFalse(result['delivery_enabled'])

    def test_duplicate_and_invalid_codes_fail(self):
        with self.assertRaisesRegex(ValueError,'UNIQUE_ARCHIVED_CODES'):
            package.run(**(self.kw|{'codes':('000001','000001')}))
        with self.assertRaisesRegex(ValueError,'UNIQUE_ARCHIVED_CODES'):
            package.run(**(self.kw|{'codes':('../../01',)}))

    def test_output_must_not_resolve_into_production(self):
        prod=self.root/'watch5'
        prod.mkdir()
        link=self.root/'fake_research'
        link.symlink_to(prod,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'OUTPUT_WITHIN_PRODUCTION_PATH'):
            package.output_target(link/'research-preview-cash')

    def test_render_failure_leaves_no_partial_visible_output(self):
        def renderer(native, sha, sidecar, code, font, stage):
            stage.mkdir(exist_ok=True)
            (stage/'incomplete').write_text('partial')
            raise ValueError('simulate renderer fail')
        with patch.object(package,'digest_check',side_effect=lambda p,d:d), \
                patch.object(package,'render',side_effect=renderer):
            with self.assertRaisesRegex(ValueError,'simulate renderer fail'):
                package.run(**self.kw)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_failed_delivery_audit_leaves_no_package(self):
        def renderer(native,sha,sidecar,code,font,stage):
            stage.mkdir()
            f=stage/'image.png'
            f.write_bytes(b'fixture')
            return f,{}
        with patch.object(package,'digest_check',side_effect=lambda p,d:d), \
             patch.object(package,'render',side_effect=renderer), \
             patch.object(package,'verify_boundary',return_value={
                 'attempted_sends':0,'research_previews_excluded_from_production':0}):
            with self.assertRaisesRegex(ValueError,'BOUNDARY_NOT_VERIFIED'):
                package.run(**self.kw)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_success_releases_manifest_once_and_refuses_replacement(self):
        def renderer(native,sha,sidecar,code,font,stage):
            stage.mkdir()
            f=stage/'image.png'
            f.write_bytes(b'fixture')
            return f,{}
        with patch.object(package,'digest_check',side_effect=lambda p,d:d), \
             patch.object(package,'render',side_effect=renderer), \
             patch.object(package,'verify_boundary',return_value={
                 'attempted_sends':0,'research_previews_excluded_from_production':1,
                 'verified_recorded_photos':{'TOP5':0},'asof':'20261130'}):
            result=package.run(**self.kw)
            target=self.kw['out']
            self.assertEqual(result,json.loads((target/'research_manifest.json').read_text()))
            self.assertEqual(result['files'][0]['name'],'image.png')
            with self.assertRaisesRegex(FileExistsError,'WILL_NOT_OVERWRITE'):
                package.run(**self.kw)
            self.assertEqual((target/'image.png').read_bytes(),b'fixture')

if __name__=='__main__':
    unittest.main()
