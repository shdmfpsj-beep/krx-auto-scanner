from unittest import TestCase
from unittest.mock import patch
import os, json, tempfile
from pathlib import Path
from datetime import datetime,timezone
from work_krx_evidence import history_check,FOLDER,timing,market_documents,sha256

class Tests(TestCase):
    def test_1210_history(self):
        from work_krx_sessions import history,expected_sessions
        repo=Path('operating-snapshot')
        if not repo.is_dir():self.skipTest('requires read-only operating checkout')
        day='20261210'
        days=expected_sessions(day)
        blocked,scope=history(day,days,repo)
        self.assertIn('002790',blocked)
        ref=os.environ['WORK_HISTORY_REF']
        now=datetime.now(timezone.utc)
        self.assertTrue(history_check(repo,ref,now,scope,blocked)['verified'])
        self.assertFalse(history_check(repo,'0'*40,now,scope,blocked)['verified'])
        if ref=='82f3a6f77f69b578c283af40dcac469de06cce06':
            self.assertEqual(scope['receipt_history_sha256'],'b145d449a6266fba9ed9e7cd2f9bf3df82cfd76c833fa08b203e43a3891cb877')
            self.assertEqual(scope['ledger_snapshot_sha256'],'c6f7cae01241f50e21443b66957115aed4ae711409e7ee67bf8a621a66ee9270')
        original=Path.glob
        def omit(folder,mask):
            return (p for p in original(folder,mask) if p.name!='20261204.json')
        with patch.object(Path,'glob',omit):
            missing=history_check(repo,ref,now,scope,blocked)
        self.assertEqual(missing['decision'],'HOLD')
        self.assertEqual(missing['reason'],'HISTORY_FILE_SET')
        print('SCOPE',day,scope['blocked_codes'],missing['reason'],missing['decision'])
    def test_real_chain(self):
        root=Path(os.environ.get('RUNNER_TEMP','.' ))/'intake'
        if not root.exists():self.skipTest('needs pinned intake')
        from work_krx_evidence import receipt_chain
        index=json.loads((root/'index.json').read_bytes())
        for k,x in index['entries'].items():
            if not k.startswith('dart_'):continue
            doc=json.loads((root/(k+'.json')).read_bytes())
            meta=dict(corp_code=x['query']['corp_code'],receipt=doc['list'][0]['rcept_no'],
                      fiscal_year='2026',closing_month='12',report_code='11014',source_sha256='a'*64)
            clock=datetime.now(timezone.utc)
            args=(k[5:],meta,x['query'],doc,'20261211',datetime.fromisoformat(x['observed']),clock)
            self.assertTrue(receipt_chain(*args)['eligible'])
            doc['list'][0]['report_nm']='[기재정정]분기보고서 (2026.09)'
            with self.assertRaises(ValueError):receipt_chain(*args)
    def test_market_proofs_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); raw={'000001':('KOSPI',10),'000002':('KOSDAQ',12)}
            day='20261211'
            info=dict(asof=day,price_set='a'*64)
            for k,basis in [('session','KRX_REGULAR_OHLC'),('rights','KRX_EFFECTIVE_CORPORATE_ACTIONS')]:
                doc=dict(asof=day,basis=basis,kind=k,rows={c:dict(market=m,open=v,high=v,low=v,close=v,status='EVENT' if v==10 else 'NO_EVENT') for c,(m,v) in raw.items()})
                if k=='rights':
                    for row in doc['rows'].values():row['revision_chain_complete']=True
                    for field in ('original_sha256','revision_index_sha256'):
                        doc[field]=sha256(field.encode()).hexdigest()
                        (p/doc[field]).write_bytes(field.encode())
                    doc.update(effective_from='2026-12-10T00:00:00+09:00',known_at='2026-12-12T08:59:00+09:00',
                               effective_through='2026-12-14T15:30:00+09:00')
                buf=json.dumps(doc).encode()
                (p/(k+'.json')).write_bytes(buf)
                info[k]=dict(asof=day,market_scope=['KOSPI','KOSDAQ'],complete=True,url='https://data.krx.co.kr/fixture',
                    observed_at='2026-12-12T09:00:00+09:00',sha256=sha256(buf).hexdigest())
            (p/'manifest.json').write_text(json.dumps(info))
            from work_krx_provenance import FIELDS
            ohlc={c:dict.fromkeys(FIELDS,v) for c,(m,v) in raw.items()}
            def verify(expiry='2026-12-14T15:30:00+09:00'):
                return market_documents(p,day,'a'*64,raw,datetime.fromisoformat('2026-12-12T10:00:00+09:00'),
                    ohlc=ohlc,dates=['20261210',day],expiry=expiry)
            a=verify()
            self.assertFalse(verify('2026-12-14T15:30:01+09:00')['rights'])
            (p/doc['revision_index_sha256']).write_bytes(b'changed')
            self.assertFalse(verify()['rights'])
            self.assertTrue(verify()['session'])
            self.assertTrue(a['session'] and a['rights'])
            self.assertEqual(a['unresolved'],['000001'])
            ohlc['000001']['TDD_HGPRC']=12
            self.assertFalse(market_documents(p,day,'a'*64,raw,datetime.now(timezone.utc),ohlc=ohlc)['session'])
    def test_peer_only(self):
        from work_krx_evidence import sector_excluding_self
        import io,zipfile
        dates=['2026%04d'%i for i in range(40)]
        view=io.BytesIO()
        codes=['%06d'%i for i in range(32)]
        roster={}
        with zipfile.ZipFile(view,'w') as z:
            for i,d in enumerate(dates):
                roster[d]=[dict(code=c,industry='A' if n<10 else 'B') for n,c in enumerate(codes)]
                rows=[dict(ISU_CD=c,ACC_TRDVAL=str(100+i if n<10 else 100),
                        FLUC_RT=str(-10 if n==0 else 2 if n<10 else 0)) for n,c in enumerate(codes)]
                for market,block in [('stk',rows[:16]),('ksq',rows[16:])]:
                    z.writestr(f'krx_source/{market}_bydd_trd_{d}.json',json.dumps(dict(OutBlock_1=block)))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test';p.write_text(json.dumps(dict(membership=roster)))
            a=sector_excluding_self(p,dates,view,[codes[0]],None)[codes[0]]
            self.assertTrue(a['peer_only']['leading'])
            self.assertEqual(a['peer_only']['windows']['20']['breadth'],1)

    def test_event_search_never_grants_clearance(self):
        from work_krx_evidence import events
        p=Path(os.environ.get('RUNNER_TEMP','.'))/'events'
        if not p.exists():self.skipTest('pinned event replay only')
        r=events(p,'011210',dict(corp_code='00106623'),'20261211',datetime.now(timezone.utc))
        self.assertEqual(r['coverage']['B'],'NO_ROWS_RETURNED')
        self.assertEqual(r['coverage']['I']['count'],39)
        self.assertIn('20261019800141',[x['receipt'] for x in r['hits']])
        self.assertFalse(r['clearance'])
        bad=events(p,'011210',dict(corp_code='00106623'),'20261210',datetime.now(timezone.utc))
        self.assertEqual(bad['coverage']['I'],'UNVERIFIED')

class SectorOriginal(TestCase):
    def test_effective_business(self):
        from work_krx_evidence import business_match
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            buf=b'test-only'
            source=sha256(buf).hexdigest()
            ref=dict(document_sha256=source,asof='20260428',code='000001',industry='A',major_products='x',
                source='KIND_OFFICIAL_PRIMARY_BUSINESS',url='https://kind.krx.co.kr/fixture',business_match=True,
                effective_at='2026-05-04T00:00:00+09:00',published_at='2026-04-28T10:00:00+09:00',
                observed_at='2026-04-28T11:00:00+09:00')
            def ok():return business_match('000001',ref,'A',ref['asof'],folder,datetime.fromisoformat('2026-05-04T12:00:00+09:00'))
            (folder/source).write_bytes(buf)
            self.assertFalse(ok())
            ref['asof']='20260504'
            self.assertTrue(ok())
            (folder/source).unlink()
            self.assertFalse(ok())
