import unittest
from datetime import datetime
from pathlib import Path
from work_krx_snapshot import load_snapshot,attach,table

class Snapshot(unittest.TestCase):
    def test_reviewed_scope(self):
        s=load_snapshot('20261211')
        self.assertEqual(s['prices']['rows']+s['prices']['missing'],2770)
        self.assertEqual(s['prices']['missing'],2720)
        self.assertFalse(s['prices']['approval'])
        self.assertFalse(load_snapshot('20261214'))
        self.assertEqual(len(s['rows']),31)
        for c,v in s['rows'].items():
            r=dict(code=c,name=v['name'],geometry_sha256=v['geometry_sha256'],issuer_findings={})
            def run(stamp):attach(r,s,'20261211',s['price_set'],datetime.fromisoformat(stamp))
            run('2026-12-13T12:14:08+09:00')
            self.assertFalse(r['issuer_findings'])
            run(s['observed_at'])
            self.assertEqual(r['issuer_findings']['snapshot']['status'],'CURRENT_LIST_ONLY')
            self.assertNotIn('core_pass',r)
            self.assertNotIn('sector_evidence',r)
            self.assertNotIn('snapshot_conflict',r)
        self.assertEqual(s['rows']['439260']['kind']['industry'],'선박 및 보트 건조업')
        self.assertEqual(s['rows']['039130']['kind']['share_events'][0]['quantity'],-824753)
        self.assertEqual(sum(x['price_crosscheck'] for x in s['rows'].values()),1)
        self.assertEqual(sum(v['state']=='NO_ROWS' for x in s['rows'].values() for v in x.get('dart',{}).values()),8)

    def test_wrong_plan_and_isolation(self):
        s=load_snapshot('20261211')
        v=s['rows']['473980']
        r=dict(code='473980',name=v['name'],geometry_sha256='wrong',issuer_findings={})
        v['kind']['halt']='LISTED'
        def run():attach(r,s,'20261211',s['price_set'],datetime.fromisoformat(s['observed_at']))
        run()
        self.assertFalse(r['issuer_findings'])
        r['geometry_sha256']=v['geometry_sha256']
        run()
        self.assertTrue(r['snapshot_conflict'])
        self.assertNotIn('core_pass',r)
        with self.assertRaises(ValueError):
            table('<tr><th>종목코드</th><th>번호</th></tr>'.encode('cp949'),'halt',124)
