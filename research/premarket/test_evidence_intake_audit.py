"""Synthetic inputs only. No tests download, select, release or trade."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from evidence_intake_audit import audit, digest, load_pinned


class TestEvidenceIntake(unittest.TestCase):
    def setUp(self):
        self.root=TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.docs=Path(self.root.name)
        self.h=digest(b'fixture-original')
        self.v=digest(b'fixture-original-version-chain')
        (self.docs/self.h).write_bytes(b'fixture-original')
        (self.docs/self.v).write_bytes(b'fixture-original-version-chain')
        self.r=dict(asof='20261211',source_sha256='a'*64,decided_at='2026-12-12T21:49:00+09:00',
                    trade_approved=False,telegram_sends=0,decision='HOLD',
                    archive_expiry='2026-12-14T15:30:00+09:00',signal_active=True,
                    candidate_disposition=[
                        dict(code='000001',geometry_sha256='b'*64,entry_valid_until='2026-12-14T15:30:00+09:00',price_state='ENTRY_READY',veto_reasons=[]),
                        dict(code='000002',geometry_sha256='c'*64,entry_valid_until='2026-12-14T06:30:00+00:00',price_state='NEAR_ENTRY',veto_reasons=[]),
                        dict(code='000003',geometry_sha256='d'*64,price_state='NEAR_ENTRY',veto_reasons=['DUPLICATE'])])
        self.rec=dict(category='AUDIT',subject='000001',geometry_sha256='b'*64,asof='2026-12-11',
                      state='NO_EVENT_IN_SCOPE',official_url='https://dart.fss.or.kr/report',
                      published_at='2026-11-13T12:00:00+09:00',captured_at='2026-12-11T11:00:00+09:00',
                      effective_from='2026-11-13',effective_through='2026-12-11',document_sha256=self.h)
        self.m=dict(schema='DOTS_EVIDENCE_INDEX_V1',asof='2026-12-11',price_sha256='a'*64,
                    trade_approved=False,records=[self.rec])

    def inspect(self):return audit(self.r,self.m,self.docs)

    def test_missing_is_not_clear_or_approval(self):
        result=audit(self.r)
        self.assertEqual(result['global_counts'],{'MISSING':4})
        self.assertEqual(result['pending_by_issuer'],{'000001':8,'000002':8})
        self.assertFalse(result['approval_authorized'])

    def test_good_issuer_does_not_clear_other_issuer_or_global(self):
        result=self.inspect()
        self.assertEqual(result['issuer_checks']['000001']['AUDIT'],'PRESENT_REVIEW_REQUIRED')
        self.assertEqual(result['pending_by_issuer']['000002'],8)
        self.assertEqual(result['global_counts'],{'MISSING':4})
        self.assertEqual(result['operational_decision_unchanged'],'HOLD')

    def test_known_risk_is_not_no_event(self):
        self.rec['state']='EVENT_ACTIVE'
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'ACTIVE_EVENT_REVIEW')

    def test_hash_mismatch_quarantines_one_record(self):
        (self.docs/self.h).write_bytes(b'tampered')
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'DOCUMENT_BYTES_MISMATCH')
        self.assertEqual(self.inspect()['issuer_checks']['000002']['AUDIT'],'MISSING')

    def test_filing_after_close_excluded(self):
        self.rec.update(published_at='2026-12-11T18:00:00+09:00',captured_at='2026-12-12T08:30:00+09:00')
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'CUTOFF_OR_CAPTURE')

    def test_late_download_needs_separate_version_chain_bytes(self):
        self.rec['captured_at']='2026-12-12T11:00:00+09:00'
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'VINTAGE_PROOF_MISSING')
        self.rec['vintage_sha256']=self.h
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'VINTAGE_PROOF_MISSING')
        self.rec['vintage_sha256']=self.v
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'PRESENT_REVIEW_REQUIRED')

    def test_expired_notice(self):
        self.rec['effective_through']='2026-12-10'
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'DATE_OUTSIDE_EFFECTIVE_SCOPE')

    def test_spoofed_hostname(self):
        self.rec['official_url']='https://dart.fss.or.kr.example.invalid/report'
        self.assertEqual(self.inspect()['issuer_checks']['000001']['AUDIT'],'SOURCE_URL')

    def test_post_close_market_export_can_be_checked_without_filing_reconstruction(self):
        self.rec.update(subject='MARKET',category='KOSPI_REGULAR',
                        official_url='https://data.krx.co.kr/view',
                        published_at='2026-12-12T08:00:00+09:00',captured_at='2026-12-12T08:30:00+09:00')
        self.assertEqual(self.inspect()['global_checks']['KOSPI_REGULAR'],'PRESENT_REVIEW_REQUIRED')
        self.assertFalse(self.inspect()['approval_authorized'])

    def test_wrong_geometry_does_not_bless_a_different_plan(self):
        self.rec['geometry_sha256']='z'*64
        with self.assertRaisesRegex(ValueError,'ISSUER_GEOMETRY_MISMATCH'):
            self.inspect()

    def test_duplicate_cannot_overwrite(self):
        self.m['records'].append(deepcopy(self.rec))
        with self.assertRaisesRegex(ValueError,'DUPLICATE_EVIDENCE_RECORD'):
            self.inspect()

    def test_dated_market_restrictions_require_entry_window(self):
        for category in ('HALT','MANAGEMENT','DELISTING','RIGHTS'):
            self.rec.update(category=category,official_url='https://kind.krx.co.kr/notice',
                            effective_through='2026-12-11')
            self.assertEqual(self.inspect()['issuer_checks']['000001'][category],'ENTRY_WINDOW_NOT_COVERED')
            self.rec['effective_through']='2026-12-14'
            self.assertEqual(self.inspect()['issuer_checks']['000001'][category],'PRESENT_REVIEW_REQUIRED')
        self.assertFalse(self.inspect()['approval_authorized'])

    def test_common_rights_scope_must_cover_latest_entry(self):
        self.rec.update(subject='MARKET',category='RIGHTS_COVERAGE',state='SCOPE_DOCUMENTED',
                        official_url='https://data.krx.co.kr/view',effective_through='2026-12-13')
        self.assertEqual(self.inspect()['global_checks']['RIGHTS_COVERAGE'],'ENTRY_WINDOW_NOT_COVERED')
        self.rec['effective_through']='2026-12-14'
        self.assertEqual(self.inspect()['global_checks']['RIGHTS_COVERAGE'],'PRESENT_REVIEW_REQUIRED')
        self.assertEqual(self.inspect()['entry_window_through']['000002'],'2026-12-14')

    def test_short_active_event_not_masked_as_missing_window(self):
        self.rec.update(category='RIGHTS',state='EVENT_ACTIVE',official_url='https://kind.krx.co.kr/notice')
        self.assertEqual(self.inspect()['issuer_checks']['000001']['RIGHTS'],'ACTIVE_EVENT_REVIEW')

    def test_known_next_session_rights_event_is_visible(self):
        self.rec.update(category='RIGHTS',state='EVENT_ACTIVE',official_url='https://kind.krx.co.kr/notice',
                        effective_from='2026-12-14',effective_through='2026-12-14')
        self.assertEqual(self.inspect()['issuer_checks']['000001']['RIGHTS'],'ACTIVE_EVENT_REVIEW')
        self.rec.update(effective_from='2026-12-15',effective_through='2026-12-15')
        self.assertEqual(self.inspect()['issuer_checks']['000001']['RIGHTS'],'DATE_OUTSIDE_EFFECTIVE_SCOPE')

    def test_expiry_beyond_archive_refused(self):
        self.r['candidate_disposition'][0]['entry_valid_until']='2026-12-15T15:30:00+09:00'
        with self.assertRaisesRegex(ValueError,'ENTRY_WINDOW_SCOPE'):
            self.inspect()

    def expire(self):
        self.r.update(decided_at=self.r['archive_expiry'],signal_active=False)
        for row in self.r['candidate_disposition']:
            row['entry_valid_until']=None

    def test_historical_row_at_cutoff_keeps_price_context_not_active_checks(self):
        self.expire()
        result=audit(self.r)
        self.assertFalse(result['signal_active'])
        self.assertEqual(result['historical_only_codes'],['000001','000002'])
        self.assertEqual(result['entry_window_through'],{})
        self.assertEqual(result['issuer_checks'],{})
        self.assertFalse(result['approval_authorized'])

    def test_expired_result_cannot_reuse_old_plan_or_turn_into_cash(self):
        self.expire()
        self.r['candidate_disposition'][0]['entry_valid_until']=self.r['archive_expiry']
        with self.assertRaisesRegex(ValueError,'EXPIRED_PLAN_EXPORTED'):
            audit(self.r)
        self.r['candidate_disposition'][0]['entry_valid_until']=None
        self.r['decision']='CASH'
        with self.assertRaisesRegex(ValueError,'EXPIRED_DECISION_NOT_HOLD'):
            audit(self.r)

    def test_declared_active_disagrees_with_timestamp(self):
        self.expire()
        self.r['signal_active']=True
        with self.assertRaisesRegex(ValueError,'SIGNAL_STATUS_SCOPE'):
            audit(self.r)

    def test_wrong_raw_set_and_manifest_pin(self):
        self.m['price_sha256']='b'*64
        with self.assertRaisesRegex(ValueError,'EVIDENCE_INDEX_SCOPE'):
            self.inspect()
        with self.assertRaisesRegex(ValueError,'PIN_MISMATCH'):
            load_pinned(self.docs/self.h,'c'*64)

if __name__=='__main__':unittest.main()
