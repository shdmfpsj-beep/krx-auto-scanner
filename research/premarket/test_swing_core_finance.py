from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

from swing_core_finance import cash_risk, issued_capital, payload_hash, listing_evidence, add_mobile_summary, same_archived_financial_verdict

def fixture():
    return {'ticker':'123456','corp_code':'87654321','sector_profile':'MANUFACTURING',
        'statement_division':'CFS','annual_receipt_no':'20260317000873','filing_date':'2026-03-17',
        'equity_krw':100,'liabilities_krw':90,'operating_profit_krw':3,
        'recent_metrics':{'equity':110,'liabilities':99,'operating_profit':2,
                          'current_assets':80,'current_liabilities':50,'cash':30},
        'annual_trend':{'previous_operating_profit':2},
        'risk_assessment':{'mandatory_missing':['interest_bearing_debt_excluding_leases',
                                               'interest_expense','receivables'],'hard_failures':[]},
        'audit':{'state':'PASS'},
        'note_normalization':{'state':'VALIDATED_ORIGINAL_NOTE_EVIDENCE','audit':{'state':'PASS'},
            'identity':{'receipt_no':'20260317000873','ticker':'123456','corp_code':'87654321',
                        'division':'CFS'}}}

class CoreFinanceTests(TestCase):
    def test_legacy_qualified_is_only_a_label_when_all_archived_decisions_agree(self):
        source = dict(financial_verdict='QUALIFIED',financial_decision='PASS',
                      financial_evidence_complete=True,financial_risk_gate_pass=True,
                      exclusion_reasons=[])
        self.assertTrue(same_archived_financial_verdict('PASS',source,'PASS'))
        self.assertTrue(same_archived_financial_verdict('REVIEW_REQUIRED',
                        {'financial_verdict':'REVIEW_REQUIRED'},None))
        self.assertFalse(same_archived_financial_verdict('PASS',source,None))
        self.assertFalse(same_archived_financial_verdict('PASS',source,'REVIEW_REQUIRED'))
        for change in (dict(financial_decision='REVIEW_REQUIRED'),dict(financial_evidence_complete=False),
                       dict(financial_risk_gate_pass=False),dict(exclusion_reasons=['AUDIT']),
                       dict(financial_verdict='REJECTED_FINANCIAL_RISK')):
            self.assertFalse(same_archived_financial_verdict('PASS',source|change,'PASS'))

    def test_details_do_not_gate_but_unknown_listing_does(self):
        r=fixture()
        self.assertEqual(cash_risk(r,(90,90),'CLEAR')['status'],'CORE_PASS')
        x=cash_risk(r,(90,90))
        self.assertEqual(x['status'],'REVIEW_REQUIRED')
        self.assertTrue(x['accounting_cleared'])
        self.assertFalse(x['trade_approved'])
        self.assertEqual(x['pending'],['KRX_RESTRICTION_STATUS_UNVERIFIED'])

    def test_severe_risk_never_silently_passes(self):
        for r,cap,listing in (
            (fixture()|{'equity_krw':0},(90,90),'CLEAR'),
            (fixture()|{'equity_krw':45},(90,90),'CLEAR'),
            (fixture()|{'liabilities_krw':301},(90,90),'CLEAR'),
            (fixture()|{'audit':{'state':'FAIL'}},(90,90),'CLEAR'),
            (fixture(),(90,90),'RESTRICTED'),
        ):
            self.assertEqual(cash_risk(r,cap,listing)['status'],'FAIL')
        r=fixture()
        r['operating_profit_krw']=-3
        r['annual_trend']['previous_operating_profit']=-1
        r['recent_metrics']['operating_profit']=-4
        self.assertIn('PERSISTENT_OPERATING_LOSSES',cash_risk(r,(90,90),'CLEAR')['blocked'])

    def test_missing_core_genuine_liquidity_or_unknown_amendment_stays_review(self):
        r=fixture()
        for case,cap in (
            (r,(None,90)),
            (r|{'recent_metrics':r['recent_metrics']|{'current_assets':49}},(90,90)),
            (r|{'disclosure_version':{'attachment_review_required':True}},(90,90)),
            (r|{'note_normalization':{'state':'UNREAD'}},(90,90)),
            (r|{'sector_profile':'FINANCIAL_SPECIAL_MODEL_REQUIRED'},(90,90)),
        ):
            self.assertEqual(cash_risk(case,cap,'CLEAR')['status'],'REVIEW_REQUIRED')

    def test_dart_capital_vintage_and_amount(self):
        r=fixture()
        p={'status':'000','list':[{'account_id':'ifrs-full_IssuedCapital','sj_div':'BS',
            'rcept_no':r['annual_receipt_no'],'currency':'KRW','thstrm_amount':'90,000'}]}
        h=payload_hash(p)
        entry={'sha256':h,'payload':p,'observed_at':'2026-12-07T23:31:12+00:00',
               'identity':{'endpoint':'fnlttSinglAcntAll.json','receipt':r['annual_receipt_no'],
                   'params':{'corp_code':r['corp_code'],'fs_div':'CFS','reprt_code':'11011'}}}
        r['decision_basis']={'annual_sha256':h,'source_validated':True}
        cutoff=datetime.fromisoformat('2026-12-07T23:36:51+00:00')
        self.assertEqual(issued_capital(entry,r,'annual','20261207',cutoff),90000)
        self.assertIsNone(issued_capital(entry|{'observed_at':'2026-12-08T23:36:51+00:00'},
                                         r,'annual','20261207',cutoff))
        self.assertIsNone(issued_capital(entry|{'payload':p|{'status':'020'}},r,'annual','20261207',cutoff))
        self.assertIsNone(issued_capital(entry,r|{'statement_division':'OFS'},'annual','20261207',cutoff))
        self.assertIsNone(issued_capital(entry,r,'annual','20260317',cutoff))

    def test_listing_snapshot_missing_flags_are_not_clear(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'status.json'
            b={'schema':'KRX_LISTING_STATUS_RESEARCH_V1','asof':'20261207',
               'source':'KRX_OFFICIAL_DATED_LISTING_RESTRICTION_SNAPSHOT','scope_verified':True,
               'rows':[{'code':'123456','halted':False},
                       {'code':'123457','halted':True},
                       {'code':'123458','halted':False,'management_designated':False,
                        'severe_trading_restriction':False}]}
            p.write_text(json.dumps(b,sort_keys=True,separators=(',',':')))
            self.assertEqual(listing_evidence(p,payload_hash(b),'20261207'),
                             {'123457':'RESTRICTED'})
            with self.assertRaisesRegex(ValueError,'UNVERIFIED_DATED'):
                listing_evidence(p,payload_hash(b),'20261208')

    def test_clearance_requires_dated_positive_or_negative_receipts_per_category(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'dated.json'
            basis={'code':'123456','asof':'20261207','query_status':'EXACT_DAY_EXPLICIT_STATUS',
                   'official_url':'https://data.krx.co.kr/contents/MDC/STAT/issue/MDCSTAT213.jsp',
                   'raw_response_sha256':'a'*64,'restricted':False}
            b={'schema':'KRX_LISTING_STATUS_RESEARCH_V2','asof':'20261207',
               'source':'KRX_OFFICIAL_DATED_LISTING_RESTRICTION_SNAPSHOT','scope_verified':True,
               'rows':[{'code':'123456','evidence':{}}]}
            evidence=b['rows'][0]['evidence']
            def load():
                p.write_text(json.dumps(b,sort_keys=True,separators=(',',':')))
                return listing_evidence(p,payload_hash(b),'20261207')
            evidence['halted']=basis
            self.assertEqual(load(),{})
            evidence['management_designated']=basis
            evidence['severe_trading_restriction']=basis
            self.assertEqual(load(),{'123456':'CLEAR'})
            evidence['halted']=basis|{'restricted':True}
            self.assertEqual(load(),{'123456':'RESTRICTED'})
            evidence['halted']=basis|{'query_status':'NO_ROWS_OR_LOGOUT'}
            with self.assertRaisesRegex(ValueError,'CATEGORY_RECEIPT'):
                load()

    def test_mobile_shadow_only_same_asof_and_no_candidate_replacement(self):
        r={'schema':'ULTIMATE_CORE_FINANCE_RESEARCH_V1','asof':'20261207','trade_approved':False,
           'original_counts':{'REVIEW_REQUIRED':20},'shadow_counts':{'REVIEW_REQUIRED':20,'FAIL':1},
           'accounting_cleared':8,'technical_eligible':0,'new_finance_pass':0}
        p='<main>2026-12-07 종가 기준<section>TOP5 CASH</section></main>'
        out=add_mobile_summary(p,r)
        self.assertIn('<section>TOP5 CASH</section>',out)
        self.assertIn('8건은',out)
        with self.assertRaises(ValueError):
            add_mobile_summary(p,r|{'asof':'20261208'})
        with self.assertRaises(ValueError):
            add_mobile_summary(out,r)
