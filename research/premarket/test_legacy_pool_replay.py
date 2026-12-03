import datetime
import tempfile
import unittest
from pathlib import Path

from legacy_pool_replay import accepted_sessions, checked_digest, parse_bars, resolve_stages, technical_flags


class TestLegacyPool(unittest.TestCase):
    def setUp(self):
        d=datetime.date(2026,8,21)
        self.days=[(d+datetime.timedelta(days=i)).strftime('%Y%m%d') for i in range(61)]
        self.blocks={t:{'stk':[{}], 'ksq':[{}]} for t in self.days[1:]}
        self.blocks[self.days[0]]={'stk':[{}]} # before receipt; does not enter data

    def test_ignore_rows_outside_exact_receipt_window(self):
        self.assertEqual(accepted_sessions(self.blocks,self.days[1],self.days[-1],{'stk':1,'ksq':1}),
                         self.days[1:])

    def test_empty_holiday_requires_pair_and_not_counted(self):
        holiday='20260703'
        self.blocks[holiday]={'stk':[],'ksq':[]}
        result=accepted_sessions(self.blocks,self.days[1],self.days[-1],{'stk':1,'ksq':1})
        self.assertEqual(len(result),60)
        self.blocks[self.days[20]]={'stk':[],'ksq':[]}
        with self.assertRaisesRegex(ValueError,'RECEIPT_EXPECTS_60'):
            accepted_sessions(self.blocks,self.days[1],self.days[-1],{'stk':1,'ksq':1})

    def test_nonempty_partial_market_in_bound_is_fatal(self):
        self.blocks[self.days[10]]={'stk':[{}],'ksq':[]}
        with self.assertRaisesRegex(ValueError,'PARTIAL_MARKET'):
            accepted_sessions(self.blocks,self.days[1],self.days[-1],{'stk':1,'ksq':1})

    def test_reject_actual_date_mismatch_even_for_invalid_bar(self):
        with self.assertRaisesRegex(ValueError,'ROW_DATE_MISMATCH'):
            list(parse_bars([{'BAS_DD':'20260910'}],'20260909'))

    def test_digest_mismatch_before_read(self):
        with tempfile.TemporaryDirectory() as p:
            path=Path(p)/'x'
            path.write_bytes(b'not a fixture')
            with self.assertRaisesRegex(ValueError,'SOURCE_SHA256_MISMATCH'):
                checked_digest(path,'0'*64)

    def test_prefilter_pool_and_post_duplicate_pool_are_distinct(self):
        rows=[{'market':'KOSPI','code':'000001'},{'market':'KOSPI','code':'000002'}]
        first={'candidates':rows}
        second={'candidates':rows[:1],'technical_candidate_count':2}
        dup={'blocked_codes':['000002','000003'],'sessions':20}
        self.assertEqual(tuple(map(len,resolve_stages(first,second,dup))),(2,1))
        with self.assertRaisesRegex(ValueError,'ARCHIVED_TECHNICAL_STAGE_MISMATCH'):
            resolve_stages(first,second,dup|{'blocked_codes':[]})

    def test_settings_are_legacy_and_name_gate_is_separate(self):
        seq=[(100+i,102+i,99+i,1000,2e9) for i in range(60)]
        self.assertEqual(technical_flags(seq,.10,'A'),[])
        self.assertEqual(technical_flags(seq,.10,'A바이오'),['BIO_NAME'])
        self.assertIn('RELATIVE_STRENGTH',technical_flags(seq,.20,'A'))


if __name__=='__main__':
    unittest.main()
