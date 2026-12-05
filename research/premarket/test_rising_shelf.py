import unittest
from rising_shelf import observe
from scanner import Bar


class RisingShelfTest(unittest.TestCase):
    def fixture(self):
        days=[f'202609{k:02d}' for k in range(1,26)]
        code='000002'
        a=[(109,115 if i==8 else 112,102,109) for i in range(19)]
        a[11]=(104,110,94,103)
        a+=[(102,104,100,102),(100,103,98,101),(101,104,100,103),
            (102,104,101,103),(100,104,99,102),(102,105,100,103)]
        bars={}
        prev=109
        for d,(o,h,l,c) in zip(days,a):
            bars[d,code]=Bar(o,h,l,c,1000,100*(c/prev-1));prev=c
        turn={d:3_000_000_000 for d in days};turn[days[-1]]=3_500_000_000
        totals={d:10**12 for d in days}
        return days,bars,code,turn,totals,{'relative_to_median_5d_pp':1}

    def test_rising_stop_is_frozen_and_mature(self):
        args=self.fixture(); x=observe(*args)
        self.assertEqual(x[0],'MATURE_SUPPORT_REACTION')
        self.assertEqual((x[1]['stop'],x[1]['lo'],x[1]['hi'],x[1]['r1']), (98,100,102,115))
        self.assertEqual(x[1]['support_first_usable_on'],args[0][23])

    def test_no_dated_interest_from_denominator_alone(self):
        args=self.fixture();args[3][args[0][-1]]=3_000_000_000
        args[4][args[0][-1]]//=2
        self.assertIsNone(observe(*args))

    def test_invalidated_floor_does_not_become_entry(self):
        args=self.fixture(); days,bars,code,*_=args;b=bars[days[-1],code]
        bars[days[-1],code]=Bar(b.o,b.h,97,b.c,b.shares,b.change)
        self.assertIsNone(observe(*args))

    def test_independent_watch_holds_without_early_cash_or_relative_confirmation(self):
        args=self.fixture()
        args[3][args[0][-1]]=3_000_000_000
        args[5]['relative_to_median_5d_pp']=-1
        result=observe(*args,watch_only=True)
        self.assertEqual(result[0],'WATCH_SETUP_ONLY')
        self.assertIsNone(result[1]['interest_date'])
        self.assertIsNone(observe(*args))
