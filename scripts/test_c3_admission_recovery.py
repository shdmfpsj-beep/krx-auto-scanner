"""Actual admission incident and closed-session recovery, without any sends."""
import copy
import json
from datetime import datetime
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from c3_schedule_guard import assess, completed_state, verified_admission_only
from test_c3_schedule_guard import Fake, env, prior, bundle

ROOT=Path(__file__).resolve().parents[1]
INCIDENT=json.loads((ROOT/'release_checks/operating_recovery/Admission_46388807030.json').read_text())
NOW=datetime.fromisoformat('2026-11-30T19:00:00+09:00')


def owner():
    result=env()
    result.update(GITHUB_RUN_ID='46390000000',GITHUB_EVENT_NAME='workflow_dispatch',
        GITHUB_ACTOR='shdmfpsj-beep',GITHUB_TRIGGERING_ACTOR='shdmfpsj-beep',
        C3_MANUAL_ASOF='',C3_OPERATION_REQUEST_ID='',C3_MANUAL_LIVE_DELIVERY='true',
        C3_FINANCIAL_MODEL='balanced',C3_APPROVAL_POLICY='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2')
    return result


class IncidentClient(Fake):
    def __init__(self,fixture=None):
        self.fixture=copy.deepcopy(fixture or INCIDENT)
        super().__init__([self.fixture['run']])
    def call(self,path,**kw):
        if path.endswith('/jobs?per_page=100'):
            return dict(jobs=self.fixture['jobs'],total_count=2)
        return super().call(path,**kw)
    def load(self,client,run,admission=False):
        assert admission
        return {'admission.json':self.fixture['admission'],'_archive':self.fixture['artifact']}


