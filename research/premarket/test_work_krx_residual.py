import unittest
from work_krx_residual import guards, fragments, read
from pathlib import Path
class TestResidual(unittest.TestCase):
    def setUp(self):
        self.d=read(Path('evidence/replay/minimum_risk_evidence.json'))
    def test_reuse(self):self.assertEqual(len(guards(self.d)),17)
    def test_unsafe(self):
        for k,v in [('delivery_authorized',True),('expired',False),('duplicate_removed',1),('data_integrity_checked',False)]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                guards(dict(self.d,guards=dict(self.d['guards'],**{k:v})))
    def test_mismatch(self):
        next(r for r in self.d['rows'] if r['code']=='079160')['market']['share_count_changes'][0]['current']+=1
        with self.assertRaises(ValueError):guards(self.d)
    def test_fragments(self):self.assertIn('824,753',fragments('x'*800+'<TD>824,753</TD>')[-1])
