import unittest
from work_comparable_evidence import attach,diagnostic_groups,watch_followup

def row(code, axes, state='WATCH', **more):
    return dict(code=code,ultimate=state,trade_approved=False,
                price_score_diagnostic={'components':axes,'observed_points':1000},**more)

class ComparableEvidenceTests(unittest.TestCase):
    def test_can_slim_sepa_vcp_never_count(self):
        r=diagnostic_groups([row('000001',{'structure':9,'turnover':5,'CAN_SLIM':20,'SEPA':20,'VCP':20,'growth':25,'sector':20}),
                               row('000002',{'structure':8,'turnover':5})])
        self.assertEqual(r[0]['denominator'],50)
        self.assertEqual([x['diagnostic_points'] for x in r[0]['rows']],[14,13])
    def test_ranks_never_compare_evidence_or_class(self):
        rows=[row('000001',{'structure':9,'turnover':5}),
              row('000002',{'structure':8,'relative_strength':5}),
              row('000003',{'structure':11,'turnover':5},state='REVIEW'),
              row('000004',{'structure':12,'turnover':5},state='DUPLICATE_EXCLUDED')]
        self.assertEqual(diagnostic_groups(rows),[])
    def test_equal_scores_tie(self):
        r=diagnostic_groups([row('000002',{'structure':9}),row('000001',{'structure':9})])
        self.assertEqual([(x['code'],x['diagnostic_rank']) for x in r[0]['rows']],[('000001',1),('000002',1)])
    def test_unsafe_band_not_reused(self):
        a=watch_followup(row('000001',{},entry=[90,100],stop=94))
        self.assertIn('WAIT_FOR_NEW_CONFIRMED_SUPPORT',a['conditions'])
        self.assertFalse(a['prior_band_reusable'])
    def test_independent_watch_requires_new_intersection(self):
        a=watch_followup(row('000001',{}),independent=True)
        self.assertIn('CONFIRM_INDEPENDENT_SIGNAL_INTERSECTION',a['conditions'])
        self.assertIn('INDEPENDENT_FINANCE_REQUIRED',a['conditions'])
        self.assertFalse(a['trade_approved'])
    def test_attach_refuses_approved_or_duplicate_member(self):
        r=dict(rows=[row('000001',{})],independent_watch_rows=[row('000001',{})],
               trade_approved=False,production_applied=False,top_a=0,top_b=0,
               status='RESEARCH_HOLD_DATA_INCOMPLETE')
        with self.assertRaises(ValueError):attach(r)
        with self.assertRaises(ValueError):attach(r|{'trade_approved':True})
if __name__=='__main__':unittest.main()
