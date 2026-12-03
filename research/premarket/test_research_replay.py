import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from pandas import DataFrame
from research_replay import cutoff, native_status, preserve_native, run


class TestResearchReplay(TestCase):
    def test_default_cli_off_even_with_missing_inputs(self):
        cli = Path(__file__).with_name('research_replay.py')
        r = subprocess.run([sys.executable,str(cli),'--native','missing','--out','missing'],
                           check=True,capture_output=True,text=True)
        self.assertEqual(json.loads(r.stdout)['state'],'DISABLED_NO_FILES_TOUCHED')

    def test_cutoff_excludes_future_in_frame_calendar_and_lookup(self):
        past, future = '20261130','20261201'
        p = DataFrame({'day':[future,past],'value':[10**20,1]})
        bars = {(past,'000001'):1,(future,'000001'):10**20}
        df, days, lookup, source = cutoff((p,[past,future],bars,[{'sha256':'pin'}]),past)
        self.assertEqual(dates := list(df.day),days)
        self.assertEqual(dates,[past])
        self.assertEqual(lookup,{(past,'000001'):1})
        self.assertEqual(len(bars),2)
        self.assertEqual(source,[{'sha256':'pin'}])
        with self.assertRaisesRegex(ValueError,'ASOF_NOT_IN_VERIFIED'):
            cutoff((p,[past,future],bars,[]),'20261129')

    def test_native_cannot_pass_on_failed_or_mismatched_snapshot(self):
        with TemporaryDirectory() as d:
            for i,(state,program,count,requested) in enumerate([
                    ('CASH_NO_ELIGIBLE','COMPLETED',0,'20261130'),
                    ('TOP5_READY','COMPLETED',1,'20261130'),
                    ('TOP5_READY','FAILED',1,'20261130'),
                    ('CASH_NO_ELIGIBLE','COMPLETED',1,'20261130'),
                    ('TOP5_READY','COMPLETED',True,'20261130'),
                    ('TOP5_READY','COMPLETED',1,'20261201')]):
                path = Path(d)/f'{i}.zip'
                with ZipFile(path,'x') as z:
                    z.writestr('execution_outcome.json',json.dumps({
                        'asof':'20261130','operational_status':state,
                        'program_status':program,'selected_count':count}))
                if i < 2:
                    self.assertEqual(native_status(path,requested),(state,count))
                else:
                    with self.assertRaisesRegex(ValueError,'NEEDS_MATCHING_COMPLETED'):
                        native_status(path,requested)

    def test_enrichment_cannot_change_fixed_stop_or_promote_research(self):
        native = dict(code='000001',record_source='ARCHIVED_NEXTGEN',
                      archived_native_price_fields={'stop_ref':950},archived_native_decision={'top5':True})
        observed = dict(code='000002',record_source='ATTENTION_ONLY_UNVERIFIED_NOT_CANDIDATE',
                        archived_native_price_fields=None,archived_native_decision=None)
        self.assertEqual(sum(preserve_native([native,observed],[native|{'context':1},observed],1).values()),2)
        with self.assertRaisesRegex(ValueError,'CHANGES_ARCHIVED_FIELDS'):
            preserve_native([native,observed],[native|{'archived_native_price_fields':{'stop_ref':930}},observed],1)
        with self.assertRaisesRegex(ValueError,'CANNOT_HAVE_NATIVE'):
            bad = observed|{'archived_native_decision':{'top5':True}}
            preserve_native([native,bad],[native,bad],1)
        with self.assertRaisesRegex(ValueError,'TOP5_COUNT_MISMATCH'):
            preserve_native([native,observed],[native,observed],0)

    def test_bad_native_pin_leaves_source_and_output_untouched(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            src = root/'native.zip'
            src.write_bytes(b'original')
            out = root/'research-preview-test'
            with patch('research_replay.load_archives') as load:
                with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA256_MISMATCH'):
                    run(enabled=True,asof='20261130',sources=[(root/'missing','0'*64)],
                        native=src,native_sha='0'*64,codes=['000001'],font=root/'missing',out=out)
                load.assert_not_called()
            self.assertEqual(list(root.iterdir()),[src])
            self.assertEqual(src.read_bytes(),b'original')

    def test_full_replay_never_publishes_when_renderer_fails(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            native = root/'archive.zip'
            asof = '20261130'
            with ZipFile(native,'x') as z:
                z.writestr('execution_outcome.json',json.dumps({'asof':asof,'operational_status':'CASH_NO_ELIGIBLE',
                           'program_status':'COMPLETED','selected_count':0}))
            row = dict(code='000001',record_source='ARCHIVED_NEXTGEN',
                       archived_native_decision=None,archived_native_price_fields=None)
            aside = {'rows':[row]}
            panel = (DataFrame({'day':[asof]}),[asof],{},[])
            out = root/'research-preview-test'
            with patch('research_replay.load_archives',return_value=panel), \
                 patch('research_replay.attention.from_price_panel',return_value=aside), \
                 patch('research_replay.timing.from_price_panel'), \
                 patch('research_replay.timing.augment_sidecar',return_value=aside), \
                 patch('research_replay.direction.benchmark_window',return_value=({},{})), \
                 patch('research_replay.direction.enrich',return_value=aside), \
                 patch('research_replay.persistence.current_context'), \
                 patch('research_replay.persistence.enrich',return_value=aside), \
                 patch('research_replay.preview.run',side_effect=RuntimeError('test-failure')):
                with self.assertRaisesRegex(RuntimeError,'test-failure'):
                    run(enabled=True,asof=asof,sources=[(root/'p.zip','0'*64)],native=native,
                        native_sha=hashlib.sha256(native.read_bytes()).hexdigest(),
                        codes=['000001'],font=root/'font',out=out)
            self.assertEqual(list(root.iterdir()),[native])
