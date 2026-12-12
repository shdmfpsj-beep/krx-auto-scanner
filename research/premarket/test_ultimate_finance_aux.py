import unittest
from ultimate_finance_aux import finance_points
from ultimate_shadow_score import compare,growth_basis,score,with_finance

D='20261211'
STAMP=dict(verified=True,pit_verified=True,asof=D,source_sha256='1'*64)
Q=dict(fiscal_year='2026',period='11014',division='CFS',
       basis='VERIFIED_STANDALONE_QUARTER_YOY',sales_yoy_pct=20,
       operating_profit_krw=100,margin_pct=7,margin_yoy_pp=4,
       state='TURNAROUND_REPORTED')
CAP=STAMP|dict(accounting_basis='ANNUAL_AVG_TOTAL_EQUITY_CFS',fiscal_year='2025',
               net_income_total=12,average_equity_total=100)
def peer(n,eps=1,book=4):
    return STAMP|dict(code=str(n).zfill(6),sector='s1',equity=200,
                      price=100,positive_ttm_eps=eps,positive_book_per_share=book)
VAL=peer(99)|dict(peer_basis='POINT_IN_TIME_SECTOR_TRAILING_4Q',peers=[peer(i) for i in range(5)])
class FinancialAuxTests(unittest.TestCase):
    def test_incomplete_quarters_never_score_ytd(self):
        r=finance_points(Q,None,asof=D)
        self.assertEqual((r['weight'],r['states']['growth']),(0,'UNVERIFIED'))
        self.assertFalse(r['used_as_filter'])
    def test_verified_turnaround_and_scope(self):
        r=finance_points(Q,growth_basis(Q),asof=D)
        self.assertEqual((r['weight'],r['points']),(3,3))
    def test_receipt_reconstructed_roe_does_not_receive_points(self):
        r=finance_points({},None,asof=D,verified_inputs={'capital':CAP|{'pit_verified':False}})
        self.assertEqual((r['weight'],r['states']['roe'],r['capital_values_pct']['roe']),
                         (0,'RETROSPECTIVE_ONLY',12.0))
    def test_positive_equity_only_roe(self):
        valid=finance_points({},None,asof=D,verified_inputs={'capital':CAP})
        self.assertEqual((valid['weight'],valid['components']['roe']),(0.5,0.4))
        bad=finance_points({},None,asof=D,verified_inputs={'capital':CAP|{'average_equity_total':-5}})
        self.assertEqual((bad['weight'],bad['states']['roe']),(0,'N/A'))
    def test_loss_pe_and_negative_equity_pb_not_scored(self):
        l=finance_points({},None,asof=D,verified_inputs={'valuation':VAL|{'positive_ttm_eps':0}})
        self.assertEqual((l['states']['per'],l['weight']),('N/A',0.5))
        b=finance_points({},None,asof=D,verified_inputs={'valuation':VAL|{'equity':-1}})
        self.assertEqual((b['states']['pbr'],b['weight']),('N/A',0))
    def test_sector_peers_require_5_dated_unique_pit_comparables(self):
        r=finance_points({},None,asof=D,verified_inputs={'valuation':VAL})
        self.assertEqual((r['weight'],r['points']),(1,0.5))
        stale=VAL|{'peers':VAL['peers'][:4]+[peer(5)|{'asof':'20261210'}]}
        r=finance_points({},None,asof=D,verified_inputs={'valuation':stale})
        self.assertEqual((r['weight'],r['states']['per']),(0,'UNVERIFIED'))
    def test_shadow_groups_split_three_vs_three_and_half(self):
        rows=[dict(code='000001',asof=D,growth=Q),dict(code='000002',asof=D,growth=Q)]
        native={r['code']:{'score':90} for r in rows}
        scan={r['code']:{'metrics':{'rs':.1}} for r in rows}
        res=compare(rows,native,scan,{},finance_evidence={'000001':{'capital':CAP}})
        self.assertEqual(sorted(g['denominator'] for g in res['groups']),[23,23.5])
        self.assertTrue(all(g['rows'][0]['shadow_rank_same_group'] is None for g in res['groups']))
        self.assertFalse(res['used_to_select_candidates'])
