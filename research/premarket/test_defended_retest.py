from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from combined_discovery import assess_geometry, defended_retest_band
import test_combined_discovery as fixtures


class DefendedRetestTests(TestCase):
    def fixture(self):
        row,days,bars=fixtures.CombinedDiscoveryTests().fixture()
        code=row['code']
        bars[days[-1],code]=replace(bars[days[-1],code],c=104,change=100*(104/103-1))
        return row,days,bars,code

    def test_uses_original_defended_floor_and_actual_quote_levels(self):
        r,d,b,_=self.fixture()
        got=defended_retest_band(r,d,b,104)
        self.assertEqual((got['entry_low'],got['entry_high'],got['structural_stop']),(102,103,100))
        self.assertEqual(got['first_support_retest_session'],d[-2])
        self.assertEqual(got['setup_first_usable_on'],d[-2])
        self.assertEqual(got['band_computed_asof'],d[-1])
        self.assertEqual(got['resistance_reference'],117)

    def test_no_preconfirmation_retest_or_broken_floor(self):
        r,d,b,code=self.fixture()
        r['confirmed_support_candidates'][0]['known']=10
        self.assertIsNone(defended_retest_band(r,d,b,104))
        r['confirmed_support_candidates'][0]['known']=9
        b[d[-2],code]=replace(b[d[-2],code],l=99)
        self.assertIsNone(defended_retest_band(r,d,b,104))

    def test_no_replacement_of_existing_refused_plan(self):
        r,d,b,_=self.fixture()
        r['representative_plan']={'valid':True}
        with patch('combined_discovery.higher_low_band') as fallback:
            self.assertIsNone(assess_geometry(r,d,b,104))
            fallback.assert_not_called()

    def test_refuses_already_invalidated_plan(self):
        r,d,b,_=self.fixture()
        r['representative_plan']={'reasons':['SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER']}
        self.assertIsNone(assess_geometry(r,d,b,104))

    def test_early_native_candidate_requires_verified_internal_higher_low(self):
        r,d,b,_=self.fixture()
        r['structure']['latest']={'direction':'UP_CANDIDATE','origin_verified':True,
                                   'internal_direction':'UP','degree_conflict':False,
                                   'future_pivots_used':False}
        for p in r['structure']['pivots']:
            p['degree']='INTERNAL'
        got=assess_geometry(r,d,b,104)
        self.assertEqual(got['band_basis'],'EARLY_INTERNAL_HIGHER_LOW_RETEST_RESEARCH')
        self.assertEqual((got['entry_low'],got['entry_high'],got['structural_stop']),(102,103,100))
        for key in ('origin_verified','internal_direction','degree_conflict','future_pivots_used'):
            latest=r['structure']['latest']
            old=latest.pop(key)
            self.assertIsNone(assess_geometry(r,d,b,104))
            latest[key]=old
        r['structure']['pivots'][0]['degree']='MAJOR'
        self.assertIsNone(assess_geometry(r,d,b,104))
