from datetime import date,timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from discovery_handoff import NATIVE_COMBINED_INPUTS, run


class DiscoveryHandoffTests(TestCase):
    def setUp(self):
        self.days=[(date(2026,9,1)+timedelta(days=i)).strftime('%Y%m%d') for i in range(65)]
        a=patch('discovery_handoff.load_archives',return_value=(None,self.days,None,[]))
        b=patch('discovery_handoff.snapshot',return_value={'market_counts':{}})
        c=patch('discovery_handoff.combine',return_value={
            'research_shortlist_size':0,'asof':self.days[-1]})
        self.load=a.start(); self.aggregate=b.start(); self.combine=c.start()
        for p in (a,b,c): self.addCleanup(p.stop)

    def test_stale_krx_never_substitutes_or_says_cash(self):
        d=run([], '20261204')
        self.assertEqual(d['reason'],'REQUESTED_DATE_MISSING_NO_SUBSTITUTION')
        self.assertIsNone(d['research_shortlist_size'])
        self.aggregate.assert_not_called();self.combine.assert_not_called()

    def test_raw_prices_are_not_a_native_shortlist(self):
        d=run([],self.days[-1])
        self.assertEqual(d['state'],'PRICE_ONLY_AGGREGATE_NOT_ADJUDICATED')
        self.assertIsNone(d['research_shortlist_size'])
        self.combine.assert_not_called()

    def test_requires_same_date_and_verifies_native_digest(self):
        with TemporaryDirectory() as td:
            p=Path(td)/'native.zip'
            def spec(day, complete=True):
                with ZipFile(p,'w') as z:
                    z.writestr('execution_outcome.json',json.dumps({'asof':day,'program_status':'COMPLETED',
                           'operational_status':'CASH_NO_ELIGIBLE','selected_count':0}))
                    if complete:
                        for entry in NATIVE_COMBINED_INPUTS-{'execution_outcome.json'}:
                            z.writestr(entry,'{}')
                return p,sha256(p.read_bytes()).hexdigest()
            wrong=run([],self.days[-1],spec(self.days[-2]))
            self.assertEqual(wrong['reason'],'NATIVE_DATE_MISMATCH')
            self.combine.assert_not_called()
            missing=run([],self.days[-1],spec(self.days[-1],complete=False))
            self.assertEqual(missing['reason'],'MISSING_NATIVE_MARKET_OR_DECISION_INPUTS')
            self.combine.assert_not_called()
            self.load.reset_mock()
            same=spec(self.days[-1])
            good=run([],self.days[-1],same)
            self.assertEqual(good['state'],'NATIVE_JOINED_RESEARCH_ONLY')
            self.assertFalse(good['delivery_enabled'])
            self.load.assert_called_once_with([])
            self.combine.assert_called_once_with(self.load.return_value,*same)
            with self.assertRaisesRegex(ValueError,'ARCHIVE_SHA256_MISMATCH'):
                run([],self.days[-1],(p,'0'*64))
