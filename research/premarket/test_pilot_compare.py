from unittest import TestCase

from discovery_handoff import ROLE
from pilot_compare import EXTRA,NATIVE,mobile_summary


class PilotComparisonTests(TestCase):
    def fixture(self):
        safety={'live_selection_changed':False,'delivery_enabled':False,'trade_approved':False}
        rows=[{'code':'123456','source':NATIVE,'research_plan':None},
              {'code':'123457','source':EXTRA,'finance_state':'NOT_ADJUDICATED_IN_NATIVE_POOL'}]
        return safety|{'schema':ROLE,'state':'NATIVE_JOINED_RESEARCH_ONLY','requested_asof':'20261203',
            'research_shortlist_size':1,'result':safety|{'asof':'20261203','production_top5_unchanged':1,
                 'research_shortlist_size':1,'diagnostics':{},'rows':rows}}

    def test_same_date_native_and_unapproved_research_are_separate(self):
        out=mobile_summary(self.fixture())
        self.assertEqual((out['native_top5_count'],out['additional_technical_count'],
                          out['additional_trade_approved_count']),(1,1,0))
        self.assertEqual(out['research_review_only'][0],
                         {'code':'123457','stage':'TECHNICAL_ONLY_INDEPENDENT_FINANCE_REQUIRED'})

    def test_data_missing_cannot_look_like_zero(self):
        a=self.fixture()|{'state':'HOLD_RESEARCH_INPUT','reason':'DATA_MISSING'}
        self.assertIsNone(mobile_summary(a)['native_top5_count'])
        self.assertIsNone(mobile_summary(a)['additional_trade_approved_count'])

    def test_duplicate_mismatched_and_live_inputs_fail(self):
        a=self.fixture()
        a['result']['rows'][1]['code']='123456'
        with self.assertRaisesRegex(ValueError,'DUPLICATE'):
            mobile_summary(a)
        a=self.fixture()
        a['result']['asof']='20261204'
        with self.assertRaisesRegex(ValueError,'NOT_MATCHING'):
            mobile_summary(a)
        with self.assertRaisesRegex(ValueError,'NOT_A_SAFE'):
            mobile_summary(self.fixture()|{'delivery_enabled':True})
