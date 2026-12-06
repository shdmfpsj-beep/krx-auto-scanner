from unittest import TestCase
from ml_common_gate import comparison, eligible


class GateTests(TestCase):
    day='20261204'

    def fixture(self):
        p={'code':'000001','entry_low':97,'entry_high':100,'stop_ref':95,
           'geometry_validated':True,'entry_status':'NEAR_ENTRY'}
        c=p|{'technical_status':'NEAR_ENTRY','financial_verdict':'PASS',
             'approval_scope':'REQUIRED','financial_excludes_issuer':False,
             'financial_blocks_execution':False}
        return ({'asof':self.day,'schema':'C3_CANDIDATE_DECISIONS_V1','candidates':[c]},
                {'asof':self.day,'schema':'C3_NEXTGEN_OPERATING_V2','candidates':[p]},
                {'sessions':20,'blocked_codes':[]})

    def test_requires_same_policy_and_band_cap(self):
        a,b,c=self.fixture()
        self.assertEqual(eligible(self.day,a,b,c),{'000001'})
        a['candidates'][0]['stop_ref']=94
        b['candidates'][0]['stop_ref']=94
        self.assertEqual(eligible(self.day,a,b,c),set())

    def test_finance_pending_and_duplicate_never_join(self):
        a,b,c=self.fixture()
        self.assertEqual(eligible(self.day,a,b,c|{'blocked_codes':['000001']}),set())
        a['candidates'][0]['financial_verdict']='REVIEW_REQUIRED'
        self.assertEqual(eligible(self.day,a,b,c),set())

    def test_same_common_pool_and_single_not_comparable(self):
        f={'use':'PRIVATE_RESEARCH_ONLY','labels_included':False,'trade_approved':False,
           'model_order':['000003','000002','000001'],'rs_order':['000001','000002','000003']}
        self.assertFalse(comparison(f,{'000001','000002'})['same_order'])
        self.assertEqual(comparison(f,{'000001'})['status'],'INSUFFICIENT_COMMON_POOL_FOR_RANK_COMPARISON')
        with self.assertRaisesRegex(ValueError,'UNEQUAL_SCORE'):
            comparison(f|{'rs_order':['000004']},{'000001'})
