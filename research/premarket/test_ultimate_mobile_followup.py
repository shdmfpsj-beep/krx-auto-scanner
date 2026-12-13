import unittest
from ultimate_reality import mobile


class FollowupMobileTests(unittest.TestCase):
    def report(self, *rows, state='READ_ONLY_PRICE_OBSERVATIONS_NOT_FILLS'):
        return mobile(dict(asof='20261211', decision='REVIEW_DATA_PENDING',
                           market_raw_rows=2770, market_scanned=2521, native_top5=0,
                           top=[], review=[], watch=[], followup=dict(state=state, rows=rows)))

    def test_verified_targets_are_shown_as_price_observations(self):
        out=self.report(dict(code='123456', scope_certified=True,
                     state='RECORDED_BAND_EDGE_PRICE_NOT_A_FILL',
                     r1_evidence='DAILY_HIGH_AT_OR_ABOVE_TARGET_NOT_A_FILL',
                     r2_evidence='DAILY_HIGH_BELOW_TARGET'))
        self.assertIn('R1 고가가 저항가 이상 · 체결·순서 미확인',out)
        self.assertIn('R2 고가가 저항가 미만',out)

    def test_uncertified_row_cannot_show_target_evidence(self):
        out=self.report(dict(code='123456', scope_certified=False,
                     state='DAILY_PRICE_SCOPE_UNVERIFIED',
                     r1_evidence='DAILY_HIGH_AT_OR_ABOVE_TARGET_NOT_A_FILL'))
        self.assertIn('검증된 관측 없음',out)
        self.assertNotIn('R1 고가가 저항가 이상',out)

    def test_pending_and_legacy_rows(self):
        self.assertIn('공식 자료 대기', self.report(state='AWAITING_OFFICIAL_NEXT_SESSION_AFTER_0800'))
        out=self.report(dict(code='123456', state='BAND_EDGE_ONLY_NOT_A_FILL'))
        self.assertIn('기존 기록',out)
        self.assertNotIn('R1 고가',out)


if __name__ == '__main__':
    unittest.main()
