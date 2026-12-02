import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from c3_monthly_entry_followup import follow

S=dict(entry_low=98,entry_high=100,stop_ref=95)
D=['20261110','20261111','20261112','20261113']
def bar(o,h,l,c,v=100):
    return dict(TDD_OPNPRC=o,TDD_HGPRC=h,TDD_LWPRC=l,TDD_CLSPRC=c,ACC_TRDVOL=v)
class FollowTests(unittest.TestCase):
    def test_delayed_entry(self):
        b=dict(zip(D,[bar(106,110,104,105),bar(105,107,102,103),bar(103,104,99,101),bar(101,120,100,118)]))
        self.assertEqual(follow(S,D,b,1)['state'],'PASS')
        r=follow(S,D,b,3)
        self.assertEqual(r['wait_sessions'],3)
        self.assertEqual(r['entry_price'],100)
        self.assertAlmostEqual(r['peak_return_pct'],20)
    def test_pending(self):
        self.assertEqual(follow(S,D[:1],{D[0]:bar(106,110,104,105)},5)['state'],'PENDING_OBSERVATION')
    def test_gap(self):
        self.assertEqual(follow(S,D,{D[0]:bar(97,101,96,100)},5)['state'],'GAP_BELOW_ZONE_AMBIGUOUS')
    def test_stop(self):
        r=follow(S,D[:2],{D[0]:bar(100,101,93,94),D[1]:bar(92,96,90,95)},5)
        self.assertEqual(r['state'],'STOP_EXIT_ASSUMED')
        self.assertEqual(r['exit_price'],92)
    def test_missing(self):
        self.assertEqual(follow(S,D,{},5)['state'],'DATA_INCOMPLETE')
    def test_risk(self):
        self.assertEqual(follow(dict(S,stop_ref=90),D,{},5)['state'],'INVALID_GEOMETRY')
if __name__=='__main__':unittest.main()
