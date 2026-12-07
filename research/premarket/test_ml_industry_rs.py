from collections import namedtuple
from datetime import datetime
from unittest import TestCase
from unittest.mock import patch
import json

import ml_industry_rs as v

Bar=namedtuple('Bar','c shares change')


class IndustryRSTest(TestCase):
    def cohort(self):
        days=['20261123','20261124','20261125','20261126','20261127','20261130','20261201']
        roster={('KOSPI',str(j).zfill(6)):'A' for j in range(4)}
        roster[('KOSDAQ','000004')]='A'
        codes=[x[1] for x in roster]
        bars={(d,c):Bar(100,100,0) for d in days for c in codes}
        for j,c in enumerate(codes):
            bars[days[5],c]=Bar(100+j,100,j)
            bars[days[6],c]=Bar(999,100,899)
        return days,roster,bars

    def test_market_peers_leave_self_out_and_ignore_future(self):
        days,roster,bars=self.cohort()
        found=v.relative_5d(roster,days[5],days,bars,roster,min_peers=3)
        self.assertAlmostEqual(found['KOSPI','000003'],.02)
        self.assertIsNone(found['KOSDAQ','000004'])

    def test_partial_membership_and_broken_bars(self):
        d,r,bars=self.cohort()
        partial=dict(r)
        partial.pop(('KOSDAQ','000004'))
        with self.assertRaisesRegex(ValueError,'COVERAGE'):
            v.relative_5d(partial,d[5],d,bars,r,min_peers=3)
        bars[d[3],'000003']=Bar(100,101,0)
        self.assertTrue(all(p is None for p in v.relative_5d(r,d[5],d,bars,r,min_peers=3).values()))

    def test_membership_not_inferred_by_research_date(self):
        x={'asof':'20261130','schema':v.SCHEMA,'source':'official',
           'observed_at':'2026-12-01T00:00:00+09:00','market_complete':['KOSPI','KOSDAQ'],'members':[]}
        b=json.dumps(x).encode()
        with patch.object(v.Path,'read_bytes',return_value=b):
            with self.assertRaisesRegex(ValueError,'NOT_EXACT'):
                v.load_membership('file',v.sha256(b).hexdigest(),
                    datetime.fromisoformat('2026-11-30T15:30:00+09:00'),known_dated_source='official')
