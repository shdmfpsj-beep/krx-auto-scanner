"""Synthetic fixtures only. No live KRX, Drive, Telegram or user data."""
import io
import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import c3_source_archive as c3
import swing_private_handoff as h


class PrivatePipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        end = datetime(2026,12,21,tzinfo=h.KST)
        cls.days = [(end-timedelta(days=n)).strftime('%Y%m%d') for n in range(60,-1,-1)]
        cls.day = cls.days[-1]
        cls.now = end+timedelta(days=1,hours=8)
        files = {}
        for d in cls.days:
            for m,e in h.MARKETS.items():
                # Real C3 row validator, synthetic market-sized input.
                rows = [dict(BAS_DD=d, MKT_NM=m, ISU_CD=f'{i:06d}',ISU_NM='TEST',
                             TDD_OPNPRC='100',TDD_HGPRC='101',TDD_LWPRC='99',
                             TDD_CLSPRC='100',ACC_TRDVOL='1',ACC_TRDVAL='100')
                        for i in (range(1,501) if m=='KOSPI' else range(1001,1801))]
                files[f'{e}_{d}.json'] = h.json_bytes({'OutBlock_1':rows})
        def archive(days,src,complete=True):
            manifest = dict(asof=days[-1],session_dates=days,
                    verification={'valid':True},files=[dict(file=n,sha256=h.sha(v)) for n,v in src.items()])
            o={'krx_source_manifest.json':h.json_bytes(manifest),
               **{'krx_live_attempt/'+n:v for n,v in src.items()}}
            if complete:
                o['entry_geometry_audit.json']=h.json_bytes(dict(asof=days[-1],candidates=[]))
                o['execution_outcome.json']=h.json_bytes(dict(asof=days[-1],program_status='COMPLETED'))
            return h.packed(o)
        cls.files=files
        cls.prior=archive(cls.days[:-1],{n:b for n,b in files.items() if not n.endswith(cls.day+'.json')})
        cls.raw_delta=h.packed({n:b for n,b in files.items() if n.endswith(cls.day+'.json')})
        cls.market=archive(cls.days[1:],{n:b for n,b in files.items() if not n.endswith(cls.days[0]+'.json')})

    def stage(self, store):
        with patch.object(c3,'expected_sessions',return_value=self.days[1:]):
            return h.stage_source(self.prior,h.sha(self.prior),self.raw_delta,h.sha(self.raw_delta),
                                  self.day,store,now=self.now)

    def test_raw_delta_source_and_idempotent_storage(self):
        with tempfile.TemporaryDirectory() as p:
            store=h.DirectoryStore(p)
            source=self.stage(store)
            with h.safe_zip(source) as z:
                self.assertNotIn('execution_outcome.json',z.namelist())
                m=json.loads(z.read('krx_source_manifest.json'))
                self.assertEqual(m['asof'],self.day)
                self.assertFalse(m['verification']['regular_session_price_certified'])
                self.assertEqual(len(m['files']),120)
                for n,b in self.files.items():
                    if not n.endswith(self.days[0]+'.json'):
                        self.assertEqual(z.read('krx_live_attempt/'+n),b)
            self.assertEqual(store.read(f'SWING_RAW_{self.day}.zip'),self.raw_delta)
            self.assertEqual(store.read(f'SWING_SOURCE_{self.day}.zip'),source)
            self.assertEqual(self.stage(store),source)
            with self.assertRaisesRegex(ValueError,'OVERWRITE'):
                store.put_once(f'SWING_RAW_{self.day}.zip', b'not same')

    def test_no_early_acquisition_or_bad_digest(self):
        with tempfile.TemporaryDirectory() as p:
            st=h.DirectoryStore(p)
            with self.assertRaisesRegex(ValueError,'PRE_0800'):
                h.stage_source(self.prior,h.sha(self.prior),self.raw_delta,h.sha(self.raw_delta),
                               self.day,st,now=self.now-timedelta(seconds=1))
            with self.assertRaisesRegex(ValueError,'DELTA_HASH'):
                h.stage_source(self.prior,h.sha(self.prior),self.raw_delta,'0'*64,
                               self.day,st,now=self.now)
            self.assertEqual(list(Path(p).iterdir()),[])

    def test_full_handoff_and_failure_preserves_raw(self):
        with tempfile.TemporaryDirectory() as p:
            st=h.DirectoryStore(p)
            source=self.stage(st)
            history=b'authenticated history stand-in'
            snapshot=dict(asof=self.day,source_sha256=h.sha(source),trade_approved=False,
                delivery_authorized=False,regular_session_certified=True,duplicate_scope_verified=True,
                source_complete=True,candidate_disposition=[])
            blob=h.json_bytes(snapshot)
            request=dict(asof=self.day,trade_approved=False,delivery_authorized=False,deltas=[
                dict(asof=self.day,session_dates=self.days[1:],market_sha256=h.sha(self.market),
                     raw_sha256=h.sha(source),issuer_snapshot_sha256=h.sha(blob))])
            idx=dict(asof=self.day,dates=self.days[-40:],price_set=h.sha(source),history=h.sha(history))
            seen=[]
            def increment(*args, **kwargs):
                seen.append('increment')
                self.assertEqual(st.read(f'SWING_MARKET_{self.day}.zip'),self.market)
                return idx,history
            def scan(archive):
                seen.append('scan')
                self.assertEqual(archive.getvalue(),self.market)
                return dict(asof=self.day,raw_patterns=1),{}
            def pool(*args,**kwargs):
                seen.append('pool')
                return [dict(code='000001',technical_rank=1)],dict(matches=1,technical_top=1,top=0)
            def extend(*args,**kwargs):
                seen.append('weekly')
            def preview(rows,stats,day,out):
                seen.append('preview')
                (Path(out)/f'SWING_{day}_1_000001.png').write_bytes(b'\x89PNG\r\n\x1a\nsynthetic')
            modules={
                'v3_daily_join':types.SimpleNamespace(increment=increment),
                'v3_market_scan':types.SimpleNamespace(scan=scan),
                'swing_pool':types.SimpleNamespace(pool=pool,render=lambda *args:'<article>'),
                'swing_cards':types.SimpleNamespace(extend_weekly=extend,preview=preview),
            }
            args=dict(source=source,market=self.market,request=request,private_baseline=b'baseline',
                      download=lambda name:blob,fetch=lambda _:None,store=st,now=self.now)
            with patch.dict(sys.modules,modules):
                # Hash/date binding prevents a missing or wrong snapshot being treated as CASH.
                with self.assertRaisesRegex(ValueError,'SNAPSHOT_HASH'):
                    h.complete_daily(**{**args,'download':lambda _:b'wrong'})
                self.assertEqual(st.read(f'SWING_RAW_{self.day}.zip'),self.raw_delta)
                self.assertFalse((Path(p)/f'SWING_PNG_{self.day}.zip').exists())
                seen.clear()
                receipt=h.complete_daily(**args)
                self.assertEqual(seen,['increment','scan','pool','weekly','preview'])
                self.assertEqual(receipt['technical_top'],1)
                self.assertEqual(receipt['formal_top'],0)
                self.assertEqual(receipt['delivered'],0)
                self.assertEqual(h.sha(st.read(f'SWING_PNG_{self.day}.zip')),receipt['png_sha256'])
                self.assertTrue((Path(p)/f'SWING_RESULT_{self.day}.zip').is_file())
                with self.assertRaisesRegex(ValueError,'NO_SEND_ONLY'):
                    h.complete_daily(**{**args,'request':{**request,'delivery_authorized':True}})

    def test_same_run_private_producer_and_pending(self):
        with tempfile.TemporaryDirectory() as p:
            st=h.DirectoryStore(p)
            created={}
            def request_builder(src,day):
                self.assertEqual(st.read(f'SWING_SOURCE_{day}.zip'),src)
                expiry=(self.now+timedelta(hours=7,minutes=30)).isoformat()
                created['snapshot']=h.json_bytes(dict(asof=day,source_sha256=h.sha(src),
                    trade_approved=False,delivery_authorized=False,
                    regular_session_certified=True,duplicate_scope_verified=True,source_complete=True,
                    history=dict(verified=True,sessions=self.days[-21:-1],blocked=['000002']),
                    expiry=expiry,candidate_disposition=[]))
                return dict(asof=day,trade_approved=False,delivery_authorized=False,deltas=[dict(
                    asof=day,session_dates=self.days[1:],raw_sha256=h.sha(src),
                    issuer_snapshot_sha256=h.sha(created['snapshot']))])
            args=dict(prior=self.prior,prior_sha=h.sha(self.prior),raw_delta=self.raw_delta,
                      delta_sha=h.sha(self.raw_delta),day=self.day,build_verified_request=request_builder,
                      private_baseline=b'baseline',download=lambda _:created['snapshot'],
                      fetch=lambda _:None,store=st,now=self.now)
            def normalize(payloads,days):
                self.assertEqual(len(payloads),120)
                return [dict(bars=[dict(date=self.day)])],{},[('KOSPI','000001','TEST')],{}
            def build(series,source,expiry,blocked):
                self.assertEqual(blocked,['000002'])
                return dict(asof=self.day,entry_valid_until=expiry,candidates=[]),[],dict(asof=self.day)
            def complete(**kwargs):
                with h.safe_zip(kwargs['market']) as z:
                    result=json.loads(z.read('execution_outcome.json'))
                    self.assertEqual(result['scope'],'PRIVATE_TECHNICAL_STAGE_ONLY')
                    self.assertEqual(result['telegram_photos_sent'],0)
                    audit=json.loads(z.read('duplicate_signal_audit.json'))
                    self.assertEqual(audit['blocked_codes'],['000002'])
                    self.assertEqual(h.sha(kwargs['market']),kwargs['request']['deltas'][-1]['market_sha256'])
                return result
            with patch.object(c3,'expected_sessions',return_value=self.days[1:]),patch.dict(sys.modules,{
                'c3_nextgen_shadow':types.SimpleNamespace(normalize_payloads=normalize),
                'c3_nextgen_operating':types.SimpleNamespace(build=build)
            }),patch.object(h,'complete_daily',side_effect=complete):
                result=h.run_new_session(**args)
                self.assertFalse(result['delivery_authorized'])
                def unavailable(*args):raise ValueError('DATA_PENDING')
                with self.assertRaisesRegex(ValueError,'DATA_PENDING'):
                    h.run_new_session(**{**args,'build_verified_request':unavailable})
                self.assertEqual(st.read(f'SWING_RAW_{self.day}.zip'),self.raw_delta)

    def test_actual_native_producer_synthetic(self):
        with tempfile.TemporaryDirectory() as p:
            source=self.stage(h.DirectoryStore(p))
            expiry=(self.now+timedelta(hours=7,minutes=30)).isoformat()
            snap=h.json_bytes(dict(asof=self.day,source_sha256=h.sha(source),
                trade_approved=False,delivery_authorized=False,regular_session_certified=True,
                duplicate_scope_verified=True,source_complete=True,
                history=dict(verified=True,sessions=self.days[-21:-1],blocked=[]),
                expiry=expiry,candidate_disposition=[]))
            req=dict(asof=self.day,trade_approved=False,delivery_authorized=False,deltas=[dict(
                asof=self.day,session_dates=self.days[1:],raw_sha256=h.sha(source),
                issuer_snapshot_sha256=h.sha(snap))])
            # Actual existing c3_nextgen_shadow.normalize_payloads and
            # c3_nextgen_operating.build, not stubbed. All prices synthetic.
            market=h.build_private_market(source,req,lambda _:snap,now=self.now)
            with h.safe_zip(market) as z:
                n=json.loads(z.read('native_technical_summary.json'))
                self.assertEqual(n['valid_data_symbols'],1300)
                self.assertEqual(n['executable_price_candidates'],0)
            self.assertEqual(h.read_market(market,h.sha(market),self.days[1:]),
                             h.read_market(source,h.sha(source),self.days[1:],source_only=True))

    def test_source_only_cannot_pass_completed_c3_check(self):
        with tempfile.TemporaryDirectory() as p:
            s=self.stage(h.DirectoryStore(p))
            with self.assertRaises(KeyError):
                h.read_market(s,h.sha(s),self.days[1:])


