import copy
import unittest
from ultimate_trial import package
from ultimate_reality import build_buckets,eligible_independent_entries
import test_ultimate_trial as demo

class FullHandoffTests(unittest.TestCase):
    def fixture(self):
        h=demo.UltimateTrialTest().fixture(); r=h['result']; template=r['rows'][1]
        cohort=[copy.deepcopy(template)|{'code':f'{i:06d}'} for i in range(2,8)]
        r['rows']=[r['rows'][0],*cohort[:5]]
        r['research_full_cohort']=cohort
        r['research_shortlist_size']=h['research_shortlist_size']=6
        return h

    def test_sixth_survives_evaluation_after_first_five_fail_common_gates(self):
        h=self.fixture()
        self.assertEqual(len(package(h)['research_entry_plans']),5)
        out=package(h,full=True)
        self.assertEqual(len(out['comparison']['research_review_only']),5)
        self.assertEqual(len(out['local_issuer_evidence_queue']),6)
        self.assertEqual(len({r['request_id'] for r in out['local_issuer_evidence_queue']}),6)
        raw={f'{i:06d}':('KOSPI',103) for i in range(2,8)}
        scan={c:dict(pharmaceutical_biotech_excluded=False,overheated=c!='000007',
                                  metrics={'atr14':2},name=c) for c in raw}
        rows=list(eligible_independent_entries(out['research_entry_plans'],{'000001'},set(),set(),raw,scan,demo.DATE))
        self.assertEqual([r['code'] for r in rows],['000007'])
        top,watch,review=build_buckets(dict(research_top5=[],pending_core_review=[]),rows,True)
        self.assertEqual((top,watch),([],[]))
        self.assertEqual(review[0]['code'],'000007')
        self.assertIn('INDEPENDENT_ISSUER_FINANCIAL_DOSSIER_MISSING',review[0]['reasons'])
        self.assertFalse(review[0]['trade_approved'])

    def test_opaque_plan_flags_not_accepted_as_financial_proof(self):
        h=self.fixture()
        sixth=h['result']['research_full_cohort'][-1]
        sixth['core_state']='CORE_PASS'
        row=package(h,full=True)['research_entry_plans'][-1]
        self.assertEqual(row['finance'],'PENDING_INDEPENDENT_ISSUER_REVIEW')
        self.assertFalse(row['trade_approved'])

    def test_contract_fails_closed_on_truncated_reordered_duplicate_full_cohort(self):
        for defect in ('short','reordered','duplicate'):
            h=self.fixture(); r=h['result']; rows=r['research_full_cohort']
            if defect=='short': rows.pop()
            elif defect=='reordered': rows[0],rows[1]=rows[1],rows[0]
            else: rows[-1]['code']=rows[0]['code']
            with self.assertRaisesRegex(ValueError,'INDEPENDENT_REVIEW_COHORT'):
                package(h,full=True)

    def test_sixth_overrisk_does_not_enter_even_when_preview_valid(self):
        h=self.fixture(); h['result']['research_full_cohort'][-1]['research_plan']['entry_high']=106
        self.assertEqual(len(package(h)['research_entry_plans']),5)
        with self.assertRaisesRegex(ValueError,'REVIEW_BAND_DOES_NOT_MATCH_ASOF_OR_RISK_LIMIT'):
            package(h,full=True)
