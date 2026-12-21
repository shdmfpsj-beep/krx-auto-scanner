"""No network, auth, real trading or private output uploads."""
import io,json,tempfile,unittest,csv,types
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
import test_swing_private_handoff as fixtures
import swing_private_handoff as h
import swing_daily_evidence as e
import c3_source_archive as c3
import v3_daily_join as join
from c3_balanced_validation import recent_signals

def csv_bytes(rows):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return out.getvalue().encode('cp949')


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.PrivatePipeline.setUpClass()
        t=fixtures.PrivatePipeline()
        # This is a synthetic calendar fixture, not a trading calendar claim.
        previous=h.date('20261218')
        cls.days=[(previous-timedelta(days=n)).strftime('%Y%m%d') for n in range(59,-1,-1)]+['20261221']
        cls.day,cls.now=t.day,t.now
        remap=dict(zip(t.days,cls.days))
        cls.files={}
        for n,b in t.files.items():
            d=json.loads(b)
            old=n[-13:-5];new=remap[old]
            for r in d['OutBlock_1']:r.update(FLUC_RT='0',BAS_DD=new)
            cls.files[n.replace(old,new)]=h.json_bytes(d)
        def mk_market(days):
            files={n:b for n,b in cls.files.items() if n[-13:-5] in days}
            return h.packed({'krx_source_manifest.json':h.json_bytes(dict(asof=days[-1],session_dates=days,
                verification={'valid':True},files=[dict(file=n,sha256=h.sha(b)) for n,b in files.items()])),
                'entry_geometry_audit.json':h.json_bytes(dict(asof=days[-1],candidates=[])),
                'execution_outcome.json':h.json_bytes(dict(asof=days[-1],program_status='COMPLETED')),
                **{'krx_live_attempt/'+n:b for n,b in files.items()}})
        cls.prior=mk_market(cls.days[:-1])
        cls.delta=h.packed({n:b for n,b in cls.files.items() if n.endswith(cls.day+'.json')})
        cls.raw={m:{r['ISU_CD']:r for r in json.loads(cls.files[f'{v}_{cls.day}.json'])['OutBlock_1']}
                 for m,v in h.MARKETS.items()}
        session=[];sector={}
        for m,rows in cls.raw.items():
            sector[m]=csv_bytes([{'종목코드':c,'시장구분':m,'업종명':'TEST','종가':r['TDD_CLSPRC']} for c,r in rows.items()])
            for c,r in rows.items():
                session.append({'종목코드':c,'시장구분':m,**{k:r[v] for k,v in e.FIELDS.items()}})
        cls.session=csv_bytes(session)
        cls.receipt=h.json_bytes(dict(url=e.SESSION_URL,active_screen='12001',screenId='MDCSTAT015',
            trdDd=cls.day,mktId='ALL',share='1',money='1',observed_at=cls.now.isoformat(),sha256=h.sha(cls.session)))
        r={m:dict(url='https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd',
             active_screen='12025',trdDd=cls.day,market=m,observed_at=cls.now.isoformat(),sha256=h.sha(v))
           for m,v in sector.items()}
        cls.sector=e.sector_pack(cls.day,cls.raw,sector,r,cls.now)
        olddays=cls.days[-41:-1]; oldrows={};audit=[]
        for d in olddays:
            for m,b in sector.items():
                n=f'sector_history/{d}/{m}.csv';oldrows[n]=b
                audit.append(dict(day=d,market=m,sha256=h.sha(b),count=len(cls.raw[m]),matched=True))
        history=h.packed({**oldrows,'audit.json':h.json_bytes(audit)})
        # Synthetic trust anchor: production increment keeps its hard-coded
        # baseline digest. Only this test injects the fixture as trusted.
        cls.baseline=h.packed({'bridge_20261218/history.zip':history,
            'bridge_20261218/index.json':h.json_bytes(dict(asof='20261218',dates=olddays,history=h.sha(history)))})

    def test_mismatch_is_pending(self):
        self.assertEqual(e.validate_session(self.session,self.receipt,self.raw,self.day)[0],1300)
        x=json.loads(self.receipt);x['trdDd']='20261220'
        with self.assertRaisesRegex(ValueError,'RECEIPT_SCOPE'):
            e.validate_session(self.session,h.json_bytes(x),self.raw,self.day)
        self.assertEqual(e.validate_sector(self.sector,self.raw,self.day),1300)
        with h.safe_zip(self.sector) as z:
            files={n:z.read(n) for n in z.namelist()}
        n=next(n for n in files if n.endswith('.csv'));files[n]+=b'\n'
        with self.assertRaisesRegex(ValueError,'SECTOR_AUDIT_SCOPE'):
            e.validate_sector(h.packed(files),self.raw,self.day)

    def test_verified_request_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=h.DirectoryStore(tmp)
            with patch.object(c3,'expected_sessions',return_value=self.days[1:]):
                source=h.stage_source(self.prior,h.sha(self.prior),self.delta,h.sha(self.delta),
                                      self.day,store,now=self.now)
            def history(days,day,now):
                fixture={'reports/c3_paper/paper_ledger.json':h.json_bytes({'positions':{}}),
                    'receipts/c3_top5_daily/test.json':h.json_bytes(dict(asof=days[-2],selected_codes=['000002']))}
                return e.history_from_inventory(fixture,'a'*40,now.isoformat(),days,day,now,recent_signals)
            def plan(now,day):
                return dict(asof=day,entry_valid_until=(now+timedelta(hours=7,minutes=30)).isoformat())
            adapter=e.DailyEvidence(dict(asof=self.days[-2],deltas=[],trade_approved=False,delivery_authorized=False),
                lambda _:None,store,self.session,self.receipt,self.sector,history,plan,self.now)
            r=adapter(source,self.day)
            x=json.loads(adapter.download(f'V3_session_classification_{self.day}.json'))
            self.assertEqual(x['history']['blocked'],['000002'])
            self.assertEqual(x['decision'],'RESEARCH_PREVIEW')
            self.assertFalse(x['trade_approved'])
            self.assertFalse(x['official_sector_certified'])
            self.assertTrue(x['official_sector_roster_verified'])
            self.assertEqual(r['deltas'][-1]['raw_sha256'],h.sha(source))
            m=h.build_private_market(source,r,adapter.download,now=self.now)
            self.assertEqual(h.read_market(m,h.sha(m),self.days[1:]),h.read_market(source,h.sha(source),self.days[1:],source_only=True))
            # Entire verified request flows to the existing native producer.
            self.assertTrue((Path(tmp)/f'SWING_EVIDENCE_{self.day}.zip').is_file())

    def test_complete_same_run_actual_engine_and_private_storage(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=h.DirectoryStore(tmp)
            def history(days,day,now):
                fixture={'reports/c3_paper/paper_ledger.json':h.json_bytes({'positions':{}}),
                    'receipts/c3_top5_daily/test.json':h.json_bytes(dict(asof=days[-2],selected_codes=['000002']))}
                return e.history_from_inventory(fixture,'a'*40,now.isoformat(),days,day,now,recent_signals)
            def plan(now,day):
                return dict(asof=day,entry_valid_until=(now+timedelta(hours=7,minutes=30)).isoformat())
            adapter=e.DailyEvidence(dict(asof=self.days[-2],deltas=[],trade_approved=False,delivery_authorized=False),
                lambda _:None,store,self.session,self.receipt,self.sector,history,plan,self.now)
            actual_sha=join.sha
            def trust_test_fixture(data):
                if data==self.baseline:
                    return 'b93329e6102bc9757e4ac07adab757c4c6b0a07cf096e936f1605ed7c83b3bca'
                return actual_sha(data)
            # All data synthetic. Patch only the calendar and trust pin for the
            # synthetic baseline; actual C3, bridge, SWING scan, pool and preview.
            with patch.object(c3,'expected_sessions',return_value=self.days[1:]),patch.object(join,'sha',side_effect=trust_test_fixture):
                receipt=h.run_new_session(prior=self.prior,prior_sha=h.sha(self.prior),raw_delta=self.delta,
                    delta_sha=h.sha(self.delta),day=self.day,build_verified_request=adapter,
                    private_baseline=self.baseline,download=adapter.download,fetch=lambda _:None,store=store,now=self.now)
            self.assertEqual(receipt['technical_top'],0)
            self.assertEqual(receipt['delivered'],0)
            self.assertEqual(len(list(Path(tmp).glob('*.zip'))),6)
            result=store.read(f'SWING_RESULT_{self.day}.zip')
            req=e.restore_request(result,self.day,h.sha(result))
            self.assertEqual(req['deltas'][-1]['market_sha256'],receipt['market_sha256'])


if __name__=='__main__':unittest.main()
