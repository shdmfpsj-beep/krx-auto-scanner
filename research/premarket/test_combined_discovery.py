from datetime import date,timedelta
from unittest import TestCase

from combined_discovery import component, finish_band, higher_low_band, route_recovery, safe_pivot
from pivot_timing_audit import audit_band
from scanner import Bar


class CombinedDiscoveryTests(TestCase):
    def test_attention_confirmed_by_distinct_price_strength(self):
        att={'data':'OBSERVED','flag':'OBSERVED_ATTENTION_PICKUP','prior20_median_daily_turnover_krw':2_400_000_000}
        st={'positive_and_top_quartile':True}
        self.assertEqual(component(att,st,None),'MARKET_SHARE_PICKUP_AND_PRICE_STRENGTH')
        self.assertIsNone(component(att,None,None))
        self.assertIsNone(component(att,st,{'stage':'ADVANCE_ALREADY_EXTENDED'}))
        self.assertIsNone(component(att|{'flag':'PRICE_ALREADY_EXPANDED'},st,
                                    {'stage':'EARLY_TURNOVER_AFTER_COMPRESSION'}))
        lead={'stage':'EARLY_TURNOVER_AFTER_COMPRESSION','setup_observed':'20261201',
              'turnover_observed':'20261202','known_asof':'20261202'}
        quiet=att|{'flag':'NO_PICKUP_BY_RESEARCH_RULE'}
        self.assertIsNone(component(quiet,st,lead))
        self.assertIsNone(component(quiet,st,lead|{'stage':'WAITING_FOR_PRICE_CONFIRMATION',
                                                  'known_asof':'20261203'}))
        confirmed=lead|{'stage':'PRICE_FOLLOWTHROUGH_OBSERVED',
                        'followthrough_observed':'20261203','known_asof':'20261203'}
        self.assertEqual(component(quiet,st,confirmed),'SEQUENCED_TURNOVER_AND_PRICE_STRENGTH')
        self.assertIsNone(component(quiet,st,confirmed|{'followthrough_observed':'20261202'}))
        self.assertIsNone(component(quiet,st,confirmed|{'followthrough_observed':'20261204'}))
        self.assertEqual(component(att,st,lead),'MARKET_SHARE_PICKUP_AND_PRICE_STRENGTH')

    def test_band_does_not_chase_and_does_not_round_into_five_percent(self):
        self.assertIsNone(finish_band(audit_band(101,107,100),120,105,'test','20261203'))
        b=audit_band(101,104,100)
        self.assertIsNone(finish_band(b,120,107,'test','20261203'))
        self.assertIsNone(finish_band(b,120,100,'test','20261203'))
        self.assertIsNone(finish_band(b,104,103,'test','20261203'))
        self.assertEqual(finish_band(b,120,106,'test','20261203')['entry_state'],
                         'WAIT_FOR_PULLBACK_INTO_BAND_OR_PASS')

    def fixture(self):
        days=[(date(2026,11,1)+timedelta(days=i)).strftime('%Y%m%d') for i in range(12)]
        def pivot(kind,id,i,k,u,value):
            return {'id':id,'kind':kind,'center':i,'confirmed':k,'available_from':u,
                    'occurred_date':days[i],'confirmed_date':days[k],
                    'usable_date':days[u] if u<len(days) else None,'price':value}
        code='123456'
        p=[pivot('L','old',2,4,5,95),pivot('H','res',3,5,6,117),pivot('L','new',7,9,10,100)]
        bars={}
        for i,d in enumerate(days):
            bars[d,code]=Bar(103,117 if i==3 else 105,{2:95,7:100}.get(i,102),103,1000,0)
        r={'code':code,'structure':{'latest':{'direction':'UPTREND','protected_low_active':True,
                          'protected_low':95},'pivots':p},'confirmed_support_candidates':[
                          {'active':True,'known':9,'source_ids':['new'],'low':98,'high':104}]}
        return r, days, bars

    def test_new_research_band_uses_only_higher_low_and_observed_quotes(self):
        r,days,bars=self.fixture()
        band=higher_low_band(r,days,bars,103)
        self.assertEqual((band['entry_low'],band['entry_high'],band['structural_stop'],
                          band['resistance_reference']),(102,103,100,117))
        self.assertEqual(band['band_basis'],'NEW_CONFIRMED_HIGHER_LOW_GEOMETRY')
        self.assertEqual(band['setup_first_usable_on'],days[10])
        self.assertEqual(band['band_computed_asof'],days[-1])

    def test_conflicting_or_future_evidence_refused(self):
        r,days,bars=self.fixture()
        r['reasons']=['SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER']
        self.assertIsNone(higher_low_band(r,days,bars,103))
        r.pop('reasons')
        r['structure']['pivots'][-1]['usable_date']=None
        self.assertIsNone(higher_low_band(r,days,bars,103))
        p=r['structure']['pivots'][0]|{'kind':'L','price':96}
        self.assertIsNone(safe_pivot(p,'L',days,r['code'],bars))

    def test_liquid_peer_share_requires_retest_after_first_observed_close(self):
        days=['20261201','20261202','20261203','20261204']
        recovery={'support_retested_asof':'20261203','first_two_close_recovery_asof':'20261204'}
        code='123456'
        closes=[104,100,102,104]
        bars={(day,code):Bar(c,c+2,c-1,c,1000,round(100*(c/closes[i-1]-1),2) if i else 0)
              for i,(day,c) in enumerate(zip(days,closes))}
        band={'entry_low':101,'entry_high':104,'structural_stop':99,
              'setup_first_usable_on':'20261202'}
        def check(sessions):
            return route_recovery(days,bars,code,band,None,
                                  {'unusual_share_sessions':sessions})
        self.assertIsNone(check(['20261203','20261204']))
        self.assertIsNone(check(['20261204','20261202']))
        self.assertIsNone(check(['20261202','20261202','20261204']))
        self.assertIsNone(check(['20261202','20261205']))
        self.assertEqual(check(['20261202','20261204']),
                         recovery|{'first_unusual_turnover_session':'20261202'})
        self.assertEqual(route_recovery(days,bars,code,band,None),recovery)
