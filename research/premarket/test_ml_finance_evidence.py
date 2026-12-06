from datetime import datetime
from unittest import TestCase
from ml_finance_evidence import EDITION, before_cutoff, issuer_evidence

cut=datetime.fromisoformat('2026-12-01T15:30:00+09:00')
snap=dict(asof='20261201',data_source=EDITION,financial_observed_on='2026-12-01',
          collection_time_utc='2026-12-01T05:00:00+00:00',point_in_time_snapshot_verified=True)
item=dict(filing_date='2026-03-25',annual_receipt_no='20260325000001',
          interim_filing_date='2026-11-13',interim_receipt_no='20261113000002',
          financial_verdict='QUALIFIED',financial_evidence_complete=True)


class FinanceAsOf(TestCase):
    def test_next_morning_selection_verdict_does_not_become_asof_feature(self):
        late=snap|dict(financial_observed_on='2026-12-02',collection_time_utc='2026-12-01T23:05:00+00:00')
        self.assertEqual(issuer_evidence(late,item,cut),'FIRST_OBSERVED_AFTER_CUTOFF')

    def test_old_filing_dates_do_not_certify_archive(self):
        self.assertEqual(issuer_evidence(snap|dict(point_in_time_snapshot_verified=False),item,cut),
                         'NO_POINT_IN_TIME_CERTIFICATION')

    def test_confirmed_evidence_is_a_feature_only_after_strict_prior_filing(self):
        self.assertEqual(issuer_evidence(snap,item,cut),'FINANCE_FEATURE_AVAILABLE_NOT_TRADE_APPROVAL')
        self.assertEqual(issuer_evidence(snap,item|dict(interim_filing_date='2026-12-01',
                         interim_receipt_no='20261201000001'),cut),'CANNOT_PROVE_FILING_BEFORE_CUTOFF')
        self.assertEqual(issuer_evidence(snap,item|dict(interim_filing_date='2026-11-14'),cut),
                         'ISSUER_RECEIPT_NOT_ALIGNED')
