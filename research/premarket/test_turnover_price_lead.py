from fractions import Fraction
import unittest
from scanner import Bar
from turnover_price_lead import average,signal

class TradedPrice(unittest.TestCase):
    def test_exact_average_consistent_with_ohlc(self):
        b=Bar(100,105,96,102,100,0)
        self.assertEqual(average({'ACC_TRDVOL':'1,000','ACC_TRDVAL':'100,500'},b),Fraction(201,2))
        for r in ({'ACC_TRDVAL':1}, {'ACC_TRDVOL':0,'ACC_TRDVAL':1},
                  {'ACC_TRDVOL':10,'ACC_TRDVAL':1200}):
            self.assertIsNone(average(r,b))

    def sample(self):
        days=list(map(str,range(24)))
        b={(d,'x'):Bar(100,104,97,101,1000,0) for d in days}
        b[days[-1],'x']=Bar(101,105,99,103,1000,100*(103/101-1))
        traded={(d,'x'):Fraction(p) for d,p in zip(days[-4:-1],(99,100,101))}
        values=dict.fromkeys(days,3_000_000_000)
        values[days[-2]]=4_000_000_000
        return days,b,traded,values

    def test_cutoff_not_current_average(self):
        d,b,v,a=self.sample()
        before=signal(d,b,v,'x',a)
        self.assertEqual(before[0],'LEAD_OBSERVATION')
        self.assertFalse(before[1]['net_flow_inferred'])
        v[d[-1],'x']=Fraction(200)
        self.assertEqual(signal(d,b,v,'x',a),before)

    def test_no_inconsistent_or_corp_adjusted_comparison(self):
        d,b,v,a=self.sample()
        del v[d[-2],'x']
        self.assertEqual(signal(d,b,v,'x',a)[0],'NO_VALID_PAIRED_QUANTITY')
        b[d[-1],'x']=Bar(101,105,99,103,2000,100*(103/101-1))
        self.assertEqual(signal(d,b,v,'x',a)[0],'PRICE_HISTORY_INCOMPARABLE')


class Integration(unittest.TestCase):
    def test_source_join_refuses_turnover_mismatch_and_ignores_asof(self):
        from turnover_price_lead import observed_averages
        from zipfile import ZipFile
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        days=['20261127','20261130','20261201','20261202']
        key=('20261201','000001')
        raw=dict(ISU_CD=key[1],BAS_DD=key[0],MKT_NM='KOSPI',TDD_OPNPRC=100,
                 TDD_HGPRC=105,TDD_LWPRC=98,TDD_CLSPRC=101,LIST_SHRS=1000,
                 FLUC_RT=0,ACC_TRDVAL=10050,ACC_TRDVOL=100)
        bars={key:Bar(100,105,98,101,1000,0)}
        with TemporaryDirectory() as temp:
            p=Path(temp)/'native.zip'
            with ZipFile(p,'w') as z:
                z.writestr('krx_source/stk_bydd_trd_'+key[0]+'.json',json.dumps({'OutBlock_1':[raw]}))
                z.writestr('krx_source/stk_bydd_trd_'+days[-1]+'.json','not parsed')
            source={(key[0],'KOSPI',key[1]):10051}
            self.assertEqual(observed_averages(p,days,bars,source),({}, {'OPTIONAL_PRICE_SOURCE_MISMATCH':1}))
            source[(key[0],'KOSPI',key[1])]=10050
            self.assertEqual(observed_averages(p,days,bars,source)[0][key],Fraction(201,2))

    def test_route_does_not_override_native_veto_or_out_of_band(self):
        from unittest.mock import patch
        from combined_discovery import lead_fixed_band, paid_candidate, finish_band
        from pivot_timing_audit import audit_band
        from turnover_price_lead import selection_evidence
        a={'flag':'NO_PICKUP_BY_RESEARCH_RULE','data':'OBSERVED','market_share_5d_vs_prior20_multiple':1.0}
        relative={'relative_to_median_5d_pp':2.0}
        r={'code':'000001'}
        ok={'net_flow_inferred':False}
        with patch('turnover_price_lead.signal',return_value=('LEAD_OBSERVATION',ok)):
            for hard in ('NATIVE_20_SESSION_DUPLICATE','BIO_EXCLUDED_OR_UNKNOWN','ALREADY_IN_NATIVE_PIPELINE',
                         'NATIVE_HEAT_OR_UNKNOWN','OTHER_NATIVE_SCOPE_NOT_MET'):
                self.assertIsNone(selection_evidence(r,[],{},{},{},relative,a,hard))
            self.assertEqual(selection_evidence(r,[],{},{},{},relative,a,
                             'NATIVE_20_SESSION_RELATIVE_STRENGTH'),ok)
        good=finish_band(audit_band(101,104,100),120,103,'test','20261203')
        wait=finish_band(audit_band(101,104,100),120,105,'test','20261203')
        with patch('combined_discovery.assess_geometry',return_value=wait):
            self.assertIsNone(lead_fixed_band(r,[],{},105))
        with patch('combined_discovery.assess_geometry',return_value=good):
            self.assertIsNone(lead_fixed_band(r|{'reasons':['SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER']},[],{},103))
            self.assertEqual(lead_fixed_band(r,[],{},103),good)
            self.assertEqual(paid_candidate(r['code'],good,relative,a,ok)['finance_state'],
                             'NOT_ADJUDICATED_IN_NATIVE_POOL')

    def test_verified_entry_package_only_reports_earlier_signal(self):
        from test_ultimate_trial import DATE, UltimateTrialTest
        from turnover_price_lead import ROUTE
        from ultimate_trial import package
        h=UltimateTrialTest().fixture()
        r=h['result']['rows'][1]
        r['route']=ROUTE
        x=dict(first='20261127',last='20261201',asof=DATE,paid_price_gain_pct=1.2999,
               net_flow_inferred=False)
        r['paid_price_lead_evidence']=x
        out=package(h)['research_entry_plans'][0]
        self.assertEqual(out['traded_price_lead']['paid_price_change_pct'],1.3)
        self.assertEqual(out['outside_band'],'PASS')
        self.assertFalse(out['trade_approved'])
        x['last']=DATE
        with self.assertRaisesRegex(ValueError,'INVALID_PAID_PRICE_EVIDENCE_TIMING'):
            package(h)

if __name__=='__main__':
    unittest.main()
