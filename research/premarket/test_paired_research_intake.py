from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from paired_research_intake import Source,build

class TestBundle(unittest.TestCase):
    old=Source('20261207',Path('old.zip'),'A','2026-12-08T08:32:00+09:00','12345678','22345678')
    new=Source('20261208',Path('new.zip'),'B','2026-12-09T08:32:00+09:00','32345678','42345678')
    def test_no_same_artifact_even_with_different_metadata(self):
        with TemporaryDirectory() as d:
            dest=Path(d)/'new'
            with self.assertRaisesRegex(ValueError,'DIFFERENT'):
                build(self.old,replace(self.new,sha='A'),dest,'x')
            self.assertFalse(dest.exists())
    def test_failed_second_stage_does_not_publish_partial_output(self):
        with TemporaryDirectory() as d:
            dest=Path(d)/'new'
            with patch('paired_research_intake.generate',side_effect=[{},ValueError('INCOMPLETE_NEW')]):
                with self.assertRaisesRegex(ValueError,'INCOMPLETE_NEW'):
                    build(self.old,self.new,dest,'x')
            self.assertFalse(dest.exists())
            self.assertEqual(list(Path(d).iterdir()),[])
    def test_matching_source_receipts_publish_once(self):
        with TemporaryDirectory() as d:
            dest=Path(d)/'new'
            later={'session':self.new.day,'source_artifact_id':self.new.artifact_id,'trade_approved':False}
            with patch('paired_research_intake.generate',side_effect=[{'verified_followup':later,'trade_approved':False},later]):
                build(self.old,self.new,dest,'x')
            doc=json.loads((dest/'bundle.json').read_bytes())
            self.assertFalse(doc['trade_approved'])
            with self.assertRaisesRegex(ValueError,'NEW_DIRECTORY'):
                build(self.old,self.new,dest,'x')
