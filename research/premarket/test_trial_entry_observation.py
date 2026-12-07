from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from trial_entry_observation import evaluate, origin
from scanner import Bar


class EntryTests(TestCase):
    day='20261204'
    next='20261207'
    code='000001'
    pinned=(Path('before.zip'),'a'*64)
    following=(Path('after.zip'),'b'*64)

    def setUp(self):
        self.view={'comparison':{'asof':self.day,'status':'VERIFIED_ARCHIVED_COMPARISON'},
              'research_entry_plans':[{'code':self.code,'trade_approved':False,'outside_band':'PASS',
                'entry_low':98,'entry_high':100,'structural_stop_close_rule':96}],
              'trade_approved':False,'delivery_enabled':False,'live_selection_changed':False}
        self.receipt={'asof':self.day,'session_policy':{'asof':self.day,'entry_session':self.next,
                      'entry_valid_until':'2026-12-07T15:30:00+09:00'}}

    @patch('trial_entry_observation.verify_native_evidence')
    def test_wait_and_reject_unverified_scope(self, check):
        check.return_value={'regular_session_certified':False}
        self.assertEqual(evaluate(self.view,self.receipt,self.code,self.pinned)['state'],
                         'AWAITING_EXACT_NEXT_SESSION_SOURCE')
        self.assertEqual(evaluate(self.view,self.receipt,self.code,self.pinned,self.following)['state'],
                         'LATER_ARCHIVE_REGULAR_SCOPE_UNCERTIFIED')
        self.assertEqual(check.call_args.args[-1],self.next)

    @patch('trial_entry_observation.verify_native_evidence')
    @patch('trial_entry_observation.load_archives')
    def test_only_bar_based_observation_if_both_pinned_archives_agree(self, load, check):
        check.side_effect=[{'regular_session_certified':False},
                           {'regular_session_certified':True,'corporate_actions_certified':True}]
        base=Bar(99,102,98,100,200,0)
        seen=Bar(104,106,100,105,200,5)
        load.side_effect=[(None,[self.day],{(self.day,self.code):base},None),
                          (None,[self.day,self.next],{(self.day,self.code):base,
                                                    (self.next,self.code):seen},None)]
        o=evaluate(self.view,self.receipt,self.code,self.pinned,self.following)
        self.assertEqual(o['state'],'TOUCH_ONLY_NOT_A_FILL')
        self.assertFalse(o['trade_approved'])
        self.assertTrue(o['result_is_not_fill'])

    def test_cannot_change_valid_session(self):
        self.receipt['session_policy']['entry_session']='20261208'
        with self.assertRaisesRegex(ValueError,'SESSION_POLICY'):
            origin(self.view,self.receipt,self.code)

    def test_full_regular_bar_cannot_witness_a_partial_or_other_session(self):
        for expiry in ('2026-12-07T13:00:00+09:00',
                       '2026-12-07T16:30:00+09:00',
                       '2026-12-07T15:30:00+00:00',
                       '2026-12-07T15:30:00',
                       'not-a-time'):
            with self.subTest(expiry=expiry):
                self.receipt['session_policy']['entry_valid_until']=expiry
                with self.assertRaisesRegex(ValueError,'SESSION_POLICY'):
                    origin(self.view,self.receipt,self.code)

    def test_equivalent_utc_close_accepted(self):
        self.receipt['session_policy']['entry_valid_until']='2026-12-07T06:30:00+00:00'
        self.assertEqual(origin(self.view,self.receipt,self.code)[:2],(self.day,self.next))
