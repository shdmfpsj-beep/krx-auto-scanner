from dataclasses import replace
from unittest import TestCase
from scanner import Bar
from prebase_attention import outcome,prebase


def setup_bars():
    vals=[(116-i//2,122-i//2,110-i//2,116-i//2) for i in range(20)]
    vals.extend([(101,103,100,102),(102,103,100,102),(102,103,101,102),(102,103,101,103)])
    prior=vals[0][-1]
    items=[]
    for o,h,l,c in vals:
        items.append(Bar(o,h,l,c,1000,100*(c/prior-1)))
        prior=c
    return items


class PrebaseStudyTest(TestCase):
    def setUp(self):
        self.h=setup_bars()
        self.t=[3*10**9]*24
        self.market=[10**12]*24

    def test_relative_and_absolute_have_to_rise(self):
        self.market[-1]//=2
        self.assertFalse(prebase(self.h,self.t,self.market)['attention_lead'])
        self.t[-1]+=100
        result=prebase(self.h,self.t,self.market)
        self.assertTrue(result['attention_lead'])
        self.assertFalse(result['trade_approved'])

    def test_already_crossed_or_discontinuous_is_not_early(self):
        self.h[-1]=replace(self.h[-1],h=104)
        self.assertIsNone(prebase(self.h,self.t,self.market))
        self.h=setup_bars()
        self.h[5]=replace(self.h[5],shares=1)
        self.assertIsNone(prebase(self.h,self.t,self.market))

    def test_missing_is_censored_and_gap_is_not_counted(self):
        now=self.h[-1]
        self.assertIsNone(outcome(now,None,103))
        later=Bar(103,105,102,104,1000,100*(104/103-1))
        self.assertTrue(outcome(now,later,103))
        self.assertFalse(outcome(now,replace(later,o=104),103))
        self.assertFalse(outcome(now,replace(later,c=108,h=110,change=100*(108/103-1)),103))
