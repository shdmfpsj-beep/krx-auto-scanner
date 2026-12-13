import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from work_krx_evidence import rights_pending
from work_krx_scope import describe

class Scope(unittest.TestCase):
    def test_listing_dates_are_not_effective_dates(self):
        d=describe({},['20260915'],'2026-12-14T15:30:00+09:00',
              {'kind_sources':{'issue':{'range':['20260613','20261213'],'sha256':'a'*64}}})
        self.assertFalse(d['rights_scope']['listing_covers_entry_date'])
        self.assertEqual(d['rights_scope']['state'],'INCOMPLETE')
        self.assertFalse(d.get('rights'))

    def test_local_bad_market_does_not_poison_universe(self):
        raw={'100000':('KOSPI',11),'200000':('KOSDAQ',22)}
        meta=dict(asof='20261211',effective_from='20260915',effective_through='20261214',known_at='20261211')
        rows=[dict(code=c,market=m,document_id=c,status='NO_EVENT',complete=True,
                   latest_document_id=c,revision_chain_complete=True) for c,(m,_) in raw.items()]
        doc=dict(meta,original_sha256='events',revision_index_sha256='revisions',
                 rows={r['code']:dict(r) for r in rows})
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for k in ['events','revisions']:
                (p/k).write_text(json.dumps(dict(meta,complete=True,rows=rows)))
            doc['rows']['100000']['market']='KOSDAQ'
            self.assertEqual(rights_pending(p,doc,raw),['100000'])
            (p/'events').write_text(json.dumps(dict(meta,complete=True,rows=rows[:1])))
            with self.assertRaisesRegex(ValueError,'SOURCE_UNIVERSE'):
                rights_pending(p,doc,raw)
