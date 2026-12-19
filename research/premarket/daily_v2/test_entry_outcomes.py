from entry_outcomes import observation
import unittest
class EntryTests(unittest.TestCase):
    def test_decisions(self):
        row=dict(bucket='TOP A',duplicate_clear_20d=True,band=[99,100],stop=95,entry_valid_until='2026-12-21T15:30:00+09:00')
        bar=('20261221',100,101,99,100)
        for r,b,s in [(row,[],'PENDING'),(dict(row,bucket='WATCH'),[bar],'NO_TOP'),
            (dict(row,duplicate_clear_20d=False),[bar],'INELIGIBLE'),(dict(row,stop=94),[bar],'INVALID_PLAN'),
            (row,[('20261221',105,109,101,104)],'PASS_UNREACHED'),(row,[('20261221',105,109,99,100)],'INTRADAY_FILL_UNKNOWN')]:
            self.assertEqual(observation(r,b)['state'],s)
        bars=[('20261221',100,110,92,94),('20261222',90,120,89,115)]+[bar]*3
        v=observation(row,bars)['windows']
        self.assertEqual(v[5]['gross_pct'],-10)
        self.assertTrue(v[5]['high_reached_10'])
        self.assertFalse(v[5]['high_reached_20'])
        self.assertIsNone(v[10])
    def test_stop_at_window_end(self):
        row=dict(bucket='TOP B',duplicate_clear_20d=True,band=[99,100],stop=96,entry_valid_until='2026-12-21T15:30:00+09:00')
        for n in (5,10,20):
            bars=[('20261221',100,101,99,100)]*(n-1)+[('end',100,101,94,95)]
            pending=observation(row,bars)['windows'][n]
            self.assertIsNone(pending['gross_pct'])
            self.assertEqual(pending['horizon_close_pct'],-5)
            closed=observation(row,bars+[('next',90,95,89,94)])['windows'][n]
            self.assertEqual(closed['gross_pct'],-10)
            self.assertEqual(closed['exit_basis'],'NEXT_OPEN')
if __name__=='__main__':unittest.main()
