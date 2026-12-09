import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import json

from reality_delivery_gate import make_receipt, validate, verify_followup_context, verify_issuer_context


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

    def test_traced_status_must_match_mobile_and_scan(self):
        x=report()|{'market_scanned':1,'candidate_disposition':[
            {'code':'000001','bucket':'REJECTED','reasons':['NO_ELIGIBLE_INDEPENDENT_PLAN'],
             'trade_approved':False}]}
        self.assertEqual(validate(x,'20261207','a'*64)['top'],0)
        with self.assertRaisesRegex(ValueError,'CANDIDATE_DISPOSITION_TOTAL_MISMATCH'):
            validate(x|{'market_scanned':2},'20261207','a'*64)
        x['candidate_disposition'][0]['reasons']=[]
        with self.assertRaisesRegex(ValueError,'INVALID_CANDIDATE_DISPOSITION'):
            validate(x,'20261207','a'*64)

    def test_reject_duplicate_and_fill_claim(self):
        x=report()
        r={'code':'000001','trade_approved':False}
        with self.assertRaises(ValueError):
            validate(x|{'review':[r],'watch':[r]},'20261207','a'*64)
        with self.assertRaises(ValueError):
            validate(x|{'followup':{'rows':[{'fill':13500}]}},'20261207','a'*64)

    @patch('reality_delivery_gate.verify_native_evidence')
    def test_receipt_rejects_pre_intake_completion_even_when_archive_is_pinned(self, verify):
        x=report()
        verify.return_value={k:False for k in ('regular_session_certified','corporate_actions_certified')}
        with TemporaryDirectory() as tmp:
            native, report_path, mobile_path=[Path(tmp)/n for n in ('input.zip','report.json','mobile.html')]
            report_path.write_text(json.dumps(x),encoding='utf-8')
            with patch('reality_delivery_gate.mobile',return_value='test'):
                mobile_path.write_text('test',encoding='utf-8')
                with ZipFile(native,'w') as z:
                    z.writestr('krx_source_manifest.json', json.dumps({'session_dates':['20261101']*20+['20261207']}))
                    z.writestr('receipt.json', json.dumps({'session_policy':{'asof':'20261207','entry_session':'20261208'},
                                                        'entry_valid_until':'2026-12-08T15:30:00+09:00'}))
                for completed in ('2026-12-07T22:59:59+00:00','2026-12-08T06:30:00+00:00'):
                    with self.assertRaisesRegex(ValueError,'WRONG_SESSION_OR_PRE_0800_RECEIPT'):
                        make_receipt(native,'a'*64,'20261207',report_path,mobile_path,'b'*40,
                                     '47943311374','16117170232',completed)
        verify.assert_called()

    @patch('reality_delivery_gate.attach_pump_business')
    def test_product_sales_claim_requires_matching_pinned_disclosure(self, attach):
        x = report()
        context = {'251970': {'product_sales_krw': 329_694_000_000}}
        key = 'issuer_product_sales_context'
        self.assertFalse(verify_issuer_context(x))
        with self.assertRaisesRegex(ValueError,'REQUIRES_DART'):
            verify_issuer_context(x | {key: context})
        attach.return_value = x | {key: context}
        self.assertTrue(verify_issuer_context(x | {key: context}, ('filing','products')))
        attach.assert_called_once_with(x,'filing','products')
        with self.assertRaisesRegex(ValueError,'DOES_NOT_MATCH_DART'):
            verify_issuer_context(x | {key: {'251970': {'market_leadership': True}}}, ('filing','products'))


    def test_nonwaiting_followup_requires_its_own_archive_even_if_no_rows(self):
        x = report()
        done = {'state':'READ_ONLY_PRICE_OBSERVATIONS_NOT_FILLS','rows':[]}
        self.assertIsNone(verify_followup_context(x,None,{},{}))
        with self.assertRaisesRegex(ValueError,'REQUIRES_PINNED_NEXT_ARCHIVE'):
            verify_followup_context(x|{'followup':done},None,{},{})

    @patch('reality_delivery_gate.followup')
    @patch('reality_delivery_gate.quote_snapshot',return_value={})
    @patch('reality_delivery_gate.read',return_value={'candidates':[]})
    def test_followup_rebuilt_from_source_and_changed_observation_rejected(self, read, quotes, run_followup):
        x = report()
        day = {'entry_session':'20261208'}
        z = object()
        spec = ('next.zip','b'*64,'2026-12-08T23:30:36+00:00','48184276951','16229652843')
        internal = {'state':'READ_ONLY_PRICE_OBSERVATIONS_NOT_FILLS',
                    'rows':[{'state':'BAND_NOT_REACHED_PASS','ohlc':(100,110,90,105),'fill':None}]}
        observed = json.loads(json.dumps(internal))
        run_followup.return_value = internal
        receipt = verify_followup_context(x|{'followup':observed},z,day,{},spec)
        self.assertEqual(receipt['observations'],1)
        self.assertFalse(receipt['fills_verified'])
        run_followup.assert_called_once_with(spec[:3],'20261207',day,[],{},{})
        with self.assertRaisesRegex(ValueError,'DOES_NOT_MATCH_NEXT_ARCHIVE'):
            verify_followup_context(x|{'followup':observed|{'rows':[]}},z,day,{},spec)
        with self.assertRaisesRegex(ValueError,'SOURCE_IDENTIFIERS_INVALID'):
            verify_followup_context(x,z,day,{},(spec[0],'a'*64,*spec[2:]))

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
