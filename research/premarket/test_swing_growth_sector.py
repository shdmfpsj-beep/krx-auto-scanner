from datetime import datetime, timezone
import unittest
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from swing_growth_sector import (
    business_exclusion, classification_coverage, link_sector, market_bundle, mobile, quarter, rank_bonus, sector_pulse,
)
from swing_core_finance import payload_hash

CUTOFF = datetime(2026,12,7,23,tzinfo=timezone.utc)


def snapshot():
    receipt = '20261116000003'
    rows = [dict(account_id=account, sj_div='CIS', currency='KRW', rcept_no=receipt,
                 thstrm_amount=now, frmtrm_q_amount=prior, thstrm_add_amount=ytd, frmtrm_amount=999)
            for account,now,prior,ytd in [('ifrs-full_Revenue', 120,100,340), ('dart_OperatingIncomeLoss', 18,10,34)]]
    payload = {'status':'000', 'list':rows}
    issuer = dict(statement_division='CFS', corp_code='01000001', interim_filing_date='20261116',
                  interim_receipt_no=receipt,
                  decision_basis={'source_validated':True,'interim_sha256':payload_hash(payload)})
    entry = dict(payload=payload, sha256=payload_hash(payload), observed_at='2026-12-07T22:00:00Z',
                 identity={'endpoint':'fnlttSinglAcntAll.json', 'receipt':receipt,
                           'params':{'corp_code':'01000001','fs_div':'CFS','reprt_code':'11014'}})
    return entry, issuer


