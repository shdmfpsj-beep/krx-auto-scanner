import unittest
from reality_delivery_gate import validate


def report():
    return {'asof':'20261207','source_sha256':'a'*64,'phase':'OFFLINE_RESEARCH_ONLY',
            'trade_approved':False,'live_delivery':False,'decision':'CASH_NO_ELIGIBLE',
            'top':[],'watch':[],'review':[],
            'data_scope':{'regular_session_certified':False,'corporate_actions_certified':False,
                          'price_archive':'EXACT_OFFICIAL_DAILY'}}


class DeliveryGateTests(unittest.TestCase):
    def test_pin_research_and_known_price_before_cash(self):
        x=report()
        self.assertEqual(validate(x,'20261207','a'*64),{'top':0,'watch':0,'review':0})
        for m in ({'asof':'20261208'},{'live_delivery':True},{'data_scope':{}},
                  {'source_sha256':'b'*64},{'decision':'REVIEW_DATA_PENDING'}):
            with self.assertRaises(ValueError):
                validate(x|m,'20261207','a'*64)

    def test_reject_duplicate_and_fill_claim(self):
        x=report()
        r={'code':'000001','trade_approved':False}
        with self.assertRaises(ValueError):
            validate(x|{'review':[r],'watch':[r]},'20261207','a'*64)
        with self.assertRaises(ValueError):
            validate(x|{'followup':{'rows':[{'fill':13500}]}},'20261207','a'*64)

    def test_no_top_with_action_scope_unverified_or_risk_above_five(self):
        x=report()
        r={'code':'000001','trade_approved':False,'tier':'TOP B',
           'band':[98,100],'stop':95,'core_state':'CORE_PASS'}
        x=x|{'decision':'RESEARCH_TOP','top':[r]}
        with self.assertRaises(ValueError):
            validate(x,'20261207','a'*64)
        x['data_scope'].update({'regular_session_certified':True,'corporate_actions_certified':True})
        self.assertEqual(validate(x,'20261207','a'*64)['top'],1)
        r['stop']=94
        with self.assertRaises(ValueError):
            validate(x,'20261207','a'*64)

if __name__=='__main__':
    unittest.main()
