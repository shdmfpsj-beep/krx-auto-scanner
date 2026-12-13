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
            risks[c]=dict(core={k:dict(state='CLEAR') for k in CORE},geometry_sha256=geometry_key(row,day,pin,expiry))
            listing[c]='CLEAR'
            scan[c]=dict(asof=day,market='KOSPI',metrics={'atr14':200},overheated=False,pharmaceutical_biotech_excluded=False)
            raw[c]=('KOSPI',10000)
        proof=dict(regular_session_certified=True,corporate_actions_certified=True,duplicate_scope_verified=True)
        with patch('work_krx_classify.excluded_business',return_value=False):
            def run():return classify(rows,scan,raw,set(),listing,risks,proof,day,pin,expiry,'2026-12-13T10:00:00+09:00')
            d=run()
            self.assertEqual([x['code'] for x in d['top']],['000002'])
            self.assertEqual(d['review'][0]['code'],'000001')
            rows[1]['work_finance']['capital_krw']=101
            self.assertEqual(run()['top'],[])
            rows[1]['work_finance']['capital_krw']=None
            proof['corporate_actions_certified']=False
            self.assertEqual(run()['decision'],'HOLD')
            self.assertEqual(run()['top'],[])
