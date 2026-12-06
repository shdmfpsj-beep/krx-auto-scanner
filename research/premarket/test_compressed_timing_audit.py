from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch

import pandas as pd

from compressed_timing_audit import trace


class CausalTimelineTest(TestCase):
    def setUp(self):
        self.days=[(date(2026,8,1)+timedelta(days=i)).strftime('%Y%m%d') for i in range(35)]
        self.frame=pd.DataFrame([(d,'KOSPI','000001',1) for d in self.days],
                                columns=['day','market','code','turn'])

    def test_future_entries_never_seen_by_route_or_benchmark(self):
        def stats(frame, days, asof):
            self.assertEqual(frame.day.max(), asof)
            return {}, {}
        def route(days, bars, code, turn, totals, rs):
            self.assertEqual(days[-1], max(turn))
            self.assertEqual(days[-1], max(totals))
            self.assertEqual(days[-1], max(d for d,_ in bars))
            return 'TEST_CAUSAL',None
        with patch('compressed_timing_audit.benchmark_window',stats), patch('compressed_timing_audit.explain',route):
            t=trace((self.frame,self.days,{},None),code='000001',market='KOSPI',
                    asof=self.days[-3],count=2)
        self.assertEqual([r['asof'] for r in t['rows']],self.days[-4:-2])
        self.assertFalse(t['trade_approved'])

    def test_date_and_exact_market_fail_closed(self):
        pnl=(self.frame,self.days,{},None)
        with self.assertRaisesRegex(ValueError,'INVALID_ROUTE'):
            trace(pnl,code='000001',market='KOSPI',asof='20261101')
        t=trace(pnl,code='000001',market='KOSDAQ',asof=self.days[-1],count=1)
        self.assertEqual(t['rows'][0]['first_blocker'],'SYMBOL_OR_MARKET_UNVERIFIED')
