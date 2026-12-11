import unittest
from unittest.mock import patch
from swing_core_finance import research_minimal_risk
from c3_balanced_financials import collect_research_core, notes_required, research_core_financial_risk

def old(pending=(),blocked=()):
    return dict(pending=list(pending),blocked=list(blocked),optional_missing=['interest_expense'],
                status='FAIL' if blocked else 'REVIEW_REQUIRED',trade_approved=False)

class ResearchNoLeaseDetail(unittest.TestCase):
    def test_retired_only_authenticated_rejection_can_clear(self):
        metrics=['interest_bearing_debt_excluding_leases','TWO_ANNUAL_LOSSES_AND_CURRENT_YTD_LOSS']
        r=research_minimal_risk(old(['DEBT_SERVICE_MITIGANTS_REVIEW'],metrics),
            True,'REJECTED_FINANCIAL_RISK',archived_hard_failures=metrics)
        self.assertEqual((r['status'],r['pending']),('CORE_PASS',[]))
        self.assertNotIn('interest_expense',r['optional_missing'])
        self.assertFalse(r['trade_approved'])
    def test_unknown_rejection_reason_stays_pending(self):
        for reasons in (None,[],['UNKNOWN_HARD_RISK']):
            r=research_minimal_risk(old([],['EXISTING_LEVERAGE_CEILING_300PCT']),
                True,'REJECTED_FINANCIAL_RISK',archived_hard_failures=reasons)
            self.assertIn('PRIOR_HARD_RISK_RECONCILIATION_REQUIRED',r['pending'])
    def test_official_risk_and_unknown_are_not_demoted(self):
        r=research_minimal_risk(old(['KRX_RESTRICTION_STATUS_UNVERIFIED','AUDIT_AND_GOING_CONCERN_UNVERIFIED'],
            ['KRX_RESTRICTION','ANNUAL_SEVERE_CAPITAL_IMPAIRMENT','PHARMA_BIO_EXCLUDED']),True,'REVIEW_REQUIRED')
        self.assertEqual(r['status'],'FAIL')
        self.assertEqual(len(r['blocked']),3)
        self.assertEqual(len(r['pending']),2)
    def test_note_retrieval_only_for_unresolved_audit_in_research(self):
        self.assertTrue(notes_required({},dict(state='PASS')))  # Unchanged legacy default.
        self.assertFalse(notes_required({},dict(state='PASS'),research_core_only=True))
        self.assertTrue(notes_required({},dict(state='REVIEW_REQUIRED'),research_core_only=True))
    def test_invalid_balance_not_mistaken_for_interest(self):
        flags=dict(mandatory_missing=['INVALID_NEGATIVE_BALANCE_OR_INTEREST'],hard_failures=[],risk_flags=[])
        self.assertEqual(research_core_financial_risk(flags,dict(interest_expense=-1,cash=-1))['state'],'REVIEW_REQUIRED')
        self.assertEqual(research_core_financial_risk(flags,dict(interest_expense=-1,cash=0))['state'],'PASS')
    def test_research_collector_cannot_emit_production_approval(self):
        sample={'asof':'20261210','researched':[{'financial_decision':'PASS','financial_verdict':'QUALIFIED',
                    'financial_risk_gate_pass':True}], 'excluded':[]}
        with patch('c3_balanced_financials.collect_balanced',return_value=sample) as core:
            result=collect_research_core()
        self.assertTrue(core.call_args.kwargs['_research_core_only'])
        self.assertEqual(result['schema'],'ULTIMATE_RESEARCH_CORE_ISSUER_EVIDENCE_V1')
        self.assertFalse(result['delivery_enabled'])
        self.assertNotIn('researched',result)
        self.assertNotIn('financial_verdict',result['rows'][0])
        self.assertFalse(result['rows'][0]['trade_approved'])

    def test_audit_only_does_not_download_or_parse_debt_sources(self):
        from io import BytesIO
        from pathlib import Path
        from types import SimpleNamespace
        from zipfile import ZipFile
        from c3_dart_normalization import enrich_financial_notes
        mem=BytesIO()
        with ZipFile(mem,'w') as z: z.writestr('20260323000620.xml','<document/>')
        class Docs:
            def __init__(self, root): self.events=[]
            def get(self, endpoint, *args):
                if endpoint!='document.xml': raise AssertionError(endpoint)
                self.events.append({'endpoint':endpoint})
                return mem.getvalue()
        cache=SimpleNamespace(root=Path('/tmp'),events=[])
        audit={'state':'REVIEW_REQUIRED'}
        identity={'receipt_no':'20260323000620','division':'CFS','fiscal_year':2025}
        fact={'state':'PASS','opinion':'적정'}
        with patch('c3_balanced_source_probe.DocumentCache',Docs), \
             patch('c3_dart_normalization.original_document',return_value=(object(),None,'receipt.xml')), \
             patch('c3_dart_normalization.audit_note',return_value=fact), \
             patch('c3_dart_normalization.normalize_notes',side_effect=AssertionError('debt parser invoked')):
            r=enrich_financial_notes(cache,'',identity,{}, {},audit,audit_only=True)
        self.assertEqual(r['metrics'],{})
        self.assertEqual(audit['state'],'PASS')
        self.assertEqual(cache.events,[{'endpoint':'document.xml'}])