class DriveTransport(unittest.TestCase):
    def test_scope_and_write_once(self):
        # All network transport is mocked.
        fid='synthetic-file-id'
        name='SWING_RAW_20261221.zip'
        previous=b'blank'; desired=b'archive'
        class Fake(h.PinnedDriveStore):
            data=previous
            writes=0
            public=False
            def _call(self,path,body=None,raw=False):
                if body is not None:
                    self.writes+=1
                    self.data=body
                    return {'id':fid}
                if raw:return self.data
                permissions=[dict(type='user',role='owner',emailAddress='owner@example.test'),
                       dict(type='user',role='writer',emailAddress='writer@example.test')]
                if self.public:permissions.append(dict(type='anyone',role='reader'))
                return dict(id=fid,name=name,trashed=False,sha256Checksum=h.sha(self.data),
                           capabilities={'canEdit':True},permissions=permissions)
        store=Fake('synthetic',{name:dict(id=fid,id_sha256=h.sha(fid.encode()),
                       empty_sha256=h.sha(previous))},'owner@example.test','writer@example.test')
        self.assertEqual(h.checked_write(store,name,desired),h.sha(desired))
        self.assertEqual(h.checked_write(store,name,desired),h.sha(desired))
        self.assertEqual(store.writes,1)
        with self.assertRaisesRegex(ValueError,'OVERWRITE'):
            h.checked_write(store,name,b'new')
        store.public=True
        with self.assertRaisesRegex(ValueError,'AUDIENCE'):
            h.checked_write(store,name,desired)
        self.assertEqual(store.writes,1)


if __name__=='__main__':
    unittest.main()
