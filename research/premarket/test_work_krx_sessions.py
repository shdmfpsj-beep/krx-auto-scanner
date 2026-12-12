from pathlib import Path
from unittest import TestCase
from tempfile import TemporaryDirectory
from work_krx_sessions import load_panel,history,delivery,write,read,datetime,timezone,duplicate_scope_verified
class Sessions(TestCase):
    def test_missing_ledger(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'HISTORY'):history('20261210',[],Path(tmp))
    def test_twenty_not_twenty_one(self):
        with TemporaryDirectory() as tmp:
            repo=Path(tmp);d=repo/'receipts/c3_top5_daily'
            days=['202611%02d'%i for i in range(1,23)]
            write(repo/'reports/c3_paper/paper_ledger.json',dict(positions={}))
            for i in (0,1,20,21):write(d/(days[i]+'.json'),dict(asof=days[i],selected_codes=[str(i).zfill(6)]))
            blocked,scope=history(days[-1],days,repo)
            self.assertEqual(blocked,{'000001','000020'})
            self.assertTrue(duplicate_scope_verified(scope,days,blocked,days[-1]))
    def test_wrong_day_or_approval(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for date,approved in [('20261209',False),('20261210',True)]:
                write(p/'shared_panel.json',dict(schema='C3_WORK_SHARED_RAW_PANEL_V1',asof=date,source=dict(asof=date),trade_approved=approved))
                with self.assertRaisesRegex(ValueError,'PANEL_SCOPE'):load_panel('20261210',p,datetime.now(timezone.utc))
    def test_no_live_conversion(self):
        r=delivery(dict(top=[],decision='RESEARCH_TOP'),'20261209','a'*64,dict(regular_session_certified=True))
        self.assertFalse(r['trade_approved'] or r['delivery_authorized'] or r['live_delivery'])
    def test_provider_errors(self):
        from work_krx_diagnostics import transport
        for code,status in [(401,'AUTH_OR_ACCESS_DENIED'),(403,'AUTH_OR_ACCESS_DENIED'),
                            (429,'RATE_LIMITED'),(504,'TIMEOUT'),(502,'BAD_RESPONSE')]:
            self.assertEqual(transport(dict(attempts=[dict(http_status=code)])),status)
        self.assertEqual(transport(dict(attempts=[dict(exception_type='ConnectionError')])),'NETWORK_ERROR')
        self.assertEqual(transport(dict(attempts=[dict(exception_type='TypeError')])),'UNRESOLVED_VALIDATION_OR_INTERNAL')


    def test_friday_capture_separate_from_next_trading_day(self):
        from work_krx_sessions import approved_capture_start
        self.assertEqual(approved_capture_start('20261211'),
                         datetime.fromisoformat('2026-12-12T08:00:00+09:00'))
        with self.assertRaises(ValueError):
            approved_capture_start('20261212')
