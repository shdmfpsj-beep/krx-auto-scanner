import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from scanner import Bar, Plan, baseline_by_date, features, load_archives, replay, select


class PremarketTest(unittest.TestCase):
    def setUp(self):
        self.p=Plan('20261101','0126Z0','fixture','KOSPI',9800,10000,9500,10600)
        self.days=['20261101','20261102','20261103','20261104','20261105']
        self.bars={('20261101',self.p.code): Bar(10000,10100,9900,10000,99,0)}

    def day(self,x,o,h,l,c,prev=10000,shares=99):
        self.bars[self.days[x],self.p.code]=Bar(o,h,l,c,shares,100*(c/prev-1))

    def replay(self, window=1, hold=1):
        return replay(self.p,self.days,self.bars,window,hold=hold)

    def test_risk_boundary(self):
        with self.assertRaisesRegex(ValueError,'RISK_ABOVE'):
            Plan(self.p.day,self.p.code,self.p.name,self.p.market,9800,10000,9499,11000)

    def test_open_below_stop_is_pass(self):
        self.day(1,9499,10000,9400,10000)
        self.assertEqual(self.replay()['state'],'PASS_OPEN_BELOW_STOP')

    def test_open_below_zone_is_ambiguous(self):
        self.day(1,9700,10100,9700,10000)
        self.assertEqual(self.replay()['state'],'AMBIGUOUS_OPEN_BELOW_ZONE')

    def test_touch_not_fill_from_above(self):
        self.day(1,10100,10200,10000,10000)
        self.assertEqual(self.replay()['state'],'PASS_NO_FILL')

    def test_same_bar_fill_and_stop_is_not_success(self):
        self.day(1,10000,10100,9450,10000)
        self.assertEqual(self.replay()['state'],'AMBIGUOUS_ENTRY_AND_STOP')

    def test_window_never_backfills_past_expiry(self):
        self.day(1,10100,10200,10050,10150)
        self.day(2,10000,10200,9900,10100,10150)
        self.day(3,10100,10200,9900,10100,10100)
        self.assertEqual(self.replay()['state'],'PASS_NO_FILL')
        self.assertEqual(self.replay(2)['entry_day'],self.days[2])

    def test_gap_after_close_stop_counts_actual_next_open_loss(self):
        self.day(1,10100,10200,9800,10000)
        self.day(2,9600,9700,9300,9400)
        self.day(3,9200,9400,9200,9300,9400)
        r=self.replay(1,3)
        self.assertEqual(r['exit_reason'],'CLOSE_STOP')
        self.assertEqual(r['exit_price_assumed'],9200)
        self.assertLess(r['net_pct'],-8)

    def test_known_entry_censored_if_exit_unavailable(self):
        self.day(1,10100,10200,9900,10000)
        self.assertEqual(replay(self.p,self.days[:2],self.bars,1,hold=1)['state'],'CENSORED_AFTER_ENTRY')

    def test_share_change_stops_replay(self):
        self.day(1,10100,10200,9900,10000,shares=100)
        self.assertEqual(self.replay()['state'],'SOURCE_GAP_OR_CORPORATE_ACTION')

    def test_dedup_blocks_twenty_sessions(self):
        d=[x.strftime('%Y%m%d') for x in pd.bdate_range('20260901',periods=32)]
        a=pd.DataFrame([dict(day=x,code='0126Z0',name='fixture',market='KOSPI',turn=3e9,liquid=3e9,
                    c=10000,support=9800,resistance=10600,compression=.3) for x in d])
        self.assertEqual(list(select(a,d,'compression')),[d[0],d[21]])

    def test_no_future_in_features(self):
        d=[x.strftime('%Y%m%d') for x in pd.bdate_range('20260901',periods=30)]
        a=pd.DataFrame([dict(day=x,code='0126Z0',name='fixture',market='KOSPI',turn=3e9,shares=99,
                     c=10000,h=11000 if i==0 else 10200,l=9800,change=0) for i,x in enumerate(d)])
        before=features(a,d)
        a.loc[a.day>d[22],['h','c','turn']]=[20000,18000,9e9]
        after=features(a,d)
        pd.testing.assert_frame_equal(before[before.day<=d[22]],after[after.day<=d[22]])
        self.assertGreater(len(before[before.day<=d[22]]),0)

    def test_bad_source_hash_prevents_load(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'unit.zip'
            p.write_bytes(b'x')
            with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA256_MISMATCH'):
                load_archives([(p,'0'*64)])

    def test_cash_is_explicit_not_inferred_from_missing_days(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'unit.zip'
            content={'asof':self.days[0],'operational_status':'CASH_NO_ELIGIBLE'}
            with ZipFile(p,'w') as z:
                z.writestr('candidate_decisions.json',json.dumps(content|{'candidates':[]}))
                z.writestr('execution_outcome.json',json.dumps(content|{'selected_count':0,'program_status':'COMPLETED'}))
            got,_=baseline_by_date([(p,hashlib.sha256(p.read_bytes()).hexdigest())],self.days,{})
            self.assertEqual(got,{self.days[0]:[]})


if __name__=='__main__':
    unittest.main()
