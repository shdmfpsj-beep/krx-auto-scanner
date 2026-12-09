import unittest
from datetime import datetime
from unittest.mock import Mock, patch
from restore_krx_checkpoints import restore

class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.cache=Mock()
        self.cache.get.return_value=None
        self.cutoff=datetime.fromisoformat('2026-12-10T08:38:00+09:00')
        self.t=datetime.fromisoformat('2026-12-10T08:15:00+09:00')
        self.inputs=[('partial','20261209','a'*64,'11','a'),('partial','20261209','b'*64,'22','b')]
    def test_merge_disjoint_partial_and_leave_old_missing(self):
        A={('20261209','stk_bydd_trd'):(b'A',b'',[], 'a'*64,self.t)}
        B={('20261209','ksq_bydd_trd'):(b'B',b'',[], 'b'*64,self.t)}
        with patch('restore_krx_checkpoints.expected_sessions',return_value=['20261208','20261209']), patch(
          'restore_krx_checkpoints.inspect',side_effect=[({},A),({},B)]):
            r=restore('20261209',self.cutoff,self.inputs,self.cache)
        self.assertEqual(len(r['pending']),2)
        self.assertEqual(self.cache.put.call_count,2)
        self.assertFalse(r['delivery_authorized'])
    def test_conflict_and_future_fail_before_write(self):
        A={('20261209','stk_bydd_trd'):(b'A',b'',[], 'a'*64,self.t)}
        for value,error in [( (b'B',b'',[], 'b'*64,self.t),'OVERLAP_CONFLICT'),
             ((b'A',b'',[], 'a'*64,datetime.fromisoformat('2026-12-10T08:39:00+09:00')),'OBSERVED_AFTER_CUTOFF')]:
            B={('20261209','stk_bydd_trd'):value}
            with patch('restore_krx_checkpoints.expected_sessions',return_value=['20261209']), patch(
                'restore_krx_checkpoints.inspect',side_effect=[({},A),({},B)]):
                with self.assertRaisesRegex(ValueError,error):
                    restore('20261209',self.cutoff,self.inputs,self.cache)
        self.cache.put.assert_not_called()
