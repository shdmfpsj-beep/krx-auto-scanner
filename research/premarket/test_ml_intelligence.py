from datetime import date,timedelta
from unittest import TestCase

import pandas as pd
from pandas.testing import assert_frame_equal
from ml_intelligence import FEATURES,build,time_split


def source(n=48):
    days=[(date(2026,9,1)+timedelta(days=i)).strftime('%Y%m%d') for i in range(n)]
    q=[]
    for k in ('000001','000002'):
        prev=100
        for i,d in enumerate(days):
            price=100+i+(i%3 if k=='000002' else 0)
            q.append((d,'KOSPI',k,price,price+2,price-2,price*30_000_000,
                      30_000_000,100_000_000,(price/prev-1)*100))
            prev=price
    return pd.DataFrame(q,columns='day market code c h l turn qty shares change'.split()),days


class LeakageControls(TestCase):
    def test_future_replacement_does_not_change_trailing_features(self):
        raw,days=source()
        full=build(raw,days)
        cut=days[35]
        part=build(raw.loc[raw.day.le(cut)],days[:36])
        cols=['day','market','code',*FEATURES]
        assert_frame_equal(full.loc[full.day.le(cut),cols].reset_index(drop=True),
                           part[cols].reset_index(drop=True))
        self.assertTrue(part.loc[part.day.eq(cut),'label_rapid5'].isna().all())

    def test_label_window_touching_first_validation_date_is_purged(self):
        raw,days=source()
        t=build(raw,days)
        train,hold=time_split(t,days[38],days[42])
        self.assertLess(train.label_end_5.max(),hold.day.min())
        self.assertNotIn(days[33],train.day.tolist())
        self.assertTrue(hold.day.isin(days[38:43]).all())

    def test_missing_session_has_no_future_label(self):
        raw,days=source()
        t=build(raw.loc[raw.day.ne(days[36])],days)
        self.assertTrue(t.loc[t.day.eq(days[34]),'label_rapid5'].isna().all())

    def test_label_matches_independently_read_traded_closes(self):
        raw,days=source()
        t=build(raw,days)
        z=t[t.day.eq(days[35])]
        for row in z.itertuples(index=False):
            h=raw.loc[raw.code.eq(row.code)].set_index('day').c
            expected=float(max(h[d] for d in days[36:41])*10>=h[days[35]]*11)
            self.assertEqual(row.label_rapid5,expected)
            self.assertAlmostEqual(row.label_return_5,h[days[40]]/h[days[35]]-1)
