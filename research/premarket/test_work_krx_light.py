import unittest
from work_krx_light import *

def sample(q='11014', sales=(30,25,100,90), op=(5,-3,2,1), div='CFS'):
    rows=[]
    for k,v in [('ifrs-full_Revenue',sales),('dart_OperatingIncomeLoss',op)]:
        r=dict(account_id=k)
        for field,n in zip(['thstrm_amount','frmtrm_q_amount','thstrm_add_amount','frmtrm_add_amount'],v):
            if n is not None:r[field]=str(n)
        rows.append(r)
    return dict(rows=rows,report_code=q,statement_division=div,corp_code='12345678',
                fiscal_year='2026',closing_month='12')

class Light(unittest.TestCase):
    def test_five(self):
        self.assertEqual(points(sample())['points'],5)
    def test_none(self):
        self.assertEqual((points()['points'],points()['weight']),(None,0))
    def test_q1(self):
        self.assertEqual(points(sample('11013',sales=(10,9,None,None),op=(2,1,None,None)))['weight'],3)
    def test_financial(self):
        self.assertEqual(points(sample(),financial=True)['weight'],2)
    def test_loss(self):
        a=points(sample(op=(-5,-8,-10,20)))
        self.assertEqual(a['profit_changes'],['TURN_LOSS','LOSS_NARROWED'])
        self.assertEqual(a['points'],2)
    def test_zero(self):
        self.assertEqual(points(sample(op=(0,0,0,0)))['points'],2)
    def test_diff(self):
        x=sample(sales=(None,None,120,100))
        self.assertEqual(points(x,sample('11012'))['sales'][2:],[20,10])
        self.assertEqual(points(x,sample('11012',div='OFS'))['sales'][2:],[None,None])
    def test_q4(self):
        a=sample('11011')
        for r in a['rows']:
            r.update(thstrm_amount='200',frmtrm_amount='180')
        self.assertEqual(points(a,sample())['sales'],[200,180,100,90])
    def test_conflict(self):
        x=sample()
        x['rows'].append(dict(x['rows'][0],thstrm_amount='5'))
        self.assertEqual(points(x)['weight'],3)
    def test_not_approved(self):
        self.assertEqual(assess('000001',None,None,'20261211',None)['clearance'],'INDEPENDENT_CORE_PROOF_REQUIRED')
    def test_amendment(self):
        r=assess('000001',{'disclosure_version':{'attachment_review_required':True}},None,'20261211',None)
        self.assertIn('ATTACHMENT_AMENDMENT_CONTENT_REVIEW',r['local_flags'])

    def test_report_time_and_correction(self):
        from work_krx_standard import report
        from unittest.mock import Mock
        client=Mock()
        rows=[dict(stock_code='123456',corp_code='12345678',rcept_no=n+'000001',
              rcept_dt=n,report_nm=name) for n,name in [('20260310','사업보고서 (2025.12)'),
              ('20261110','분기보고서 (2026.09)')]]
        client.get.return_value=dict(status='000',page_no=1,total_count=len(rows),total_page=1,list=rows)
        self.assertEqual(report(client,'123456','20261211','12345678')[1],'11014')
        with self.assertRaises(ValueError):report(client,'123456','20261109','12345678')
        rows[-1]['report_nm']='[첨부정정]분기보고서 (2026.09)'
        with self.assertRaises(ValueError):report(client,'123456','20261211','12345678')

    def test_q1_contradiction_dots(self):
        f=points(sample('11013',sales=(50,90,100,90),op=(2,1,2,1)))
        self.assertIsNone(f['criteria']['sales_ytd'])
        self.assertIsNone(f['criteria']['positive_margin'])
        self.assertEqual(f['points'],1)

    def test_exact_stop(self):
        from work_krx_classify import classify
        from unittest.mock import patch
        row=dict(code='000001',name='합성',band=[9900,10000],close=10000,stop=9500,
            origin='NEXTGEN',signal_date='20261211',route='TEST',r1=11000,r2=None,reasons=[],
            work_finance=assess('000001',None,None,'20261211',None))
        scan=dict(asof='20261211',market='KOSPI',metrics={'atr14':200},overheated=False,
                  pharmaceutical_biotech_excluded=False)
        def run():
            with patch('work_krx_classify.excluded_business',return_value=False):
                return classify([row],{'000001':scan},{'000001':('KOSPI',10000)},set(),{},{},{},
                    '20261211','a'*64,'2026-12-14T15:30:00+09:00','2026-12-12T09:00:00+09:00')['candidate_disposition'][0]
        x=run()
        self.assertEqual(x['risk_pct'],5)
        self.assertFalse(x['core_pass'])
        row['stop']=9499
        self.assertIsNone(run()['band'])

    def test_pinned_artifact_if_restored(self):
        import os
        from datetime import timezone
        p=Path(os.environ.get('RUNNER_TEMP','.'))/'restored/analysis'
        if not p.exists():self.skipTest('isolated unit run')
        data=json.loads((p/'issuer.json').read_bytes())
        orig=json.loads((p/'public_statement_evidence.json').read_bytes())['original_statements']
        by={x['ticker']:x for x in data['excluded']}
        out=cohort(p,by,by,'20261211',datetime.now(timezone.utc))
        self.assertEqual(len(out),27)
        self.assertEqual(sum(r['debt_only'] for r in out.values()),10)
        self.assertEqual(sum(bool(r['warnings']) for r in out.values()),4)
        self.assertEqual(sum(r['finance']['weight']==5 for r in out.values()),20)
        self.assertTrue(all(not r['point_in_time_snapshot_verified'] for r in out.values()))
        x=orig[0]
        x['interim']['payload']['status']='013'
        altered=assess(x['code'],by[x['code']],x,'20261211',datetime.now(timezone.utc))
        self.assertEqual(altered['finance']['weight'],0)

    def test_independent_proof_and_ranking(self):
        from work_krx_classify import classify, geometry_key, CORE
        from unittest.mock import patch
        day='20261211'
        expiry='2026-12-14T15:30:00+09:00'
        now='2026-12-12T09:00:00+09:00'
        code='000001'
        f=assess(code,None,None,day,None)
        f.update(finance=points(sample()),local_flags=[])
        row=dict(code=code,name='합성',band=[9900,10000],close=10000,stop=9600,origin='INDEPENDENT',
            signal_date=day,route='TEST',r1=11000,r2=None,reasons=[],work_finance=f)
        scan=dict(asof=day,market='KOSPI',metrics={'atr14':200},overheated=False,
                  pharmaceutical_biotech_excluded=False)
        for candidate in [row]:
            candidate['batch_findings']={k:dict(state='CLEAR',source='e'*64) for k in (
                'management','halt','delisted','liquidation','rights')}
        proof=dict(regular_session_certified=True,duplicate_scope_verified=True)
        key=geometry_key(row,day,'b'*64,expiry)
        risk={code:dict(geometry_sha256=key,core={k:dict(state='CLEAR',source_sha256='f'*64) for k in CORE})}
        def run():
            with patch('work_krx_classify.excluded_business',return_value=False):
                return classify([row],{code:scan},{code:('KOSPI',10000)},set(),{code:'CLEAR'},risk,proof,
                                 day,'b'*64,expiry,now)['candidate_disposition'][0]
        x=run()
        self.assertEqual(x['bucket'],'TOP A')
        self.assertEqual(x['research_score']['components']['growth'],5)
        self.assertIsNone(x['ranking_score']['components']['growth'])
        risk[code]['core']['insolvency']['state']='RISK'
        self.assertEqual(run()['bucket'],'EXCLUDED')
        del risk[code]['core']['insolvency']
        self.assertEqual(run()['bucket'],'REVIEW')
        risk[code]['geometry_sha256']='a'*64
        self.assertFalse(run()['core_pass'])