class GrowthTests(unittest.TestCase):
    def test_quarter_yoy_and_margin_trend_use_consistent_periods(self):
        q = quarter(*snapshot(), '20261207', CUTOFF)
        self.assertAlmostEqual(q['sales_yoy_pct'], 20)
        self.assertAlmostEqual(q['op_yoy_pct'], 80)
        self.assertAlmostEqual(q['margin_yoy_pp'], 5)
        self.assertAlmostEqual(q['margin_vs_previous_quarters_pp'], 100*(18/120-16/220))
        self.assertEqual(q['recurrence'], 'ONE_OFFS_NOT_VERIFIED')
        self.assertEqual(rank_bonus(q,None), 6)

    def test_future_ambiguous_and_modified_payload_fail_closed(self):
        e,r = snapshot()
        e['observed_at'] = '2026-12-07T23:01:00Z'
        self.assertIsNone(quarter(e,r,'20261207',CUTOFF))
        e,r = snapshot()
        e['payload']['list'][0]['thstrm_amount']=800
        self.assertIsNone(quarter(e,r,'20261207',CUTOFF))
        e,r = snapshot()
        e['payload']['list'].append(e['payload']['list'][0]|{'thstrm_amount':500})
        e['sha256'] = r['decision_basis']['interim_sha256'] = payload_hash(e['payload'])
        self.assertIsNone(quarter(e,r,'20261207',CUTOFF))

    def test_turnaround_not_misreported_percentage(self):
        e,r = snapshot()
        e['payload']['list'][1]['frmtrm_q_amount'] = -5
        e['sha256'] = r['decision_basis']['interim_sha256'] = payload_hash(e['payload'])
        q = quarter(e,r,'20261207',CUTOFF)
        self.assertEqual(q['state'],'TURNAROUND_REPORTED')
        self.assertIsNone(q['op_yoy_pct'])

    def test_share_breadth_and_entire_market_required(self):
        days = [f'd{i}' for i in range(10)]
        raw = {d:{str(j):(10 if i<5 or j>=8 else 20, 1 if j<8 else -1) for j in range(24)}
               for i,d in enumerate(days)}
        roster = {d:{str(j):'a' if j<8 else 'b' for j in range(24)} for d in days}
        pulse = sector_pulse(days,raw,roster)
        self.assertTrue(pulse['a']['leading_5_only'])
        self.assertFalse(pulse['a']['leading'])
        self.assertIsNone(pulse['a']['windows']['20'])
        self.assertFalse(pulse['b']['leading'])
        del roster[days[0]]['0']
        with self.assertRaises(ValueError):
            sector_pulse(days,raw,roster)

    def test_multihorizon_share_breadth_and_absolute_turnover_use_fixed_windows(self):
        days = [f'd{i:02d}' for i in range(40)]
        raw = {d:{str(j):(10+i if j<8 else 10, 1 if j<8 else -1)
                  for j in range(24)} for i,d in enumerate(days)}
        roster = {d:{str(j):'a' if j<8 else 'b' for j in range(24)} for d in days}
        result = sector_pulse(days,raw,roster)
        self.assertTrue(result['a']['leading'])
        self.assertEqual(result['a']['coverage'],'COMPLETE_5_10_20')
        self.assertFalse(result['b']['leading'])
        for n in (5,10,20):
            w = result['a']['windows'][str(n)]
            self.assertEqual(w['avg_turnover_krw'] - w['prev_avg_turnover_krw'],8*n)
            self.assertGreater(w['share_change_pp'],0)
            self.assertEqual(w['breadth'],1)
            self.assertGreater(w['rs_median_daily_pp'],0)
        cut = days[-20:]
        shorter = sector_pulse(cut,{d:raw[d] for d in cut},{d:roster[d] for d in cut})
        self.assertTrue(shorter['a']['windows']['10']['leading'])
        self.assertIsNone(shorter['a']['windows']['20'])
        self.assertFalse(shorter['a']['leading'])

    def test_matching_tickers_with_eight_percent_classified_are_not_complete(self):
        days = [f'd{i:02d}' for i in range(40)]
        raw = {d:{str(j):(10+i if j<8 else 10, 1 if j<8 else -1)
                  for j in range(100)} for i,d in enumerate(days)}
        roster = {d:{str(j):'a' if j<8 else None for j in range(100)} for d in days}
        self.assertEqual(classification_coverage(raw[days[0]],roster[days[0]]),
                         dict(classified_tickers=8,total_tickers=100,
                              classified_turnover_krw=80,total_turnover_krw=1000))
        with self.assertRaisesRegex(ValueError,'INCOMPLETE_SECTOR_CLASSIFICATION:d00:8/100'):
            sector_pulse(days,raw,roster)

    def test_bundle_rejects_missing_industry_on_either_market(self):
        days = [f'202611{i:02d}' for i in range(1,11)]
        roster = {d:[{'code':'000001','industry':'a'},{'code':'000002','industry':'b'}] for d in days}
        with TemporaryDirectory() as td:
            p = Path(td) / 'membership.json'
            arch = Path(td) / 'source.zip'
            with ZipFile(arch,'w') as z:
                z.writestr('krx_source_manifest.json',json.dumps({'session_dates':days}))
                for d in days:
                    for board, code in (('stk','000001'),('ksq','000002')):
                        record = dict(ISU_CD=code,BAS_DD=d,FLUC_RT='1',ACC_TRDVAL='10')
                        z.writestr(f'krx_source/{board}_bydd_trd_{d}.json',json.dumps({'OutBlock_1':[record]}))
            def bundle():
                body = dict(schema='ULTIMATE_VERIFIED_SECTOR_EVIDENCE_V1', asof=days[-1],
                            membership_source='KRX_OFFICIAL_DATED_INDUSTRY_MEMBERSHIP',
                            observed_at='2026-11-10T23:00:00Z', membership=roster)
                p.write_text(json.dumps(body),encoding='utf-8')
                with ZipFile(arch) as z:
                    return market_bundle(z,p,hashlib.sha256(p.read_bytes()).hexdigest(),days[-1],CUTOFF)
            self.assertEqual(bundle(), ({},{}))
            for idx, board in enumerate(('stk','ksq')):
                k = roster[days[-1]][idx]
                previous = k.pop('industry')
                with self.assertRaisesRegex(ValueError,
                        f'INCOMPLETE_SECTOR_CLASSIFICATION:{days[-1]}/{board}:0/1 tickers,0/10 turnover'):
                    bundle()
                k['industry'] = previous

    def test_theme_or_unprofitable_segment_gets_no_credit(self):
        q = quarter(*snapshot(), '20261207', CUTOFF)
        p = {'a':{'leading':True,'coverage':'COMPLETE_5_10_20'}}
        s = dict(industry='a', receipt=q['receipt'], external_revenue_share=.4,
                 segment_operating_profit_krw=10, source='OPENDART_VERIFIED_SEGMENT_DISCLOSURE',
                 corp_code=q['corp_code'], period=q['period'], division=q['division'],
                 receipt_namespace='DART', document_locator='Operating segments, table 1')
        self.assertIsNotNone(link_sector(s,p,q,'20261207'))
        self.assertIsNone(link_sector(s,{'a':{'leading':True}},q,'20261207'))
        self.assertIsNone(link_sector(s|{'segment_operating_profit_krw':0},p,q,'20261207'))
        self.assertIsNone(link_sector(s|{'external_revenue_share':.1},p,q,'20261207'))
        self.assertIsNone(link_sector(s|{'receipt':'20261208000001'},p,q,'20261207'))
        self.assertIsNone(link_sector(s|{'receipt_namespace':'KIND'},p,q,'20261207'))
        self.assertIsNone(link_sector(s|{'corp_code':'09999999'},p,q,'20261207'))
        self.assertIsNone(link_sector(s|{'division':'OFS'},p,q,'20261207'))
        self.assertIsNone(link_sector(s|{'period':'11012'},p,q,'20261207'))
        self.assertEqual(rank_bonus(None,p['a']), 0)

    def test_known_biotech_judged_on_business_not_holding_label(self):
        self.assertIsNotNone(business_exclusion('0126Z0','20261207'))
        self.assertIsNone(business_exclusion('0126Z0','20260319'))

    def test_preview_rejects_wrong_date_or_trade_approval(self):
        with self.assertRaises(ValueError):
            mobile('2026-12-06 종가 기준</main>', {'asof':'20261207','trade_approved':False})
        with self.assertRaises(ValueError):
            mobile('2026-12-07 종가 기준</main>', {'asof':'20261207','trade_approved':True})


if __name__ == '__main__':
    unittest.main()
