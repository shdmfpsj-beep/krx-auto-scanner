import unittest
from ultimate_reality import observe, opening_access, observation_rows

class OpeningAccessibility(unittest.TestCase):
    def test_gap_up_and_retest_is_not_opening_access(self):
        bar=(104,108,98,103)
        self.assertEqual(observe(bar,[98,100],96),'RANGE_OVERLAPS_BAND_NOT_A_FILL')
        self.assertEqual(opening_access(bar,[98,100],96),'OPEN_ABOVE_BAND_NO_CHASE')

    def test_opening_at_stop_does_not_become_entry_after_recovery(self):
        bar=(96,102,95,101)
        self.assertEqual(observe(bar,[98,100],96),'BAND_TOUCHED_INTRADAY_STOP_LEVEL_ONLY_NOT_A_FILL')
        self.assertEqual(opening_access(bar,[98,100],96),'OPEN_AT_OR_BELOW_STOP_DO_NOT_ENTER')

    def test_below_band_open_requires_reconfirmation_even_if_overlap(self):
        self.assertEqual(opening_access((97,105,97,104),[98,100],96),
                         'OPEN_BELOW_BAND_NEEDS_RECONFIRMATION')

    def test_opening_on_band_edge_never_proves_fill(self):
        self.assertEqual(opening_access((100,105,100,104),[98,100],96),
                         'OPEN_WITHIN_BAND_NOT_A_FILL')
        self.assertEqual(observe((100,105,100,104),[98,100],96),'BAND_EDGE_ONLY_NOT_A_FILL')

    def test_watch_only_safe_geometry_and_priority(self):
        def row(code, stop): return {'code':code,'band':[98,100],'stop':stop}
        out=observation_rows({},[],[row('000001',95)],
                             [row('000001',96),row('000002',95),row('000003',94),row('000004',98)])
        self.assertEqual([(r['code'],r['observation_role']) for r in out],
                         [('000001','RESEARCH_REVIEW'),('000002','RESEARCH_WATCH_ONLY')])

if __name__=='__main__': unittest.main()
