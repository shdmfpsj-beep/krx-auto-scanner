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
        client.get.return_value=dict(total_page=1,list=rows)
        self.assertEqual(report(client,'123456','20261211','12345678')[1],'11014')
        with self.assertRaises(ValueError):report(client,'123456','20261109','12345678')
        rows[-1]['report_nm']='[첨부정정]분기보고서 (2026.09)'
        with self.assertRaises(ValueError):report(client,'123456','20261211','12345678')
