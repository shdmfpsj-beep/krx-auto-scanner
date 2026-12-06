from dataclasses import replace
from datetime import date
from unittest import TestCase
from disclosure_context import Observation, yoy


class DisclosureTest(TestCase):
    day = date(2026,11,13)
    curr = Observation('000001','OPERATING_PROFIT','CONSOLIDATED',3,2026,
                       'STANDALONE_QUARTER','KRW_100M','497',day,'ISSUER_IR')
    prev = replace(curr, fiscal_year=2025, value='544')
    cutoff = date(2026,12,4)

    def test_comparable_and_not_approval(self):
        x = yoy(self.curr,self.prev,self.cutoff)
        self.assertEqual(x['yoy_percent'],'-8.64')
        self.assertFalse(x['issuer_approval'])
        self.assertFalse(x['verified_ml_feature'])

    def test_rejects_mixed_basis_period_or_unit(self):
        for change in ({'span':'YEAR_TO_DATE'},{'basis':'SEPARATE'},{'currency_unit':'KRW'}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError,'NONCOMPARABLE'):
                yoy(self.curr,replace(self.prev,**change),self.cutoff)

    def test_rejects_same_day_or_future_disclosure(self):
        for cutoff in (self.day, date(2026,11,12)):
            with self.assertRaisesRegex(ValueError,'NOT_PROVEN'):
                yoy(self.curr,self.prev,cutoff)

    def test_negative_or_zero_base_has_no_percent(self):
        for value in ('-5','0'):
            self.assertIsNone(yoy(self.curr,replace(self.prev,value=value),self.cutoff)['yoy_percent'])
