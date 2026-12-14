import unittest
from datetime import datetime
from work_krx_kind import current,load,parse,product_rule,resistance,link

class Kind(unittest.TestCase):
    end='2026-12-14T15:30:00+09:00'
    now=datetime.fromisoformat('2026-12-14T10:22:00+09:00')

    def test_scope(self):
        for time in ['2026-12-14T09:53:00+09:00',self.end]:
            self.assertFalse(current('473980',self.end,datetime.fromisoformat(time)))
        self.assertFalse(current('473980',self.end.replace('14T','15T'),self.now))
        self.assertFalse(current('000000',self.end,self.now))
        r=current('473980',self.end,self.now)
        self.assertEqual([r[k]['state'] for k in ('halt','management','review')],['CLEAR','CLEAR','NOT_LISTED'])

    def test_risk_wins(self):
        r=dict(code='473980',issuer_findings={},batch_findings={'management':{'state':'RISK'}})
        link(r,self.end,self.now,{k:dict(load()[k],matches=['473980'] if k!='management' else [])
                                for k in ('halt','management','review')})
        self.assertTrue(r['issuer_findings']['pending_delisting_review'])
        self.assertEqual([r['batch_findings'][k]['state'] for k in ('halt','management')],['RISK','RISK'])

    def test_tamper(self):
        with self.assertRaisesRegex(ValueError,'KIND_SCOPE'):
            parse(b'x','halt',load()['halt'])

    def test_products(self):
        self.assertIsNone(product_rule('포장용 플라스틱제품 제조업','바이오의약품 포장'))
        self.assertTrue(product_rule('자연과학 및 공학 연구개발업','바이오마커 분석'))

    def test_quality(self):
        q=dict(upper_band_to_nearest_resistance_pct=100*1230/11730,nearer_weekly_resistance=12960)
        r=resistance(q,13020,None,11730)
        self.assertEqual(r['before_target'],{'10':[],'20':[['주봉',12960],['R1',13020]]})
        self.assertFalse(resistance(q,13020,None,11520))

    def test_listing_window(self):
        from work_krx_minimum import evaluate
        def check(dt,observed):
            r=dict(code='473980',issuer_findings={},batch_findings={'rights':dict(state='CLEAR',source='a'*64)})
            ref=dict(sha256='d'*64,observed_at=observed,range=['20260915','20261215'],
                     events={'473980':[dict(date=dt,reason='주식분할',quantity=10)]})
            link(r,self.end,self.now,{'issue':ref},first='20260915',day='20261211')
            return evaluate(r,None,{},self.end)['states']['rights']
        self.assertEqual(check('20261214',self.now.isoformat()),'REVIEW')
        self.assertEqual(check('20261215',self.now.isoformat()),'CLEAR')
        self.assertEqual(check('20261214',self.end),'CLEAR')

    def test_partial_input(self):
        import tempfile,json
        from pathlib import Path
        from work_krx_kind import from_official
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            (p/'manifest.json').write_text(json.dumps(dict(asof='20261211',price_set='b'*64,
                kind={'management':{},'issue':{}})))
            records=from_official(p,['473980'],'20261211','b'*64)
            result=current('473980',self.end,self.now,records)
            self.assertEqual(result['halt']['state'],'CLEAR')
            self.assertNotIn('management',result)
