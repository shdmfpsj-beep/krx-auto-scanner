import unittest,tempfile,json
from pathlib import Path
from datetime import datetime
from work_krx_minimum import *

class Minimum(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p=Path(t.name)
        self.day='20261211'
        self.end='2026-12-14T15:30:00+09:00'
        self.now=datetime.fromisoformat('2026-12-14T08:10:00+09:00')
        self.pin='b'*64

    def load(self,**changes):
        doc=dict(field='rights',markets=['KOSPI','KOSDAQ'],complete=True,status='SUCCESS',
                 total=1,rows=[dict(code='100000',market='KOSPI')],observed_at=self.now.isoformat(),
                 through=self.end,basis='EFFECTIVE_PRICE_EVENTS',categories=sorted(EVENTS),corrections_included=True)
        doc['from']='20260915'
        doc.update(changes)
        body=json.dumps(doc).encode()
        key=sha256(body).hexdigest()
        (self.p/key).write_bytes(body)
        ref=dict(sha256=key,url='https://data.krx.co.kr/fixture')
        (self.p/'manifest.json').write_text(json.dumps(dict(asof=self.day,price_set=self.pin,lists={doc['field']:ref})))
        return batch(self.p,self.day,self.pin,'20260915',self.end,self.now)

    def test_sparse_list(self):
        lists=self.load()
        self.assertEqual(select(lists,'100000','KOSPI')['rights']['state'],'REVIEW')
        self.assertEqual(select(lists,'200000','KOSDAQ')['rights']['state'],'CLEAR')
        self.assertEqual(select(self.load(field='management',basis='ACTIVE_OR_SCHEDULED_RESTRICTIONS'),
                                '100000','KOSPI')['management']['state'],'RISK')
        for args in [dict(rows=[],total=0),dict(complete=False),dict(total=2),dict(categories=['split']),
                     dict(through='2026-12-13T15:30:00+09:00'),dict(corrections_included=False)]:
            self.assertEqual(select(self.load(**args),'200000','KOSDAQ'),{})

    def test_reuse_and_conflict(self):
        row=dict(batch_findings={k:dict(state='CLEAR',source='a'*64) for k in RESTRICTIONS+('rights',)},
                 issuer_findings=dict(periodic_check=dict(state='MATCHED_IN_PERIODIC_INDEX',annual='A',
                    interim='Q',index_sha256='b'*64),audit=dict(receipt='A',source_sha256='a'*64,
                    basis='ANNUAL_ORIGINAL_TABLE_EXTRACT',opinion='UNQUALIFIED_RECORDED',
                    going_concern='NO_UNCERTAINTY_IN_TABLE'),capital=dict(interim=dict(receipt='Q',
                    state='NO_DEFICIT_IN_STATEMENT'))))
        self.assertEqual(evaluate(row,None,{},self.end)['unresolved'],['insolvency'])
        core={'insolvency':dict(state='CLEAR',source_sha256='b'*64)}
        checks=evaluate(row,None,core,self.end)
        self.assertFalse(checks['unresolved'])
        top=dict(code='200000',minimum=checks)
        pins={(self.day,'200000','minimum'):risk_hash(top,self.day,self.pin)}
        self.assertTrue(verified_top(top,self.day,self.pin,pins))
        top['entry_low']=10000
        self.assertFalse(verified_top(top,self.day,self.pin,pins))
        row['issuer_findings']['continuity']=[dict(day=self.day,flags=['BASE_PRICE_BREAK'])]
        self.assertIn('rights',evaluate(row,None,core,self.end)['unresolved'])
        core['audit_opinion']=dict(state='RISK',source_sha256='c'*64)
        self.assertIn('audit_opinion',evaluate(row,None,core,self.end)['excluded'])

    def test_watch_cash_vs_pending_entry(self):
        from work_krx_classify import classify
        from work_krx_light import assess
        c='100000'
        proof=dict(regular_session_certified=True,duplicate_scope_verified=True)
        scan={c:dict(asof=self.day,market='KOSPI',metrics=dict(atr14=100),overheated=False,
                     pharmaceutical_biotech_excluded=False)}
        row=dict(code=c,name='fixture',origin='NEXTGEN',reasons=[],close=10000,band=None,
                 work_finance=assess(c,None,None,self.day,None))
        def run():
            return classify([row],scan,{c:('KOSPI',10000)},set(),{},{},proof,self.day,self.pin,self.end,self.now.isoformat())
        self.assertEqual(run()['decision'],'CASH')
        row.update(band=[9900,10000],stop=9600,r1=11000)
        self.assertEqual(run()['decision'],'HOLD')
        self.assertEqual(run()['review'][0]['risk_scope']['states']['rights'],'UNKNOWN')
        row['batch_findings']=select(self.load(field='management',basis='ACTIVE_OR_SCHEDULED_RESTRICTIONS'),'100000','KOSPI')
        self.assertEqual(run()['disposition_counts'],{'EXCLUDED':1})

class PositiveNotices(unittest.TestCase):
    def test_titles_cannot_clear_or_exclude(self):
        for field,title in [('insolvency','회생절차 개시신청'),('liquidation','정리매매'),
            ('delisting_risk','상장적격성 실질심사'),('rights','권리락')]:
            leads=event_leads([dict(report_nm=title,rcept_no='20261214000001')])
            row=dict(issuer_findings=dict(new_notice_leads=leads))
            checks=evaluate(row,None,{field:dict(state='CLEAR',source_sha256='a'*64)},'expiry')
            self.assertEqual(checks['states'][field],'REVIEW')
            self.assertFalse(checks['excluded'])
            self.assertEqual(evaluate(row,None,{field:dict(state='RISK',source_sha256='a'*64)},'expiry')['excluded'],[field])
        self.assertFalse(event_leads([]))
        self.assertFalse(event_leads([dict(report_nm='주주명부폐쇄기간 또는 기준일 설정',rcept_no='20261214000002')]))

    def test_entry_day_index(self):
        import work_krx_intake as intake
        from work_krx_evidence import events
        from unittest.mock import patch
        code='000001'
        corp='00000001'
        instant=datetime.fromisoformat('2026-12-14T07:59:00+09:00')
        def response(url,q,post=False):
            self.assertEqual(q['end_de'],'20261214')
            rows=[dict(stock_code=code,corp_code=corp,rcept_no='2026121400000'+str(i),
                       rcept_dt='20261214',report_nm=n) for i,n in enumerate(['정리매매 개시','잠정 실적'])]
            return json.dumps(dict(status='000',total_page=1,page_no=1,total_count=2,list=rows)).encode()
        with tempfile.TemporaryDirectory() as tmp,patch.object(intake,'get',response) as request,patch.object(
                intake,'datetime') as clock,patch.dict(intake.os.environ,WORK_STANDARD_DART_KEY='offline-placeholder'):
            clock.now.return_value=instant
            intake.collect(Path(tmp),'20261211',{code:corp},types=('I',),entry_day='20261214')
            def read(at):
                return events(Path(tmp),code,dict(corp_code=corp),'20261211',at)
            self.assertFalse(read(instant-timedelta(seconds=1))['hits'])
            d=read(instant)
            self.assertEqual([r['title'] for r in d['hits']],['정리매매 개시'])
            self.assertFalse(d['income_notices'])
            self.assertFalse(d['clearance'])
