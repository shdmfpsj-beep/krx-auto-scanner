import unittest
from datetime import datetime,timedelta
from work_krx_dated import reviewed,apply_peer,HOME,checked,REVIEWED
from work_krx_snapshot import load_snapshot
from work_krx_preview_gate import preview

class Dated(unittest.TestCase):
    def setUp(self):
        self.day='20261211'
        self.data=checked(HOME/'work_krx_dated_20261211.json',REVIEWED[self.day])
        self.now=datetime.fromisoformat(self.data['observed_at'])
        self.pin=self.data['price_set']
        self.days=['earlier']*20+self.data['dates']
        self.price,self.groups=reviewed(self.day,self.pin,self.days,self.now)

    def test_scope(self):
        self.assertEqual(self.price['price_scope']['verified_dates'],[self.day])
        self.assertFalse(self.price['price_scope']['full_lookback_ohlc'])
        self.assertNotIn('rights',self.price)
        self.assertEqual(len(self.groups),31)
        for day,pin,t in [('20261214',self.pin,self.now),(self.day,'0'*64,self.now),
                          (self.day,self.pin,self.now-timedelta(days=1))]:
            self.assertEqual(reviewed(day,pin,self.days,t),({},{}))

    def test_peer_business(self):
        s=load_snapshot(self.day)
        seen=[]
        for c,g in self.groups.items():
            x=dict(code=c,name=g['name'],geometry_sha256=g['geometry'],issuer_findings={})
            apply_peer(x,g['market'],self.groups)
            self.assertNotIn('sector_evidence',x)
            x['issuer_findings']['snapshot']=s['rows'][c]['kind']
            self.assertIsNone(apply_peer(x,'WRONG',self.groups))
            apply_peer(x,g['market'],self.groups)
            seen.append(x.get('sector_evidence'))
        self.assertEqual((seen.count(True),seen.count(False),seen.count(None)),(1,23,7))

    def test_preview_rejects_other_day(self):
        contract=dict(asof=self.day,verified_panel=True,regular_session_certified=True,
                      price_scope=dict(self.price['price_scope'],asof='20261210'))
        with self.assertRaisesRegex(ValueError,'SESSION_SCOPE'):
            preview(None,dict(asof=self.day),contract,{},self.now,(),{})

    def test_halt_scope(self):
        from work_krx_dated import attach_halt
        x=dict(code='473980',name='노머스',issuer_findings={})
        t=self.now+timedelta(hours=1)
        attach_halt(x,'20261214',self.pin,'KOSDAQ',t)
        attach_halt(x,self.day,self.pin,'KOSPI',t)
        attach_halt(x,self.day,self.pin,'KOSDAQ',self.now)
        self.assertFalse(x['issuer_findings'])
        attach_halt(x,self.day,self.pin,'KOSDAQ',t)
        self.assertEqual(x['issuer_findings']['halt_signal_day']['halt'],'N')
        self.assertNotIn('market_evidence',x)