class AdmissionRecoveryTests(unittest.TestCase):
    def test_financial_timeout_preserves_first_error_without_missing_selection_reads(self):
        from c3_delivery_outcome import pre_delivery_failure,finalize
        from c3_schedule_guard import verified_pre_delivery_failure
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'receipt.json').write_text(json.dumps(dict(asof='20261130')))
            result=pre_delivery_failure(root,'FINANCIAL_COLLECTION','FINANCIAL_COLLECTION_DID_NOT_COMPLETE','700')
            before=(root/'execution_outcome.json').read_bytes()
            self.assertEqual(finalize(root),result)
            self.assertEqual((root/'execution_outcome.json').read_bytes(),before)
            self.assertFalse((root/'financial_selection_research.json').exists())
            self.assertEqual(result['operational_status'],'HOLD_DATA_INCOMPLETE')
            data={p.name:json.loads(p.read_text()) for p in root.glob('*.json')}
            jobs=[dict(name='admit',conclusion='success'),dict(name='top5',conclusion='failure',steps=[
                dict(name='Evaluate dated OpenDART evidence for selected TOP5 (research only)',conclusion='failure'),
                dict(name='Validate delivery on every run; send only on scheduled main',conclusion='skipped')])]
            self.assertTrue(verified_pre_delivery_failure(data,'20261130',dict(id=700),jobs))
            jobs[1]['steps'][1]['conclusion']='success'
            self.assertFalse(verified_pre_delivery_failure(data,'20261130',dict(id=700),jobs))
            bad=data['review_delivery_result.json'];bad['photos']=[dict(telegram_message_id=9)]
            (root/'review_delivery_result.json').write_text(json.dumps(bad))
            with patch('builtins.print'):failed=finalize(root)
            self.assertEqual(failed['operational_status'],'ERROR')
            self.assertEqual(failed['first_error'],'FINANCIAL_COLLECTION_DID_NOT_COMPLETE')
    def test_main_policy_deployment_preview_cannot_authorize_live_delivery(self):
        from c3_delivery_authorization import approved_manual_delivery
        client=Fake();context=env();context.update(GITHUB_EVENT_NAME='push',C3_MANUAL_LIVE_DELIVERY='false')
        result=assess(client,context,NOW,load_archive=client.load)
        self.assertEqual(result['status'],'PREVIEW_ONLY');self.assertTrue(result['execute'])
        self.assertFalse(approved_manual_delivery(context,result['asof'],result['entry_valid_until'],NOW))
        self.assertFalse(client.calls)
        with self.assertRaises(ValueError):assess(client,dict(context,C3_MANUAL_LIVE_DELIVERY='true'),NOW)
        with self.assertRaises(ValueError):assess(client,dict(context,GITHUB_REF_NAME='feature'),NOW)
    def test_actual_owner_guard_failure_proves_skipped_scanner_without_faking_a_cash(self):
        client=IncidentClient()
        result=assess(client,owner(),NOW,load_archive=client.load)
        self.assertEqual(result['asof'],'20261130')
        self.assertEqual(result['entry_valid_until'],'2026-12-01T15:30:00+09:00')
        self.assertEqual(result['status'],'RUN');self.assertTrue(result['execute'])
        self.assertEqual(result['recovery_proofs'][0]['proof'],'VERIFIED_ADMISSION_FAILURE_NO_EXECUTION')
        self.assertFalse(client.posts());self.assertFalse(client.markers)
    def test_actual_admission_only_failure_does_not_count_as_a_started_operation(self):
        client=IncidentClient()
        result=assess(client,env(),datetime.fromisoformat('2026-12-01T08:00:00+09:00'),load_archive=client.load)
        self.assertTrue(result['execute']);self.assertEqual(result['status'],'RUN')
        self.assertFalse(result['automatic_retry'])
        self.assertEqual(result['recovery_proofs'][0]['proof'],'VERIFIED_ADMISSION_FAILURE_NO_EXECUTION')
    def test_started_scanner_failure_still_cannot_be_automatically_retried(self):
        fixture=copy.deepcopy(INCIDENT);fixture['jobs'][1].update(conclusion='failure',steps=[dict(name='collect',conclusion='failure')])
        client=IncidentClient(fixture)
        result=assess(client,env(),datetime.fromisoformat('2026-12-01T08:00:00+09:00'),load_archive=client.load)
        self.assertFalse(result['execute']);self.assertEqual(result['status'],'BLOCKED_PREVIOUS_FAILED_RUN')
    def test_previous_session_reservation_does_not_block_a_new_session(self):
        client=Fake();client.markers['receipts/c3_review_daily/20261127.json']=dict(asof='20261127',run_id='46210899970')
        self.assertTrue(assess(client,owner(),NOW,load_archive=client.load)['execute'])
        self.assertEqual(len(client.markers),1)
    def test_current_reservation_still_blocks_every_recovery(self):
        client=IncidentClient();client.markers['receipts/c3_review_daily/20261130.json']=dict(asof='20261130')
        self.assertEqual(assess(client,owner(),NOW,load_archive=client.load)['status'],'SKIP_EXISTING_DELIVERY_RESERVATION')
    def test_unknown_failure_unverified_hash_or_executed_top5_still_block(self):
        for kind in ('unknown','digest','top5'):
            fixture=copy.deepcopy(INCIDENT)
            if kind=='unknown':fixture['admission']['reason']='GUARD_FAILURE_NO_AUTOMATIC_RETRY'
            if kind=='digest':fixture['artifact']['verified']=False
            if kind=='top5':fixture['jobs'][1]['steps']=[dict(name='unexpected',conclusion='success')]
            client=IncidentClient(fixture)
            result=assess(client,owner(),NOW,load_archive=client.load)
            self.assertFalse(result['execute']);self.assertEqual(result['status'],'BLOCKED_PREVIOUS_SEND_UNCERTAIN')
    def test_wrong_actor_does_not_recover_a_previous_authorization_error(self):
        fixture=copy.deepcopy(INCIDENT);fixture['run']['triggering_actor']['login']='other'
        client=IncidentClient(fixture)
        self.assertFalse(assess(client,owner(),NOW,load_archive=client.load)['execute'])
    def test_admission_error_in_a_previous_session_cannot_poison_later_sessions(self):
        client=IncidentClient()
        result=assess(client,owner(),datetime.fromisoformat('2026-12-01T18:00:00+09:00'),load_archive=client.load)
        self.assertEqual(result['asof'],'20261201');self.assertTrue(result['execute'])
        self.assertEqual(result['recovery_proofs'],[])
    def test_same_day_afternoon_completion_is_in_the_full_history_window(self):
        data=bundle()
        for row in data.values():
            if isinstance(row,dict) and row.get('asof')=='20261125':row['asof']='20261130'
        client=Fake([prior(created_at='2026-11-30T09:00:00Z')],data)
        result=assess(client,env(),NOW,load_archive=client.load)
        self.assertEqual(result['status'],'SKIP_NON_ENTRY_SESSION')
        context=owner();context.update(GITHUB_EVENT_NAME='schedule')
        # The same evening is not an operating morning; an owner manual run
        # must nevertheless inspect afternoon history instead of starting at 21h.
        with unittest.mock.patch('c3_schedule_guard.prior_jobs',return_value=[
            dict(name='admit',status='completed',conclusion='success'),
            dict(name='top5',status='completed',conclusion='success')]):
            result=assess(client,owner(),NOW,load_archive=client.load)
        self.assertEqual(result['status'],'SKIP_COMPLETED')
    def test_empty_preview_is_not_a_completed_live_operation(self):
        data=bundle();data['delivery_result.json']['delivery_mode']='PREVIEW'
        self.assertEqual(completed_state(data,'20261125'),'PREVIEW_ONLY')
    def test_weekend_or_holiday_scheduled_event_does_not_trade_the_previous_session(self):
        for clock in ('2026-12-05T08:00:00+09:00','2026-12-25T08:00:00+09:00'):
            client=Fake();result=assess(client,env(),datetime.fromisoformat(clock),load_archive=client.load)
            self.assertEqual(result['status'],'SKIP_NON_ENTRY_SESSION');self.assertFalse(client.calls)


if __name__=='__main__':unittest.main()
