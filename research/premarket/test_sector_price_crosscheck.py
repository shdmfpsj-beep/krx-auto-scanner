import unittest
from sector_price_crosscheck import FIELDS, integer, match


class SecondaryCrosscheckTests(unittest.TestCase):
    def test_exact_large_turnover_and_no_lossy_rounding(self):
        self.assertEqual(integer('9876543219876.0'),9876543219876)
        with self.assertRaises(ValueError):
            integer('1.5')
        with self.assertRaises(ValueError):
            integer('NaN')

    def test_exact_board_not_subset_or_wrong_day(self):
        n={'ISU_CD':'000001','MKT_NM':'KOSPI','BAS_DD':'20261207'}|{k:'100' for k in FIELDS.values()}
        s={'ticker':'000001','Date':'2026-12-07'}|{k:'100.0' for k in FIELDS}
        self.assertTrue(match('KOSPI',[n],[s],'20261207')['equal'])
        self.assertFalse(match('KOSPI',[n,n|{'ISU_CD':'000002'}],[s],'20261207')['equal'])
        m=match('KOSPI',[n],[s|{'Volume':'99'}],'20261207')
        self.assertEqual(m['differences_by_field'],{'Volume':1})
        self.assertFalse(m['equal'])
        with self.assertRaises(ValueError):
            match('KOSPI',[n],[s|{'Date':'2026-12-08'}],'20261207')

if __name__=='__main__':
    unittest.main()
