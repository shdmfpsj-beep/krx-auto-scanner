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
                    doc.update(effective_from='2026-12-10T00:00:00+09:00',known_at='2026-12-12T08:59:00+09:00',
                               effective_through='2026-12-14T15:30:00+09:00')
                    for code,row in doc['rows'].items():row.update(revision_chain_complete=True,document_id=code)
                    for field in ('original_sha256','revision_index_sha256'):
                        source={k:doc[k] for k in ('asof','effective_from','effective_through','known_at')}
                        records=[dict(code=c,market=m,**(dict(status=doc['rows'][c]['status'],document_id=c)
                            if field=='original_sha256' else dict(latest_document_id=c,complete=True))) for c,(m,v) in raw.items()]
                        body=json.dumps(dict(source,complete=True,rows=records)).encode()
                        doc[field]=sha256(body).hexdigest()
                        (p/doc[field]).write_bytes(body)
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
            # Same-market median is +2, unlike the pooled market median of 0.
            self.assertEqual(a['peer_only']['rs_median_daily_pp'],0)
            self.assertFalse(a['peer_only']['leading'])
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
            ref=dict(receipt='20260428000001',corp_name='fixture',asof='20260428',code='000001',industry='A',major_products='x',
                source='KIND_OFFICIAL_PRIMARY_BUSINESS',url='https://kind.krx.co.kr/fixture',business_match=True,
                effective_at='2026-05-04T00:00:00+09:00',published_at='2026-04-28T10:00:00+09:00',
                observed_at='2026-04-28T11:00:00+09:00')
            def ok():return business_match('000001',ref,'A',ref['asof'],folder,datetime.fromisoformat('2026-05-04T12:00:00+09:00'))
            buf=json.dumps(ref).encode()
            ref['document_sha256']=source=sha256(buf).hexdigest()
            (folder/source).write_bytes(buf)
            self.assertFalse(ok())
            ref['asof']='20260504'
            self.assertTrue(ok())
            ref['major_products']='unrelated'
            self.assertFalse(ok())
            ref['major_products']='x'
            (folder/source).unlink()
            self.assertFalse(ok())

class Reuse(TestCase):
    def test_shared_receipt_and_isolation(self):
        from work_krx_evidence import scoped_risks
        day='20261211'
        stamp='2026-12-11T16:00:00+09:00'
        url='https://kind.krx.co.kr/fixture'
        item=dict(code='000001',asof=day,field='delisting',covers_delisting_risk=True,
            state='CLEAR',url=url,official_url=url,document_sha256='a'*64,source_sha256='a'*64,
            document_id='fixture',published_at=stamp,observed_at=stamp,
            vintage='POINT_IN_TIME_LATEST_APPLICABLE_WITH_AMENDMENTS')
        row=dict(code='000001',asof=day,geometry_sha256='b'*64,core={},market_evidence=dict(delisting=item))
        packet=dict(schema='WORK_DAILY_CORE_RISK_EVIDENCE_V1',asof=day,native_archive_sha256='c'*64,
            trade_approved=False,live_delivery=False,rows=[row,dict(row,code='000002',core={'insolvency':{}})])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'risks.json'
            def run():
                p.write_text(json.dumps(packet))
                return scoped_risks(p,sha256(p.read_bytes()).hexdigest(),day,'c'*64,datetime.fromisoformat(stamp))
            rows,_,errors=run()
            self.assertEqual(rows['000001']['core']['delisting_risk'],item)
            self.assertIn('000002',errors)
            item['document_sha256']='d'*64
            self.assertFalse(run()[0]['000001']['core'])
            packet['asof']='20261210'
            with self.assertRaises(ValueError):run()

    def test_refresh_receipt_before_reuse(self):
        from work_krx_standard import collect_one,atomic
        from work_krx_intake import collect
        from unittest.mock import Mock
        cp='12345678';code='000001'
        def filing(n,title):
            return dict(stock_code=code,corp_code=cp,rcept_no=n,rcept_dt=n[:8],report_nm=title)
        annual=filing('20260301000001','사업보고서 (2025.12)')
        recent=filing('20261110000001','분기보고서 (2026.09)')
        body=dict(status='000',page_no=1,total_page=1,total_count=2,list=[annual,recent])
        client=Mock()
        def fetch(name,**kwargs):
            if name=='list.json':return body
            if name!='fnlttSinglAcntAll.json':raise AssertionError(name)
            return dict(status='000',list=[dict(rcept_no=recent['rcept_no'],currency='KRW',account_id='ifrs-full_Equity',
                sj_div='BS',thstrm_amount='120',bsns_year='2026',corp_code=cp,reprt_code='11014')])
        client.get.side_effect=fetch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);index={}
            def read():return collect_one(client,code,'20261211',dict(corp_code=cp),root,index)
            first=read()
            atomic(root/'receipts'/(code+'.json'),first)
            self.assertEqual(read(),first)
            self.assertEqual(client.get.call_count,3)
            with patch.dict(os.environ,WORK_STANDARD_DART_KEY='test-secret'),patch('work_krx_intake.get',side_effect=AssertionError):
                collect(root,'20261211',{code:cp},types=['A'],periodic=index)
                self.assertEqual(json.loads((root/'dart_000001.json').read_bytes()),body)
            recent.update(rcept_no='20261111000002',rcept_dt='20261111')
            self.assertNotEqual(read()['row']['interim_receipt_no'],first['row']['interim_receipt_no'])
            self.assertEqual(client.get.call_count,5)

