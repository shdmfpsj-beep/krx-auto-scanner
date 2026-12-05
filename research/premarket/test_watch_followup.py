import unittest
from watch_followup import enforce_consecutive, restrict_handoff, NEW_TECHNICAL, run


class WatchFollowupTest(unittest.TestCase):
    def test_exact_calendar_rejects_missing_session(self):
        enforce_consecutive('20261127',['20261126','20261127','20261130'])
        with self.assertRaisesRegex(ValueError,'FOLLOWUP_SESSION_GAP'):
            enforce_consecutive('20261127',['20261127','20261130','20261201'])

    def test_trade_stays_blocked_even_after_technical_confirmation(self):
        self.assertEqual(restrict_handoff(NEW_TECHNICAL,{},{}),
                         ('NO_NEW_PLAN_NATIVE_OR_HARD_GATE',None))
        self.assertEqual(restrict_handoff('WATCH',{'should_not_leak':True},{}),('WATCH',None))
        state,plan=restrict_handoff(NEW_TECHNICAL,{'fixed_stop':100},{'research_gate_pass':True})
        self.assertEqual(state,NEW_TECHNICAL)
        self.assertFalse(plan['trade_approved'])
        self.assertEqual(plan['outside_band'],'PASS')
        self.assertEqual(plan['finance_state'],'PENDING_INDEPENDENT_ISSUER_REVIEW')

    def test_five_session_hard_limit(self):
        with self.assertRaisesRegex(ValueError,'FOLLOWUP_LIMIT'):
            run(None,[None]*6)
