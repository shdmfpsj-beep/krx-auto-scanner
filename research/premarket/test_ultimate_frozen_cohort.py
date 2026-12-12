from unittest import TestCase
from ultimate_frozen_cohort import attach
from ultimate_first_pullback import ROUTE
from research_rank import prioritize

D='20261210'
def signal(**kw):
    return dict(code='001001',route=ROUTE,asof=D,turnover_lead_on='20261204',breakout_on='20261207',
                first_retest_on='20261209',reclaim_on=D,entry_low=1000,entry_high=1020,structural_stop=980,
                resistance_reference=1150,entry_state='B_GEOMETRY_RETRACE_OR_PASS',
                trade_approved=False,finance='REVIEW_REQUIRED',expires_next_session=True)|kw

class FrozenCohort(TestCase):
    def test_new_existing_strategy_connects_to_same_technical_queue(self):
        rows=attach([], [signal()], {'001001':{'relative_to_median_5d_pp':2}}, {}, D)
        row,=prioritize(rows)
        self.assertEqual(row['finance_state'],'NOT_ADJUDICATED_IN_NATIVE_POOL')
        self.assertEqual(row['research_plan']['entry_high'],1020)
        self.assertEqual(row['research_plan']['entry_state'],'WAIT_FOR_PULLBACK_INTO_BAND_OR_PASS')
        self.assertNotIn('score',row)

    def test_same_issuer_does_not_receive_new_plan_or_points(self):
        existing={'code':'001001','score':77,'research_plan':{'entry_high':1015}}
        row,=attach([existing],[signal()],{}, {},D)
        self.assertEqual(row['score'],77)
        self.assertEqual(row['research_plan'],existing['research_plan'])
        self.assertEqual(row['also_observed_routes'],[ROUTE])
        self.assertNotIn('also_observed_routes',existing)

    def test_fake_unlock_same_day_and_overrisk_rejected(self):
        for row in (signal(finance='CORE_PASS'),signal(first_retest_on=D),signal(structural_stop=960)):
            with self.assertRaisesRegex(ValueError,'INVALID_FIRST_PULLBACK_HANDOFF'):
                attach([], [row], {'001001':{'relative_to_median_5d_pp':2}}, {}, D)
