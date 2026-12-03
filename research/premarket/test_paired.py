import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from paired import COHORTS, paired
from preserve_baseline import preserve
from scanner import baseline_by_date


class PairedTest(unittest.TestCase):
    def setUp(self):
        self.days=['20261201','20261202']
        self.row={'day':self.days[0],'code':'123456','cohort':COHORTS[0],'window':1,
                  'full_followup':True,'state':'MODELED_EXIT','net_pct':5}

    def test_cash_day_retains_zero_and_missing_day_not_inferred(self):
        not_matched=self.row|{'day':self.days[1],'net_pct':50}
        r=paired(self.days[:1],self.days,[self.row,not_matched])
        self.assertEqual(r['matched_dates'],self.days[:1])
        self.assertEqual(r['positive_difference_favors_research_pp']['known_outcomes_only'],1)
        self.assertEqual(r['cohort_state_counts'][COHORTS[1]]['NO_SIGNAL_DAY'],1)
        self.assertFalse(r['live_promotion_enabled'])

    def test_asymmetric_stress_explicit(self):
        unl=self.row|{'code':'222222','state':'AMBIGUOUS_ENTRY_AND_STOP'}
        r=paired(self.days[:1],self.days,[self.row,unl])
        self.assertEqual(r['positive_difference_favors_research_pp']['adverse_to_research_minus10'],-1)
        self.assertIn('NO_EDGE_UNDER_ADVERSE_SENSITIVITY',r['blockers'])

    def test_unmature_or_duplicated_records_reject(self):
        for rows in ([self.row|{'full_followup':False}],[self.row,self.row]):
            with self.assertRaisesRegex(ValueError,'INVALID_MATCHED_PLAN_SET'):
                paired(self.days[:1],self.days,rows)

    def test_preserved_capsule_round_trip_and_excludes_extras(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'original.zip'; q=Path(t)/'capsule.zip'
            common={'asof':self.days[0],'operational_status':'TOP5_READY'}
            row={'code':'123456','name':'fixture','financial_verdict':'PASS','entry_low':9800,
                 'entry_high':10000,'stop_ref':9500,'top5':True,'private_data':'excluded'}
            with ZipFile(p,'w') as z:
                z.writestr('candidate_decisions.json',json.dumps(common|{'candidates':[row]}))
                z.writestr('execution_outcome.json',json.dumps(common|{'selected_count':1,'program_status':'COMPLETED'}))
                z.writestr('some_unrelated_file','excluded')
            source=hashlib.sha256(p.read_bytes()).hexdigest()
            r=preserve(p,source,q)
            md={(self.days[0],'123456'):'KOSPI'}
            expected,_=baseline_by_date([(p,source)],self.days,md)
            actual,prov=baseline_by_date([(q,r['capsule_sha256'])],self.days,md)
            self.assertEqual(actual,expected)
            self.assertEqual(prov[0]['original_sha256'],source)
            with ZipFile(q) as z:
                self.assertNotIn('some_unrelated_file',z.namelist())
                self.assertNotIn(b'private_data',z.read('candidate_decisions.json'))


if __name__=='__main__':
    unittest.main()
