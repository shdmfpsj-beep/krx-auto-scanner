from unittest import TestCase

from finance_review_prep import prepare
import test_pilot_compare as pilot_fixtures


class FinanceReviewPrepTests(TestCase):
    def fixture(self):
        result=pilot_fixtures.PilotComparisonTests().fixture()
        result['result']['native_sha256']='a'*64
        result['result']['rows'][-1]['research_plan']={
           'entry_low':101,'entry_high':104,'structural_stop':100,'resistance_reference':116,
           'band_computed_asof':'20261203','setup_first_usable_on':'20261202'}
        return result

    def test_requests_never_report_approval_and_are_bound_to_code_and_band(self):
        a=self.fixture()
        r=prepare(a)
        self.assertFalse(r['automatic_submission'])
        self.assertFalse(r['trade_approved'])
        self.assertEqual(len(r['requests']),1)
        start=r['requests'][0]
        self.assertEqual(start['code'],'123457')
        self.assertEqual(start['state'],'PENDING_INDEPENDENT_ISSUER_REVIEW')
        a['result']['rows'][-1]['code']='123458'
        changed=prepare(a)['requests'][0]
        self.assertNotEqual(start['request_id'],changed['request_id'])
        a['result']['rows'][-1]['research_plan']['entry_high']=105
        self.assertNotEqual(changed['request_id'],prepare(a)['requests'][0]['request_id'])

    def test_missing_data_and_future_or_unsafe_bands(self):
        a=self.fixture()
        self.assertEqual(prepare(a|{'state':'HOLD_RESEARCH_INPUT','reason':'MISSING'})['requests'],[])
        plan=a['result']['rows'][-1]['research_plan']
        for changes in ({'entry_high':106},{'band_computed_asof':'20261204'},
                        {'setup_first_usable_on':'20261204'}):
            initial=dict(plan)
            plan.update(changes)
            with self.assertRaisesRegex(ValueError,'REVIEW_BAND'):
                prepare(a)
            plan.update(initial)
