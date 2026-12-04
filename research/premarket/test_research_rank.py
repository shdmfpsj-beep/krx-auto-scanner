from unittest import TestCase

from research_rank import prioritize


class ResearchRankTests(TestCase):
    def row(self, code, stop, target, relative=2, upper=1000):
        return {'code':code,'relative_5d_pp':relative,'research_plan':{
            'entry_low':upper-5, 'entry_high':upper,'structural_stop':stop,
            'resistance_reference':target}}

    def test_dominance_and_headroom_order_without_disqualification(self):
        stronger=self.row('stronger',960,1150,8)
        less_risk_more_space=self.row('better',980,1180,2)
        below_goal=self.row('short',990,1080,20)
        ranking=prioritize([stronger,below_goal,less_risk_more_space])
        self.assertEqual([x['code'] for x in ranking],['better','stronger','short'])
        self.assertEqual(ranking[1]['research_rank_details']['non_dominated_tier_in_headroom_group'],2)
        self.assertFalse(ranking[-1]['research_rank_details']['resistance_headroom_at_least_10pct'])
        self.assertEqual(ranking[0]['research_plan'],less_risk_more_space['research_plan'])

    def test_tradeoff_same_tier_and_class_threshold_uses_exact_prices(self):
        cards=[self.row('space',950,1200,3),self.row('risk',980,1130,4),
               self.row('rounded-below',999950,1099999,100,1000000)]
        ranking=prioritize(cards)
        self.assertEqual([r['code'] for r in ranking],['risk','space','rounded-below'])
        self.assertEqual([r['research_rank_details']['non_dominated_tier_in_headroom_group']
                          for r in ranking],[1,1,1])

    def test_never_makes_over_cap_valid(self):
        with self.assertRaisesRegex(ValueError,'UNADMITTED_GEOMETRY'):
            prioritize([self.row('unsafe',949,1100)])
