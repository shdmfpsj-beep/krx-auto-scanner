import unittest
from swing_growth_sector import sector_pulse, sector_peer_diagnostics

class SectorPeerTests(unittest.TestCase):
    def panel(self):
        dates=[f'202601{x:02d}' for x in range(1,21)]
        keys=['A']+[f'B{i}' for i in range(9)]+[f'C{i}' for i in range(18)]
        roster={d:{k:'LOW' if k.startswith('C') else 'SHIP' for k in keys} for d in dates}
        raw={d:{k:(200 if k=='A' and i>=10 else 100,8.0 if k=='A' else 2.0 if k.startswith('B') else 0.0)
                for k in keys} for i,d in enumerate(dates)}
        return dates,raw,roster
    def test_strict_peer_exclusion_and_no_double_bonus(self):
        d,r,m=self.panel()
        w=sector_peer_diagnostics(d,r,m,sector_pulse(d,r,m),['A','Z'])
        self.assertEqual(w['A']['windows']['10']['issuer_vs_same_industry_mean_daily_pp'],6.0)
        self.assertEqual(w['A']['windows']['10']['issuer_avg_turnover_change_pct'],100.0)
        self.assertGreater(w['A']['windows']['10']['sector_turnover_share_change_pp'],0)
        self.assertNotIn('20',w['A']['windows'])
        self.assertFalse(w['A']['turnover_is_net_flow'])
        self.assertEqual(w['A']['extra_score'],0)
        self.assertFalse(w['Z']['windows'])
    def test_mapping_change_invalidates_entire_window(self):
        d,r,m=self.panel()
        m[d[-2]]['A']='LOW'
        self.assertFalse(sector_peer_diagnostics(d,r,m,sector_pulse(d,r,m),['A'])['A']['windows'])

if __name__=='__main__':
    unittest.main()
