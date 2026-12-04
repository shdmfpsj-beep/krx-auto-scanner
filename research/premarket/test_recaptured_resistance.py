from dataclasses import replace
from unittest import TestCase

from combined_discovery import recaptured_resistance_band
from scanner import Bar
import test_combined_discovery as fixtures


class RecapturedResistanceTests(TestCase):
    def fixture(self):
        r,d,b=fixtures.CombinedDiscoveryTests().fixture()
        code=r['code']
        structure=r['structure']
        structure['latest'].update(protected_low=100,degree_conflict=False,future_pivots_used=False)
        def candle(i,o,h,l,c):
            prior=b[d[i-1],code].c
            b[d[i],code]=Bar(o,h,l,c,1000,100*(c/prior-1))
        # Old overhead high, a nearer fixed ceiling, then a marked higher low.
        structure['pivots']=[structure['pivots'][1]|{'price':117}, {
          'id':'level','kind':'H','center':4,'confirmed':5,'available_from':6,
          'occurred_date':d[4],'confirmed_date':d[5],'usable_date':d[6],'price':103},
          {'id':'floor','kind':'L','center':5,'confirmed':6,'available_from':7,
           'occurred_date':d[5],'confirmed_date':d[6],'usable_date':d[7],'price':100}]
        candle(4,103,103,101,102)
        candle(5,102,103,100,102)
        candle(6,102,103,101,102)
        candle(7,102,103,101,102)
        candle(8,102,103,101,102)
        candle(9,102,105,102,104)
        candle(10,104,105,103,104)
        candle(11,104,106,104,105)
        return r,d,b,code

    def test_uses_known_ceiling_retest_quotes_and_distinct_remaining_resistance(self):
        r,d,b,_=self.fixture()
        a=recaptured_resistance_band(r,d,b,105)
        self.assertEqual((a['recaptured_resistance'],a['entry_low'],a['entry_high'],
                          a['structural_stop'],a['resistance_reference']),(103,103,104,100,117))
        self.assertEqual(a['first_support_retest_session'],d[-2])

    def test_cannot_substitute_for_missing_headroom_or_hindsight(self):
        r,d,b,code=self.fixture()
        r['structure']['pivots'].pop(0)
        self.assertIsNone(recaptured_resistance_band(r,d,b,105))
        r,d,b,code=self.fixture()
        r['structure']['pivots'][1].update(confirmed=8,available_from=9,
                                            confirmed_date=d[8],usable_date=d[9])
        self.assertIsNone(recaptured_resistance_band(r,d,b,105))
        r,d,b,code=self.fixture()
        b[d[-2],code]=replace(b[d[-2],code],l=100)
        self.assertIsNone(recaptured_resistance_band(r,d,b,105))
