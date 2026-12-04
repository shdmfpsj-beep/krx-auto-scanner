from unittest import TestCase

import pandas as pd

from share_dispersion import displacement


class ShareDispersionTests(TestCase):
    def data(self, spike=(21,22), broken=False):
        d=[f'{i:04}' for i in range(24)]
        frame=pd.DataFrame([{'day':day,'code':f'{mi}{n:05}','market':m,'c':100,
                     'shares':101 if broken and i==21 and n==0 else 100, 'change':0,
                     'turn':(4_000_000_000 if n==0 and i in spike else 2_500_000_000)
                              * (10 if i==20 else 1)}
                for mi,m in enumerate(('KOSPI','KOSDAQ')) for n in range(12)
                for i,day in enumerate(d)])
        return frame,d

    def test_synchronous_market_jump_not_a_stock_signal(self):
        f,d=self.data(spike=())
        self.assertEqual(displacement(f,d,d[22],min_cohort=10),{})

    def test_only_causal_repeated_share_gains_with_comparable_data(self):
        f,d=self.data()
        found=displacement(f,d,d[22],min_cohort=10)
        self.assertEqual(set(found),{'000000','100000'})
        self.assertEqual(found['000000'][2]['unusual_share_sessions'],[d[21],d[22]])
        f.loc[f.day==d[23],'turn']*=1000
        self.assertEqual(displacement(f,d,d[22],min_cohort=10),found)
        f,d=self.data(broken=True)
        self.assertEqual(displacement(f,d,d[22],min_cohort=10),{})
        f,d=self.data(spike=(22,))
        self.assertEqual(displacement(f,d,d[22],min_cohort=10),{})
