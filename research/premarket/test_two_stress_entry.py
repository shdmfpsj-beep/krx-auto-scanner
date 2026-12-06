from unittest import TestCase
from dataclasses import replace
from scanner import Bar
from two_stress_entry import geometry,next_session_range_status


def daily(b):
    return [replace(x,change=100*(x.c/b[i-1].c-1)) if i else x for i,x in enumerate(b)]


class StressEntry(TestCase):
    def setup_case(self):
        b=[Bar(100,104,98,100,1000,0)]*25
        b[5]=Bar(100,115,98,100,1000,0)
        b[14]=Bar(100,101,98,100,1000,0)
        b[16]=Bar(101,104,99,101,1000,1)
        b[-2]=Bar(102,104,99,103,1000,0)
        b[-1]=Bar(103,105,102,105,1000,2)
        return b,[3_000_000_000]*25

    def test_no_shrinking_old_floor(self):
        b,q=self.setup_case()
        self.assertEqual(geometry(daily(b),q,(14,16)),('WATCH_BAND_TOO_WIDE',None))

    def test_verified_geometry_and_gap_rejection(self):
        b,q=self.setup_case()
        b[14:-1]=[Bar(101,104,100,102,1000,0)]*10
        self.assertEqual(geometry(daily(b),q,(14,16))[1],{'low':104,'high':105,'stop':100,'r1':115,'r2':None})
        b[-1]=Bar(105,106,104,105,1000,2)
        self.assertEqual(geometry(daily(b),q,(14,16))[0],'WATCH_NO_NON_GAP_RELEASE')

    def test_outcome_never_assumes_fill_when_bar_also_hits_stop(self):
        plan={'low':104,'high':105,'stop':100}
        self.assertEqual(next_session_range_status(plan,Bar(102,107,99,104,1,1)),
                         'BAND_AND_STOP_TOUCHED_SEQUENCE_UNCLEAR')
        self.assertEqual(next_session_range_status(plan,Bar(107,109,106,108,1,1)),
                         'BAND_NOT_TOUCHED')
