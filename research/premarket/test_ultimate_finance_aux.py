import unittest
from ultimate_finance_aux import COMMON_PEER_BASIS,finance_points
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
                      price=100,division='CFS',universe_sha256='2'*64,positive_ttm_eps=eps,positive_book_per_share=book)
def pack(subject,peers):
    return subject|dict(peer_basis=COMMON_PEER_BASIS,peers=peers)
VAL=pack(peer(99),[peer(i) for i in range(5)]+[peer(99)])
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
        l=finance_points({},None,asof=D,verified_inputs={'valuation':pack(peer(99,eps=0),VAL['peers'][:5]+[peer(99,eps=0)])})
        self.assertEqual((l['states']['per'],l['weight']),('N/A',0.5))
        b=finance_points({},None,asof=D,verified_inputs={'valuation':VAL|{'equity':-1}})
        self.assertEqual((b['states']['pbr'],b['weight']),('N/A',0))
    def test_sector_peers_require_5_dated_unique_pit_comparables(self):
        r=finance_points({},None,asof=D,verified_inputs={'valuation':VAL})
        self.assertEqual((r['weight'],r['points']),(1,0.5))
        stale=VAL|{'peers':VAL['peers'][:4]+[peer(5)|{'asof':'20261210'},peer(99)]}
        r=finance_points({},None,asof=D,verified_inputs={'valuation':stale})
        self.assertEqual((r['weight'],r['states']['per']),(0,'UNVERIFIED'))
    def test_common_sector_rank_moves_only_for_same_verified_coverage(self):
        a,b=peer(1,eps=2,book=8),peer(2,eps=0.5,book=2)
        peers=[a,b]+[peer(i) for i in range(3,7)]
        rows=[dict(code=r['code'],close=r['price'],asof=D) for r in (a,b)]
        native={a['code']:{'score':1},b['code']:{'score':2}}
        scan={a['code']:{'metrics':{'rs':.099}},b['code']:{'metrics':{'rs':.1}}}
        evidence={a['code']:{'valuation':pack(a,peers)},
                  b['code']:{'valuation':pack(b,list(reversed(peers)))}}
        r=compare(rows,native,scan,{},finance_evidence=evidence)
        self.assertEqual(len(r['groups']),1)
        self.assertEqual(r['finance_rank_changes'],2)
        first,second=r['groups'][0]['rows']
        self.assertEqual((first['code'],first['shadow_rank_same_group'],first['without_finance_rank_same_group']),
                         (a['code'],1,2))
        self.assertEqual((second['code'],second['shadow_rank_same_group'],second['without_finance_rank_same_group']),
                         (b['code'],2,1))
        self.assertEqual(first['finance']['benchmarks'],second['finance']['benchmarks'])
        self.assertFalse(r['used_to_select_candidates'])

    def test_nonidentical_benchmark_and_source_do_not_create_same_group(self):
        a,b=peer(1),peer(2)
        peers=[a,b]+[peer(i) for i in range(3,7)]
        rows=[dict(code=r['code'],close=r['price'],asof=D) for r in (a,b)]
        bare={r['code']:{'score':1,'metrics':{'rs':.1}} for r in (a,b)}
        evidence={a['code']:{'valuation':pack(a,peers)},
                  b['code']:{'valuation':pack(b,peers[:-1]+[peer(8)])}}
        r=compare(rows,bare,bare,{},finance_evidence=evidence)
        self.assertEqual([g['members'] for g in r['groups']],[1,1])
        self.assertEqual(r['finance_rank_changes'],0)

    def test_subject_and_accounting_scope_must_match(self):
        for invalid in (VAL|{'source_sha256':'3'*64}, VAL|{'division':'OFS'},
                        VAL|{'peers':VAL['peers']+[peer(0,eps=0)]}):
            r=finance_points({},None,asof=D,verified_inputs={'valuation':invalid})
            self.assertNotEqual(r['states']['per'],'OBSERVED')
        # Duplicates which agree exactly do not inflate the sample size.
        repeated=VAL|{'peers':[peer(99)]+[peer(1)]*8}
        self.assertEqual(finance_points({},None,asof=D,verified_inputs={'valuation':repeated})['weight'],0)

    def test_shadow_groups_split_three_vs_three_and_half(self):
        rows=[dict(code='000001',asof=D,growth=Q),dict(code='000002',asof=D,growth=Q)]
        native={r['code']:{'score':90} for r in rows}
        scan={r['code']:{'metrics':{'rs':.1}} for r in rows}
        res=compare(rows,native,scan,{},finance_evidence={'000001':{'capital':CAP}})
        self.assertEqual(sorted(g['denominator'] for g in res['groups']),[23,23.5])
        self.assertTrue(all(g['rows'][0]['shadow_rank_same_group'] is None for g in res['groups']))
        self.assertFalse(res['used_to_select_candidates'])