class HistoricalExport(TestCase):
    def test_date_and_market_coverage(self):
        # Artificial format fixture only, never used by daily analysis.
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); day='20261211'; pin='b'*64
            head='종목코드,시장구분,시가,고가,저가,종가,거래량,거래대금\n'
            rows='000001,KOSPI,9,11,8,10,3,30\n0126Z0,KOSDAQ,9,11,8,10,4,40\n'
            raw={'000001':('KOSPI',10),'0126Z0':('KOSDAQ',10)}
            native={c:dict(ISU_CD=c,BAS_DD=day,MKT_NM=m,TDD_OPNPRC='9',TDD_HGPRC='11',
                  TDD_LWPRC='8',TDD_CLSPRC='10',ACC_TRDVOL='3',ACC_TRDVAL='30') for c,(m,v) in raw.items()}
            member='https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020101'
            def run(content=rows,query=day,stamp='2026-12-12T10:00:00+09:00',url=None,screen=None):
                data=(head+content).encode('cp949')
                (p/'session.csv').write_bytes(data)
                ticket=dict(screenId='MDCSTAT015',trdDd=query,mktId='ALL',share='1',money='1',
                            observed_at=stamp,sha256=sha256(data).hexdigest())
                if screen:ticket.update(url=url,active_screen=screen,title='전종목 시세')
                t=json.dumps(ticket).encode(); h=sha256(t).hexdigest()
                (p/h).write_bytes(t)
                item=dict(format='MDCSTAT015_CSV',asof=day,market_scope=['KOSPI','KOSDAQ'],complete=True,
                     observed_at=stamp,sha256=ticket['sha256'],download_receipt_sha256=h,
                     url=url or 'https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015')
                (p/'manifest.json').write_text(json.dumps(dict(asof=day,price_set=pin,session=item)))
                return market_documents(p,day,pin,raw,datetime.fromisoformat('2026-12-13T00:00:00+09:00'),ohlc=native,dates=['20261210',day])
            a=run()
            self.assertTrue(a['session'])
            self.assertFalse(a['rights'])
            self.assertTrue(run(url=member,screen='12001')['session'])
            self.assertFalse(run(url=member)['session'])
            self.assertFalse(run(url=member,screen='12025')['session'])
            self.assertFalse(run(url=member+'0',screen='12001')['session'])
            self.assertEqual(a['price_scope']['verified_dates'],[day])
            self.assertFalse(a['price_scope']['full_lookback_ohlc'])
            self.assertEqual(run(query='20261210')['price_scope']['verified_dates'],[])
            self.assertEqual(a['export']['activity_mismatches']['ACC_TRDVAL'],1)
            self.assertFalse(run(query='20261210')['session'])
            self.assertFalse(run(stamp='2026-12-11T17:00:00+09:00')['session'])
            for bad in (rows*2,rows.splitlines()[0],rows.replace(',11,',',12,'),rows.replace('0126Z0','012600')):
                self.assertFalse(run(bad)['session'])
