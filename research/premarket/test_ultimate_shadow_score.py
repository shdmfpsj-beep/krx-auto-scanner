import unittest
from ultimate_shadow_score import score, compare, reweight

class RubricTests(unittest.TestCase):
    def test_missing_data_does_not_score_or_renormalize(self):
        s=score({}, {'rvol':1.5,'value20':2e9,'rs':.10},False)
        self.assertEqual((s['observed_weight'],s['observed_points']),(20,20))
        self.assertIsNone(s['components']['sector'])
        self.assertIsNone(s['components']['growth'])

    def test_stop_and_turnaround(self):
        r={'band':[96,100],'stop':95,'r1':110,'close':98,'price_state':'ENTRY_READY',
           'growth':{'state':'TURNAROUND_REPORTED','basis':'VERIFIED_STANDALONE_QUARTER_YOY',
                     'fiscal_year':'2026','period':'11014','division':'CFS','sales_yoy_pct':30,'operating_profit_krw':100,
                     'op_yoy_pct':None,'margin_pct':20,'margin_yoy_pp':5}}
        s=score(r,{},True)
        self.assertEqual((s['components']['structure'],s['components']['growth'],s['components']['sector']),(30,25,20))
        self.assertIsNone(score(r|{'stop':94},{},True)['components']['structure'])

    def test_comparison_separates_evidence_groups_and_cannot_choose(self):
        rows=[{'code':'a'},{'code':'b'}]; original={'a':{'score':7},'b':{'score':5}}
        scan={k:{'metrics':{'rvol':1,'value20':1e9,'rs':.1}} for k in original}
        report=compare(rows,original,scan,{'a':True})
        self.assertEqual(sorted(x['denominator'] for x in report['groups']),[45,60])
        self.assertFalse(report['used_to_select_candidates'])
        self.assertTrue(all(group['rows'][0]['shadow_rank_same_group'] is None for group in report['groups']))

    def test_growth_and_sector_do_not_treat_missing_as_zero_or_thematic_as_true(self):
        q=dict(basis='VERIFIED_STANDALONE_QUARTER_YOY',fiscal_year='2026',period='11014',division='CFS',
               state='PROFITABLE_MIXED',sales_yoy_pct=15,operating_profit_krw=100,
               op_yoy_pct=None,margin_pct=12,margin_yoy_pp=3)
        self.assertIsNone(score({'growth':q},{},'BUSINESS_RELATED')['components']['sector'])
        self.assertIsNone(score({'growth':q},{},True)['components']['growth'])
        self.assertIsNone(score({'growth':q|{'basis':'YTD','op_yoy_pct':15}},{},False)['components']['growth'])

    def test_growth_comparison_separates_period_and_statement_scope(self):
        q=dict(basis='VERIFIED_STANDALONE_QUARTER_YOY',fiscal_year='2026',period='11014',division='CFS',
               state='PROFITABLE_MIXED',sales_yoy_pct=15,operating_profit_krw=100,
               op_yoy_pct=15,margin_pct=12,margin_yoy_pp=3)
        rows=[{'code':c,'growth':q|delta} for c,delta in
              [('a',{}),('b',{'period':'11012'}),('c',{'division':'OFS'}),('d',{})]]
        report=compare(rows,{r['code']:{'score':10} for r in rows},{r['code']:{} for r in rows},{})
        self.assertEqual(sorted(g['members'] for g in report['groups']),[1,1,2])
        self.assertEqual(len({g['growth_basis'] for g in report['groups']}),3)
        tied=next(g for g in report['groups'] if g['members']==2)
        self.assertEqual([r['shadow_rank_same_group'] for r in tied['rows']],[1,1])

    def test_new_weights_reuse_identical_fractions_and_never_complete_missing_score(self):
        row={'components':{'structure':35,'turnover':15,'relative_strength':5,'sector':None,'growth':None}}
        r=reweight(row)
        self.assertEqual((r['observed_points'],r['observed_weight'],r['full_score']),(80,80,None))
        full=reweight({'components':row['components']|{'sector':20,'growth':25}})
        self.assertEqual(full['full_score'],100)
        with self.assertRaisesRegex(ValueError,'INVALID_COMPARE_COMPONENT_VALUE'):
            reweight({'components':row['components']|{'growth':float('nan')}})

if __name__=='__main__':
    unittest.main()
