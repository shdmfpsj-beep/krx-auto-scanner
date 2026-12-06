from unittest import TestCase
from scanner import Bar
from actual_selection_case import asof, path, quote_reach


class NativeSelectionAudit(TestCase):
    def test_touch_does_not_imply_fill_and_gap_under_stop_blocks(self):
        hit=Bar(5380,5680,5300,5560,10000,2.96)
        self.assertEqual(quote_reach(5230,5300,5100,hit),'BAND_TOUCHED_NOT_A_FILL')
        gap=Bar(5000,5610,4900,5400,10000,-3)
        self.assertEqual(quote_reach(5230,5300,5100,gap),'OPEN_AT_OR_BELOW_STOP')

    def test_later_bar_cannot_skip_evidence_gap(self):
        old=Bar(100,102,98,100,10000,0)
        later=Bar(100,110,98,110,10000,10)
        self.assertEqual(path(old,[('20261125',None),('20261126',later)])[
            1], {'status':'INSUFFICIENT_VERIFIED_HORIZON'})
        with self.assertRaisesRegex(ValueError,'MISORDERED'):
            path(old,[('20261126',later),('20261125',later)])

    def test_ma60_absent_if_continuity_fails_without_dropping_short_measures(self):
        old=Bar(100,102,98,100,5000,0)
        recent=Bar(100,102,98,100,10000,0)
        x=asof([old]*25+[recent]*35,[100]*60,[10000]*60,[1000000]*60,1)
        self.assertIsNone(x['ma'][60])
        self.assertEqual(x['ma'][20],100)
        self.assertEqual(x['relative_to_same_market_median_pp'],-1)

    def test_publication_after_open_never_infers_late_touch(self):
        from datetime import datetime
        from actual_selection_case import publication_reach
        op,expire,sent=map(datetime.fromisoformat,['2026-12-02T09:00:00+09:00',
           '2026-12-02T15:30:00+09:00','2026-12-02T00:40:10+00:00'])
        daily=Bar(138600,143500,137500,142900,58492759,2.81)
        got=publication_reach(135500,137500,130700,daily,op,expire,sent)
        self.assertTrue(got['boundary_only'])
        self.assertFalse(got['fill_established'])
        self.assertEqual(got['publication_timing'],'OVERLAP_TIME_VS_PUBLICATION_UNVERIFIED')
        self.assertEqual(publication_reach(135500,137500,130700,daily,op,expire)['publication_timing'],
                         'PUBLICATION_UNVERIFIED')
        self.assertEqual(publication_reach(135500,137500,130700,daily,op,expire,expire)['publication_timing'],
                         'PUBLISHED_AT_OR_AFTER_EXPIRY')
