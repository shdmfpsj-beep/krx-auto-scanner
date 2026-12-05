import unittest
from scanner import Bar
from watch_first_retest import track, early_interest


def series(rows):
    out=[]
    previous=rows[0][3]
    for n,(o,h,l,c,on) in enumerate(rows):
        out.append((f'202611{20+n}',Bar(o,h,l,c,1000,100*(c/previous-1)),on))
        previous=c
    return out


class FirstRetest(unittest.TestCase):
    def setUp(self):
        self.rows=[(100,103,99,102,False),(104,119,104,114,True),
            (111,113,110,112,True),(112,116,111,114,True)]

    def test_must_wait_for_causally_confirmed_new_higher_low(self):
        self.assertEqual(track('20261120',102,98,series(self.rows[:3]))[0],
                         'WAIT_FIRST_HIGHER_LOW_RECLAIM')
        s,p=track('20261120',102,98,series(self.rows))
        self.assertEqual(s,'TECHNICAL_ONLY_PENDING_ALL_EXISTING_GATES')
        self.assertEqual((p['entry_low'],p['entry_high'],p['structural_stop']),(112,114,110))
        self.assertFalse(p['trade_approved'])

    def test_extension_and_underwater_fail(self):
        self.rows[-1]=(113,122,111,120,True)
        self.assertEqual(track('20261120',102,98,series(self.rows))[0],
                         'GAP_OR_NO_HEADROOM_BELOW_PRIOR_PEAK')
        self.rows[-1]=(112,115,109,114,True)
        self.assertEqual(track('20261120',102,98,series(self.rows))[0],
                         'FIRST_HIGHER_LOW_FAILED')

    def test_old_zone_or_too_wide_is_not_requalified(self):
        self.rows[-2]=(109,113,101,112,True)
        self.assertEqual(track('20261120',102,98,series(self.rows))[0],
                         'RETEST_OF_OLD_ZONE_NOT_NEW_SUPPORT')
        self.rows[-2]=(109,113,107,112,True)
        self.assertEqual(track('20261120',102,98,series(self.rows))[0],
                         'NEW_BAND_EXCEEDS_5_PERCENT')

    def test_share_alone_not_a_precursor(self):
        days=['1','2','3']
        self.assertFalse(early_interest(days,{'1':20,'2':20,'3':20},{'1':200,'2':190,'3':180}))
        self.assertTrue(early_interest(days,{'1':20,'2':21,'3':22},{'1':200,'2':200,'3':200}))

    def test_confirmation_is_not_reissued_after_its_day(self):
        self.rows.append((114,116,113,115,True))
        self.assertEqual(track('20261120',102,98,series(self.rows))[0],
                         'FORMER_ENTRY_EXPIRED')
