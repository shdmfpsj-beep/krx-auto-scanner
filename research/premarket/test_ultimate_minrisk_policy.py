import unittest
from unittest.mock import patch
from ultimate_minrisk_policy import minimal_risk, reweight, price_class, final_class, grouped_ranks
class PolicyTests(unittest.TestCase):
    def mock(self,pending=(),blocked=(),status='CORE_PASS'):
        return patch('ultimate_minrisk_policy.cash_risk',return_value=dict(pending=list(pending),blocked=list(blocked),status=status,optional_missing=['interest_expense']))
    def test_optional_only(self):
        with self.mock(['ANNUAL_GROSS_LEVERAGE_UNVERIFIED','LOSS_TREND_UNVERIFIED']):
            self.assertEqual(minimal_risk({'decision_basis':{'source_validated':True}},(1,1),'CLEAR')['status'],'CORE_PASS')
    def test_critical_unknown(self):
        with self.mock(['KRX_RESTRICTION_STATUS_UNVERIFIED','ANNUAL_CAPITAL_EVIDENCE_MISSING']):
            self.assertEqual(minimal_risk({'decision_basis':{'source_validated':True}},(None,None))['status'],'REVIEW_REQUIRED')
    def test_hard_risk(self):
        with self.mock(blocked=['ANNUAL_SEVERE_CAPITAL_IMPAIRMENT','KRX_RESTRICTION']):
            self.assertEqual(minimal_risk({'decision_basis':{'source_validated':True}},(1,1),'RESTRICTED')['status'],'FAIL')
    def test_prior_rejection_reconciliation(self):
        with self.mock(blocked=['ANNUAL_GROSS_LEVERAGE_OVER_EXISTING_CAP'],status='FAIL'):
            r=minimal_risk({'financial_verdict':'REJECTED_FINANCIAL_RISK','decision_basis':{'source_validated':True}},(1,1),'CLEAR')
            self.assertIn('PRIOR_HARD_RISK_RECONCILIATION_REQUIRED',r['pending'])
    def test_null_source(self):
        with self.mock():
            self.assertEqual(minimal_risk({'decision_basis':None},(1,1),'CLEAR')['status'],'REVIEW_REQUIRED')
    def test_score_no_rescale(self):
        r=reweight(dict(components=dict(structure=35,turnover=15,relative_strength=5,sector=None,growth=None)))
        self.assertEqual((r['observed_points'],r['observed_weight'],r['full_score']),(80,80,None))
    def test_price_and_final(self):
        r=dict(entry_status='NEAR_ENTRY',entry_low=960,entry_high=1000,stop_ref=950,close=1020,r1_ref=1100,geometry_validated=True)
        core={'status':'CORE_PASS'}
        self.assertEqual(price_class(r,core),'TOP_B_ELIGIBLE')
        self.assertEqual(price_class(dict(r,close=1021),core),'WATCH')
        self.assertEqual(price_class(dict(r,stop_ref=949),core),'WATCH')
        self.assertEqual(price_class(dict(r,entry_status='ENTRY_READY',close=980),core),'TOP_A_ELIGIBLE')
        self.assertEqual(price_class(r,core,True),'DUPLICATE_EXCLUDED')
        self.assertEqual(final_class('WATCH',{'status':'REVIEW_REQUIRED'}),'REVIEW')
        self.assertEqual(final_class('WATCH',core),'WATCH')
    def test_grouped_rank_ties(self):
        x=dict(evidence=['structure'],growth_basis=None,observed_points=10,observed_weight=35)
        rows=[dict(code=c,new_state='WATCH',old_score=x,new_score=x) for c in ['1','2']]
        self.assertEqual([r['new_rank'] for r in grouped_ranks(rows)[0]['rows']],[1,1])
