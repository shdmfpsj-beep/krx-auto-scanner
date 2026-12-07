import unittest
from datetime import date, timedelta

import pandas as pd

from pit_case_factors import snapshots
from scanner import Bar


class PointInTimeTests(unittest.TestCase):
    def setUp(self):
        self.days=[(date(2026,1,1)+timedelta(days=i)).strftime('%Y%m%d') for i in range(28)]
        self.frame=pd.DataFrame([(d,'KOSPI',c,100,10) for d in self.days for c in ('000001','000002')],
                                columns=['day','market','code','turn','volume'])
        self.bars={(d,c):Bar(100,110,95,100,1000,0) for d in self.days for c in ('000001','000002')}
        self.case=[('000001','KOSPI',self.days[25])]

    def test_only_pre_anchor_observations_influence_factors(self):
        original=snapshots(self.frame,self.bars,self.days,self.case)
        date=self.days[25]
        prefix=self.frame[self.frame.day<date]
        bars={k:v for k,v in self.bars.items() if k[0]<date}
        self.assertEqual(original,snapshots(prefix,bars,self.days,self.case))
        self.assertEqual([r['offset'] for r in original],[-5,-4,-3,-2,-1])
        self.assertTrue(all(r['benchmark_n']==2 and r['relative_return_5d_pp']==0 for r in original))

    def test_future_row_cannot_fill_a_missing_prior_volume(self):
        self.frame.loc[(self.frame.day==self.days[20])&(self.frame.code=='000001'),'volume']=0
        rows=snapshots(self.frame,self.bars,self.days,self.case)
        self.assertTrue(all(r['state']=='INCOMPLETE_OR_NONCOMPARABLE' and 'board_share_bps' not in r
                            for r in rows))
