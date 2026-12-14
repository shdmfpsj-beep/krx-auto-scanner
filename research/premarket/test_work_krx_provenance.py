"""Focused market scope and per-issuer guards. All approvals here are synthetic."""
import unittest
from work_krx_provenance import equity_screen,market_scan,ENDPOINTS

class Evidence(unittest.TestCase):
    def test_controlling_interest(self):
        doc={'statement_division':'CFS','receipt':'example','rows':[
            dict(sj_div='BS',account_id='ifrs-full_'+k,thstrm_amount=v) for k,v in [
            ('Equity','140'),('IssuedCapital','100'),('EquityAttributableToOwnersOfParent','90'),
            ('NoncontrollingInterests','50')]]}
        self.assertEqual(equity_screen(doc)['state'],'BELOW_CAPITAL_REVIEW')
        doc['rows'].pop()
        self.assertEqual(equity_screen(doc)['state'],'UNVERIFIED')

    def test_local_breaks(self):
        data={};days=['20261210','20261211']
        for i,d in enumerate(days):
            for m,e in ENDPOINTS.items():
                data[d,e]=[dict(MKT_NM=m,BAS_DD=d,ISU_CD=m,LIST_SHRS=str(100+i if m=='KOSPI' else 100),
                                TDD_CLSPRC='50',CMPPREVDD_PRC='1' if m=='KOSPI' else '0')]
        scan,_=market_scan(data,days)
        self.assertEqual(scan['latest'],{'KOSPI':['SHARES_CHANGED','BASE_PRICE_BREAK']})

    def test_isolation(self):
        from work_krx_classify import classify,CORE,geometry_key
        from work_krx_light import assess
        from unittest.mock import patch
        day='20261211';expiry='2026-12-14T15:30:00+09:00';pin='a'*64
        rows=[];risks={};scan={};raw={};listing={}
        for c in ['000001','000002']:
            f=assess(c,None,None,day,None)
            f.update(local_flags=['CAPITAL_REVIEW'],equity_krw=100,capital_krw=None)
            row=dict(code=c,name='fixture',origin='NEXTGEN',route='TEST',band=[9900,10000],
                stop=9600,close=10000,r1=11000,r2=None,reasons=[],signal_date=day,
                work_finance=f,rights_pending=c=='000001')
            rows.append(row)
            risks[c]=dict(core={k:dict(state='CLEAR',source_sha256='f'*64) for k in CORE},geometry_sha256=geometry_key(row,day,pin,expiry))
            listing[c]='CLEAR'
            scan[c]=dict(asof=day,market='KOSPI',metrics={'atr14':200},overheated=False,pharmaceutical_biotech_excluded=False)
            raw[c]=('KOSPI',10000)
        for candidate in rows:
            candidate['batch_findings']={k:dict(state='CLEAR',source='e'*64) for k in (
                'management','halt','delisted','liquidation','rights')}
        proof=dict(regular_session_certified=True,duplicate_scope_verified=True)
        with patch('work_krx_classify.excluded_business',return_value=False):
            def run():return classify(rows,scan,raw,set(),listing,risks,proof,day,pin,expiry,'2026-12-13T10:00:00+09:00')
            d=run()
            self.assertEqual([x['code'] for x in d['top']],['000002'])
            self.assertEqual(d['review'][0]['code'],'000001')
            rows[1]['work_finance']['capital_krw']=101
            self.assertEqual(run()['top'],[])
            rows[1]['work_finance']['capital_krw']=None
            self.assertEqual(run()['decision'],'RESEARCH_TOP')
            del rows[1]['batch_findings']['rights']
            self.assertEqual(run()['decision'],'HOLD')
            self.assertEqual(run()['top'],[])

class AnnualReuse(unittest.TestCase):
    def test_annual_cache_scope(self):
        from datetime import datetime
        import json
        from pathlib import Path
        from work_krx_provenance import reuse_annual
        archive=json.loads(Path(__file__).with_name('work_annual_tables_20261211.json').read_bytes())['tables']
        code='011210'
        a=archive[code]
        now='2026-12-13T12:00:00+09:00'
        meta=dict(corp_code=a['corp_code'],statement_division='CFS',fiscal_year='2026',receipt='20261113000731',source_sha256='f'*64)
        chain=dict(eligible=True,receipt=meta['receipt'],statement_hash=meta['source_sha256'])
        q=dict(corp_code=a['corp_code'],bgn_de='20250601',last_reprt_at='N',pblntf_ty='A')
        row=dict(stock_code=code,corp_code=a['corp_code'],rcept_dt=a['receipt'][:8],rcept_no=a['receipt'],report_nm='사업보고서 (2025.12)')
        body=dict(status='000',total_page=1,page_no=1,total_count=1,list=[row])
        def read():return reuse_annual(archive,code,meta,chain,{'dart_'+code:(q,body,now)},datetime.fromisoformat(now))
        self.assertEqual(read()['receipt'],a['receipt'])
        row['report_nm']='[첨부정정]사업보고서 (2025.12)'
        self.assertIsNone(read())
        row['report_nm']='사업보고서 (2025.12)'
        meta['statement_division']='OFS'
        self.assertIsNone(read())
        meta['statement_division']='CFS'
        body['total_page']=2
        self.assertIsNone(read())
        body['total_page']=1
        chain['eligible']=False
        self.assertIsNone(read())
