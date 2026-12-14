import unittest
from unittest.mock import patch
from work_krx_preview_gate import *
class Checks(unittest.TestCase):
    def setUp(self):
        self.day='20261210'
        self.r=dict(asof=self.day,entry_valid_until='2026-12-11T15:30:00+09:00',candidates=[],selected_codes=[])
        self.u=dict(asof=self.day,verified_panel=True,regular_session_certified=True,corporate_actions_certified=True,duplicate_scope_verified=True,top=[])
        self.u['source_sha256']='b'*64
        self.u['price_scope']=bind_prices(dict(asof=self.day,asof_ohlc=True,source='d'*64,
            verified_dates=[self.day],full_lookback_ohlc=False,lookback_sessions=60),'b'*64)
        self.pins={(self.day,'MARKET','session'):price_pin(self.u['price_scope'])}
        self.env=dict(GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REF_NAME='main',GITHUB_ACTOR='shdmfpsj-beep',GITHUB_TRIGGERING_ACTOR='shdmfpsj-beep',GITHUB_RUN_ATTEMPT='1',GITHUB_REPOSITORY='shdmfpsj-beep/krx-auto-scanner',C3_FINANCIAL_MODEL='balanced',C3_MANUAL_LIVE_DELIVERY='true',C3_APPROVAL_POLICY='INDEPENDENT_ISSUER_FINANCIAL_APPROVAL_V2')
        self.now=datetime.fromisoformat('2026-12-11T08:05:00+09:00')
    def call(self,ledger=()):
        return preview('.',self.r,self.u,self.env,self.now,ledger,self.pins)
    def test_missing_or_mutated_scope(self):
        original=self.u.pop('price_scope')
        with self.assertRaisesRegex(ValueError,'SESSION_SCOPE'):self.call()
        for change in (dict(markets=['KOSPI']),dict(source='a'*64),dict(price_set='c'*64),
                       dict(asof='20261209'),dict(full_lookback_ohlc=True),dict(verified_dates=[])):
            self.u['price_scope']=dict(original,**change)
            with self.assertRaisesRegex(ValueError,'SESSION_SCOPE'):self.call()

    def test_duplicate(self):
        for ledger in (None,[self.day]):
            with self.assertRaisesRegex(ValueError,'DUPLICATE'):self.call(ledger)
    def test_expired(self):
        self.now=datetime.fromisoformat(self.r['entry_valid_until'])
        with self.assertRaisesRegex(ValueError,'VALIDITY'):self.call()
    def test_bad_data(self):
        self.u['verified_panel']=False
        with self.assertRaisesRegex(ValueError,'BAD_DATA'):self.call()
    def test_preview(self):
        self.env['C3_MANUAL_LIVE_DELIVERY']='false'
        with self.assertRaisesRegex(ValueError,'UNAPPROVED'):self.call()
    def test_schedule(self):
        self.env['GITHUB_EVENT_NAME']='schedule'
        with self.assertRaisesRegex(ValueError,'NOT_AUTHORIZED'):self.call()
    def test_mismatch(self):
        self.u['asof']='20261211'
        with self.assertRaisesRegex(ValueError,'BAD_DATA'):self.call()
    def test_unverified_issuer(self):
        self.assertEqual(market_state('111111',self.day,{},{}),list(FIELDS))
        r=dict(code='111111',top5=True,rank=1,financial_eligibility='PASS',composite_score=80,entry_valid_until=self.r['entry_valid_until'])
        self.r.update(candidates=[r],selected_codes=['111111'])
        self.u.update(top=[dict(code='111111',core_pass=True,duplicate_clear_20d=True)])
        with patch('c3_delivery_authorization.session_plan',return_value=dict(asof=self.day)):
            with self.assertRaisesRegex(ValueError,'RISK'):self.call()
    def test_fake_evidence(self):
        self.assertTrue(market_state('111111',self.day,{k:{'state':'CLEAR'} for k in FIELDS},{}))
    def test_no_replay(self):
        self.env['GITHUB_RUN_ATTEMPT']='2'
        with self.assertRaisesRegex(ValueError,'NOT_AUTHORIZED'):self.call()
    def test_market_scope_required(self):
        for field in ('corporate_actions_certified','duplicate_scope_verified'):
            self.u[field]=False
            with self.assertRaisesRegex(ValueError,'MARKET_SCOPE'):self.call()
            self.u[field]=True
