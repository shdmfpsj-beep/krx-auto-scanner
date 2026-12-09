from dataclasses import replace
import unittest
from vcp_shadow import Bar,detect

def sample():
    levels=(102,106,120,111,105,90,103,108,118,111,108,104,108,110,111)
    return [Bar(f'202611{i+1:02}',p+1,p-1,150 if i<8 else 85) for i,p in enumerate(levels)]

class TestVcpShadow(unittest.TestCase):
    def test_confirmed_late_low_and_narrower_volume(self):
        series=sample();r=detect(series,'20261115')
        self.assertEqual(r['state'],'SHRINKING_SWINGS_AND_VOLUME')
        self.assertEqual((r['pivot_date'],r['confirmed_date']),('20261112','20261114'))
        self.assertFalse(r['rank_applied'] or r['trade_approved'])
        for asof in ('20261112','20261113'):
            self.assertNotEqual(detect(series,asof)['state'],'SHRINKING_SWINGS_AND_VOLUME')
            truncated=[b for b in series if b.day<=asof]
            self.assertEqual(detect(series,asof),detect(truncated,asof))

    def test_no_signal_on_stronger_pullback_volume_or_broken_low(self):
        series=sample()
        self.assertEqual(detect([replace(b,volume=100) for b in series],'20261115')['state'],'PATTERN_NOT_CONFIRMED')
        series[-1]=replace(series[-1],low=99)
        self.assertNotEqual(detect(series,'20261115')['state'],'SHRINKING_SWINGS_AND_VOLUME')

    def test_bad_input_and_nonexistent_cutoff(self):
        series=sample()
        self.assertEqual(detect(series,'20261116')['state'],'INCOMPLETE_PRICE_OR_VOLUME')
        self.assertEqual(detect(series+[series[-1]],'20261115')['state'],'INCOMPLETE_PRICE_OR_VOLUME')
