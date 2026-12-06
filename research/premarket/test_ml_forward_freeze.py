from unittest import TestCase
import pandas as pd

from ml_forward_freeze import FEATURES,partitions


class FreezeTests(TestCase):
    def fixture(self):
        rows=[('20261105','000001','20261112',1.0),('20261106','000001','20261113',0.0),
              ('20261126','000001','20261204',1.0),('20261204','000001','20261211',1.0),
              ('20261207','000001','20261214',1.0)]
        return pd.DataFrame([dict(day=d,market='KOSPI',code=c,label_end_5=e,label_rapid5=y,
                                  **{f:0.0 for f in FEATURES}) for d,c,e,y in rows])

    def test_current_rows_are_scorable_without_future_label_and_labels_never_passed(self):
        x=self.fixture()
        x.loc[x.day.eq('20261204'),'label_rapid5']=float('nan')
        train,current=partitions(x,'20261204')
        self.assertEqual(list(train.day),['20261105','20261106'])
        self.assertEqual(len(current),1)
        self.assertTrue(all(not k.startswith('label_') for k in current.columns))

    def test_cross_market_duplicate_cannot_rank_twice(self):
        x=self.fixture()
        alt=x.iloc[[-1]].copy()
        alt.loc[:,'market']='KOSDAQ'
        with self.assertRaisesRegex(ValueError,'POINT_IN_TIME'):
            partitions(pd.concat([x,alt]),'20261204')

    def test_unknown_session_fails(self):
        with self.assertRaisesRegex(ValueError,'UNOBSERVED_SESSION'):
            partitions(self.fixture(),'20261203')
