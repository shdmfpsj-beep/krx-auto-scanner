import unittest
from swing_core_finance import research_minimal_risk

def old(pending=(),blocked=(),status='FAIL'):
    return dict(pending=list(pending),blocked=list(blocked),optional_missing=[],
                status=status,accounting_cleared=False,trade_approved=False)

class MinimalRiskResearchTests(unittest.TestCase):
    def test_only_named_metrics_demote(self):
        r=research_minimal_risk(old(['RECENT_GROSS_LEVERAGE_UNVERIFIED','LOSS_TREND_UNVERIFIED'],
                                    ['PERSISTENT_OPERATING_LOSSES']),True,'REVIEW_REQUIRED')
        self.assertEqual(r['status'],'CORE_PASS')
        self.assertFalse(r['trade_approved'])
        self.assertEqual(len(r['optional_missing']),3)
    def test_archived_reject_stays_review_for_reconciliation(self):
        r=research_minimal_risk(old([],['EXISTING_LEVERAGE_CEILING_300PCT']),True,'REJECTED_FINANCIAL_RISK')
        self.assertEqual(r['status'],'REVIEW_REQUIRED')
        self.assertIn('PRIOR_HARD_RISK_RECONCILIATION_REQUIRED',r['pending'])
    def test_confirmed_hard_failures_stay(self):
        hard=['KRX_RESTRICTION','MODIFIED_AUDIT_OR_GOING_CONCERN_RISK',
              'PHARMA_BIO_EXCLUDED','ANNUAL_SEVERE_CAPITAL_IMPAIRMENT','VERIFIED_DEFAULT']
        r=research_minimal_risk(old([],hard+['PERSISTENT_OPERATING_LOSSES']),True,'REVIEW_REQUIRED')
        self.assertEqual(r['status'],'FAIL')
        self.assertEqual(set(r['blocked']),set(hard))
    def test_missing_mandatory_stays_and_source_is_bool(self):
        pending=['KRX_RESTRICTION_STATUS_UNVERIFIED','RECENT_LIQUIDITY_RISK_REVIEW',
                 'ANNUAL_CAPITAL_EVIDENCE_MISSING','UNRECOGNIZED_PENDING']
        r=research_minimal_risk(old(pending,[]),1,'REVIEW_REQUIRED')
        self.assertEqual(r['status'],'REVIEW_REQUIRED')
        self.assertTrue(set(pending)<set(r['pending']))
        self.assertIn('OFFICIAL_FINANCIAL_SOURCE_UNVERIFIED',r['pending'])
if __name__=='__main__':unittest.main()
