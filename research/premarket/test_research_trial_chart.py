from datetime import date,timedelta
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from PIL import Image
from research_trial_chart import _FIELDS, _levels, _rows, chart_png


class ResearchChartTest(unittest.TestCase):
    def setUp(self):
        self.asof='20261204'
        self.code='000001'
        self.name='연구'
        self.plan={'code':self.code,'trade_approved':False,
                   'finance':'PENDING_INDEPENDENT_ISSUER_REVIEW',
                   'entry_low':100,'entry_high':101,'structural_stop_close_rule':96,
                   'first_resistance':110}

    def archive(self,missing=False):
        file=BytesIO()
        with ZipFile(file,'w') as z:
            for offset in range(-59,2):
                day=(date.fromisoformat('2026-12-04')+timedelta(days=offset)).strftime('%Y%m%d')
                price=104 if offset<=0 else 999999
                row=dict(zip(_FIELDS,[price,price+2,price-2,price,25,2600]))
                row.update(ISU_CD=self.code,ISU_NM=self.name,BAS_DD=day)
                z.writestr(f'krx_source/stk_bydd_trd_{day}.json',json.dumps({'OutBlock_1':[row]}))
                if not missing or offset != 0:
                    z.writestr(f'krx_source/ksq_bydd_trd_{day}.json',json.dumps({'OutBlock_1':[]}))
        return ZipFile(file)

    def test_no_future_rows_and_metadata_free_png(self):
        with self.archive() as z:
            rows=_rows(z,self.asof,self.code,self.name)
            self.assertEqual((len(rows),rows[-1][0],max(r[5] for r in rows)),(60,self.asof,104))
            with Image.open(BytesIO(chart_png(z,self.asof,self.code,self.name,self.plan))) as image:
                self.assertEqual((image.format,image.size,image.info),('PNG',(1080,1420),{}))

    def test_reject_unsafe_or_wrong_candidate_and_absent_r2(self):
        self.assertIsNone(_levels(self.plan,self.code)[-1])
        for change in ({'trade_approved':True},{'code':'000002'},
                       {'structural_stop_close_rule':95},{'second_resistance':108}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                _levels(self.plan|change,self.code)
        with self.archive() as z,self.assertRaisesRegex(ValueError,'IDENTITY_MISMATCH'):
            _rows(z,self.asof,self.code,'Other')

    def test_requires_same_day_paired_source(self):
        with self.archive(missing=True) as z,self.assertRaisesRegex(ValueError,'PAIRED_SESSIONS'):
            _rows(z,self.asof,self.code,self.name)


if __name__=='__main__':
    unittest.main()
