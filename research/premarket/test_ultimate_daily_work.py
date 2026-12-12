from copy import deepcopy
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ultimate_daily_work import CORE, classify, geometry_key, risk_handoff
from hashlib import sha256

ASOF='20261214'
NOW='2026-12-15T08:45:00+09:00'
EXPIRY='2026-12-15T15:30:00+09:00'
SHA='a'*64
B='000001'
A='000002'


def candidate(code,origin,close=10000,band=True):
    return {'code':code,'name':code,'close':close,'band':[9800,10000] if band else None,
            'stop':9500,'r1':11000,'r2':12000,'reasons':[],'origin':origin,'route':'FIRST_PULLBACK',
            'signal_date':ASOF,'sector_relationship':'UNVERIFIED'}


class DailyWorkTest(unittest.TestCase):
    def compute(self, rows, *, listing=None, risk=None, certified=True, blocked=(), now=NOW):
        scan={r['code']:{'asof':ASOF,'market':'KOSPI','pharmaceutical_biotech_excluded':False,
            'overheated':False,'metrics':{'atr14':300,'value20':600000000,'rvol':1.4,'rs':.1}}
              for r in rows}
        raw={r['code']:('KOSPI',r['close']) for r in rows}
        return classify(rows,scan,raw,blocked,listing if listing is not None else {r['code']:'CLEAR' for r in rows},
                 risk or {},{'regular_session_certified':certified,'corporate_actions_certified':True,
                 'duplicate_scope_verified':True},ASOF,SHA,EXPIRY,now)

    def risk(self,row):
        return {'geometry_sha256':geometry_key(row,ASOF,SHA,EXPIRY),
                'core':{k:{'state':'CLEAR'} for k in CORE}}

    def test_top_both_native_and_independent_dynamic(self):
        b=candidate(B,'NEXTGEN',10100)|{'core_state':'CORE_PASS'}
        a=candidate(A,'INDEPENDENT')
        r=self.compute([b,a],risk={A:self.risk(a),B:self.risk(b)})
        self.assertEqual([x['bucket'] for x in r['top']],['TOP A','TOP B'])
        self.assertEqual(r['top_a'],1)
        self.assertEqual(r['top_b'],1)
        self.assertEqual(r['top'][0]['risk_pct'],5)
        self.assertFalse(r['top'][0]['trade_approved'])

    def test_band_change_or_missing_risk_never_top(self):
        x=candidate(A,'INDEPENDENT')
        ref=self.risk(x)
        x['band']=[9800,9900]
        r=self.compute([x],risk={A:ref})
        self.assertEqual(r['decision'],'HOLD')
        self.assertEqual(r['review'][0]['core_risk_reasons'],['WORK_CORE_ISSUER_RISK_EVIDENCE_UNVERIFIED'])

    def test_watch_has_precise_price_diagnosis_and_no_new_geometry(self):
        a=candidate(A,'NEXTGEN',10500)|{'core_state':'CORE_PASS'}
        b=candidate(B,'NEXTGEN',band=False)|{'core_state':'CORE_PASS'}
        r=self.compute([a,b],risk={A:self.risk(a),B:self.risk(b)})
        self.assertEqual(r['decision'],'CASH')
        self.assertEqual([x['price_state'] for x in r['watch']],[
            'TOO_FAR_ABOVE_BAND','NO_CONFIRMED_ENTRY_BAND'])
        self.assertIsNone(r['watch'][1]['band'])

    def test_one_won_over_risk_does_not_promote(self):
        a=candidate(A,'NEXTGEN')|{'core_state':'CORE_PASS','stop':9499}
        r=self.compute([a],risk={A:self.risk(a)})
        self.assertEqual(r['watch'][0]['price_state'],'STOP_RISK_ABOVE_5PCT')
        self.assertIsNone(r['watch'][0]['band'])

    def test_restriction_and_duplicate_keep_out(self):
        a=candidate(A,'NEXTGEN')|{'core_state':'CORE_PASS'}
        b=candidate(B,'NEXTGEN')|{'core_state':'CORE_PASS'}
        r=self.compute([a,b],listing={A:'RESTRICTED',B:'CLEAR'},blocked={B})
        self.assertEqual(r['disposition_counts'],{'EXCLUDED':2})

    def test_same_dated_candidate_does_not_suggest_expired_entry(self):
        a=candidate(A,'INDEPENDENT')
        r=self.compute([a],risk={A:self.risk(a)},now=EXPIRY)
        self.assertEqual(r['decision'],'HOLD')
        self.assertFalse(r['top'])
        self.assertIsNone(r['watch'][0]['entry_valid_until'])

    def test_market_unverified_not_cash(self):
        self.assertEqual(self.compute([],certified=False)['decision'],'HOLD')
        self.assertEqual(self.compute([])['decision'],'CASH')

    def test_no_shortlist_cap_before_gate(self):
        rows=[candidate(str(k).zfill(6),'INDEPENDENT') for k in range(1,9)]
        proof={r['code']:self.risk(r) for r in rows[5:]}
        r=self.compute(rows,risk=proof)
        self.assertEqual(len(r['candidate_disposition']),8)
        self.assertEqual([x['code'] for x in r['top']],['000006','000007','000008'])
        self.assertEqual(len(r['review']),5)

    def test_verified_work_packet_to_both_tiers_and_future_receipt_rejected(self):
        a=candidate(A,'INDEPENDENT')
        b=candidate(B,'NEXTGEN',10100)|{'core_state':'CORE_PASS'}
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'trusted-work.json'
            body={'schema':'WORK_DAILY_CORE_RISK_EVIDENCE_V1',
                  'asof':ASOF,'native_archive_sha256':SHA,'trade_approved':False,
                  'live_delivery':False,'rows':[]}
            for r in (a,b):
                code=r['code']
                evidence={'source_sha256':'b'*64,'official_url':'https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261201001234',
                          'document_id':'20261201001234','published_at':'2026-12-01T18:00:00+09:00',
                          'observed_at':NOW,'vintage':'POINT_IN_TIME_LATEST_APPLICABLE_WITH_AMENDMENTS',
                          'code':code,'asof':ASOF,'state':'CLEAR'}
                body['rows'].append({'code':code,'asof':ASOF,'geometry_sha256':geometry_key(r,ASOF,SHA,EXPIRY),
                                     'core':{k:(evidence|{'official_url':'https://kind.krx.co.kr/disclosure/details.do'})
                                             if k=='delisting_risk' else evidence.copy() for k in CORE}})
            def load():
                content=json.dumps(body).encode()
                file.write_bytes(content)
                from ultimate_daily_work import timestamp
                return risk_handoff(file,sha256(content).hexdigest(),ASOF,SHA,timestamp(NOW))[0]
            out=self.compute([a,b],risk=load())
            self.assertEqual((out['top_a'],out['top_b']),(1,1))
            self.assertEqual(out['top'][0]['r2'],12000)
            miss=body['rows'][0]['core'].pop('delisting_risk')
            unverified=self.compute([a,b],risk=load())
            self.assertEqual(unverified['top_a'],0)
            self.assertIn('DELISTING_RISK_UNVERIFIED',unverified['review'][0]['reasons'])
            body['rows'][0]['core']['delisting_risk']=miss|{'state':'RISK'}
            vetoed=self.compute([a,b],risk=load())
            self.assertEqual(vetoed['disposition_counts']['EXCLUDED'],1)
            body['rows'][0]['core']['delisting_risk']=miss
            body['rows'][0]['core']['audit_opinion']['published_at']='2026-12-15T08:15:00+09:00'
            with self.assertRaisesRegex(ValueError,'WORK_ISSUER_EVIDENCE_SCOPE_MISMATCH'):
                load()

    def test_duplicate_scope_must_match_full_prior_sessions_and_blocklist(self):
        from ultimate_daily_work import duplicate_scope_verified
        days=[str(k) for k in range(1,22)]
        scope={'policy':'READ_ONLY_EXISTING_RESERVATIONS_AND_LEDGER','asof':ASOF,
               'calendar_sessions':days[:-1],'blocked_codes':[A],
               'receipt_history_sha256':SHA,'ledger_snapshot_sha256':SHA}
        self.assertTrue(duplicate_scope_verified(scope,days,{A},ASOF))
        self.assertFalse(duplicate_scope_verified(scope,days,set(),ASOF))
        self.assertFalse(duplicate_scope_verified(scope,days[1:],{A},ASOF))
        self.assertFalse(duplicate_scope_verified(None,days,{A},ASOF))

    def test_data_missing_cli_holds(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'out.json'
            c=subprocess.run([sys.executable,'-m','ultimate_daily_work','--native',
                '/does-not-exist',SHA,'--asof',ASOF,'--completed-at',NOW,
                '--decision-at',NOW,'--out',str(p)],capture_output=True,text=True)
            self.assertEqual(c.returncode,2,c.stderr)
            r=json.loads(p.read_text())
            self.assertEqual(r['decision'],'HOLD')
            self.assertEqual(r['telegram_sends'],0)
            self.assertNotIn('top_a',r)


if __name__=='__main__':
    unittest.main()
