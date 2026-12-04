from unittest import TestCase

from discovery_coverage import route_labels, run


class DiscoveryCoverageTests(TestCase):
    def test_overlaps_record_once_and_exclusive_peer_path_is_possible(self):
        a={'data':'OBSERVED','flag':'OBSERVED_ATTENTION_PICKUP',
           'prior20_median_daily_turnover_krw':2_000_000_000}
        strength={'positive_and_top_quartile':True}
        self.assertEqual(route_labels(a,strength,None,None,{'ok':True},{'ok':True}),
                         ('SAME_SESSION','PRIOR_TURNOVER','LIQUID_PEER_PERSISTENCE'))
        self.assertEqual(route_labels(a|{'flag':'NO_PICKUP'},strength,None,None,None,{'ok':True}),
                         ('LIQUID_PEER_PERSISTENCE',))
        self.assertEqual(route_labels(a|{'flag':'PRICE_ALREADY_EXPANDED'},strength,
                                      None,None,None,{'ok':True}),())

    def test_no_unbounded_replay_or_duplicate_dates(self):
        for dates in ([],['20261001']*2,[str(x) for x in range(7)]):
            with self.assertRaisesRegex(ValueError,'SELECT_ONE_TO_SIX'):
                run([],dates)
