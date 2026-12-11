from datetime import datetime
import unittest

from work_mobile_validity import render

EXP='2026-12-11T15:30:00+09:00'
ASOF='2026-12-10'
AT=datetime.fromisoformat(EXP)
BEFORE=datetime.fromisoformat('2026-12-11T06:29:59+00:00')
ROW={'code':'000001','name':'<시험>','trade_approved':False,'state':'REVIEW_MISSING_APPROVAL_EVIDENCE',
     'entry_status':'NEAR_ENTRY','entry_valid_until':EXP,'close':110,'entry_low':98,'entry_high':100,
     'stop_ref':95,'r1_ref':120,'r2_ref':None,'risk_pct':5.0}
REPORT={'schema':'C3_ULTIMATE_WORK_TECHNICAL_PREVIEW_V1','source':'WORK_NO_SEND_CHECKPOINT',
        'asof':'20261210','decision':'REVIEW_MISSING_APPROVAL_EVIDENCE','top':[],
        'native_production_receipt':False,'trade_approved':False,'orders_enabled':False,
        'delivery_enabled':False,'entry_valid_until':EXP,'nextgen_price_references':[ROW]}


class PreviewTest(unittest.TestCase):
    def test_boundary_expiration_and_date_pin(self):
        self.assertIn('기술 검토 시한',render(REPORT,ASOF,BEFORE))
        after = render(REPORT,ASOF,AT)
        self.assertIn('만료 · 역사적 참고만',after)
        self.assertIn('2026-12-11 15:30 KST',after)
        self.assertIn('120원 / 미확인',after)
        self.assertIn('5.00%',after)
        self.assertIn('&lt;시험&gt;',after)

    def test_missing_data_does_not_recycle_prices(self):
        for r in (None,REPORT):
            html=render(r,'2026-12-11',AT)
            self.assertIn('검증 자료 미확보',html)
            self.assertNotIn('000001',html)
            self.assertNotIn('120원',html)

    def test_watch_hides_technical_levels(self):
        r=REPORT|{'nextgen_price_references':[ROW|{'state':'WATCH','entry_status':'WATCH'}]}
        page=render(r,ASOF,AT)
        self.assertIn('WATCH · 관찰 전용 · 신규 진입가 없음',page)
        self.assertNotIn('120원',page)
        self.assertNotIn('구간 상단 기준 계획 위험',page)

    def test_wrong_flags_bad_band_bad_expiry_rejected(self):
        with self.assertRaises(ValueError):
            render(REPORT|{'trade_approved':True},ASOF,AT)
        for patch in ({'stop_ref':94},{'risk_pct':4},{'r2_ref':119},{'entry_valid_until':EXP[:-6]}):
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                render(REPORT|{'nextgen_price_references':[ROW|patch]},ASOF,AT)
        with self.assertRaisesRegex(ValueError,'OFFSET'):
            render(REPORT,ASOF,AT.replace(tzinfo=None))


if __name__=='__main__':
    unittest.main()
