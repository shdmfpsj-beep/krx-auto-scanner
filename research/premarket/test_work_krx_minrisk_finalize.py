from unittest import TestCase
from work_krx_minrisk_finalize import no_concern
class QuoteNormalization(TestCase):
    def test_exact_no_matter(self):
        for value in ('해당사항 없음','"해당사항 없음"','“해당 사항 없음”','-'):
            self.assertTrue(no_concern(value))
    def test_never_clear_ambiguous_or_empty(self):
        for value in ('',None,'해당사항 없음 이외 주석 참조','중대한 불확실성 존재','"해당사항 없음'):
            self.assertFalse(no_concern(value))
