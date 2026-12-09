from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import unittest
from unittest.mock import patch

from official_raw_resume import RawResumeCache, Scope, verified

DAY = '20261208'
OTHER = '20261209'
FLOORS = {'KOSPI':1,'KOSDAQ':1}
SCOPE = Scope('NOT_REGULAR_CERTIFIED','UNKNOWN','UNKNOWN')


def raw(day=DAY,market='KOSPI',code='000001'):
    return json.dumps({'OutBlock_1':[{'BAS_DD':day,'MKT_NM':market,'ISU_CD':code}]}).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ResponseTests(unittest.TestCase):
    def test_payload_wrong_date_or_market_never_valid(self):
        for b in (raw(day=OTHER),raw(market='KOSDAQ')):
            with self.subTest(b=b),self.assertRaisesRegex(ValueError,'DATE_OR_MARKET'):
                verified(DAY,'KOSPI',b,sha(b),1)
        with self.assertRaisesRegex(ValueError,'INVALID_DATE'):
            verified('../abcde','KOSPI',raw(),sha(raw()),1)

    def test_pin_coverage_and_unique_json(self):
        b = raw()
        with self.assertRaisesRegex(ValueError,'RAW_PIN_MISMATCH'):
            verified(DAY,'KOSPI',b,'0'*64,1)
        with self.assertRaisesRegex(ValueError,'COVERAGE'):
            verified(DAY,'KOSPI',b,sha(b),2)
        d = b'{"OutBlock_1":[],"OutBlock_1":[]}'
        with self.assertRaisesRegex(ValueError,'DUPLICATE_JSON_KEY'):
            verified(DAY,'KOSPI',d,sha(d),1)

    def test_normalization_cannot_replace_exact_source_bytes(self):
        b = raw() + b'\r\n'
        self.assertEqual(verified(DAY,'KOSPI',b,sha(b),1).raw,b)


class ResumeTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = RawResumeCache(Path(tmp.name),SCOPE,FLOORS)

    def put(self,market,data):
        return self.cache.put(DAY,market,data,sha(data))

    def test_partial_market_retry_is_selective_and_exact(self):
        a,b = raw(),raw(market='KOSDAQ')
        self.put('KOSPI',a)
        reboot = RawResumeCache(self.cache.directory,SCOPE,FLOORS)
        self.assertEqual(list(reboot.pending([DAY,DAY])),[(DAY,'KOSDAQ')])
        self.assertEqual(reboot.get(DAY,'KOSPI',sha(a)).raw,a)
        self.put('KOSDAQ',b)
        self.assertEqual(list(reboot.pending([DAY])),[])

    def test_wrong_scope_or_same_key_conflict_does_not_replace(self):
        a,b = raw(),raw(code='000002')
        self.put('KOSPI',a)
        for scope in (Scope('REGULAR_ONLY','UNKNOWN','UNKNOWN'),
                      Scope('NOT_REGULAR_CERTIFIED','KNOWN','UNKNOWN'),
                      Scope('NOT_REGULAR_CERTIFIED','UNKNOWN','ADJUSTED')):
            wrong = RawResumeCache(self.cache.directory,scope,FLOORS)
            with self.assertRaisesRegex(ValueError,'SCOPE'):
                wrong.get(DAY,'KOSPI')
        with self.assertRaisesRegex(ValueError,'EXTERNAL_PIN_MISMATCH'):
            self.put('KOSPI',b)
        self.assertEqual(self.cache.get(DAY,'KOSPI').raw,a)

    def test_atomic_interruption_no_false_completed_slot(self):
        b = raw()
        with patch('official_raw_resume.os.link',side_effect=OSError('interrupted')):
            with self.assertRaisesRegex(OSError,'interrupted'):
                self.put('KOSPI',b)
        self.assertEqual(list(self.cache.directory.iterdir()),[])
        self.assertIsNone(self.cache.get(DAY,'KOSPI'))
        self.put('KOSPI',b)
        p = self.cache.path(DAY,'KOSPI')
        p.write_bytes(p.read_bytes()[:-2])
        with self.assertRaisesRegex(ValueError,'RAW_PIN_MISMATCH'):
            list(self.cache.pending([DAY]))
        with self.assertRaisesRegex(ValueError,'RAW_PIN_MISMATCH'):
            self.put('KOSPI',b)


class IncrementalCollectionTests(unittest.TestCase):
    def test_restarts_after_one_market_timeout_without_repeating_saved_request(self):
        from official_raw_resume import collect_incremental
        import hashlib, json, tempfile
        day = '20261209'
        calls = []
        should_fail = True
        def fetch(when, endpoint):
            calls.append((when,endpoint))
            if endpoint == 'ksq_bydd_trd' and should_fail:
                raise TimeoutError()
            m = {'stk_bydd_trd':'KOSPI','ksq_bydd_trd':'KOSDAQ'}[endpoint]
            raw = json.dumps({'OutBlock_1':[dict(BAS_DD=day,MKT_NM=m,ISU_CD='000001')]}).encode()
            return raw,hashlib.sha256(raw).hexdigest()
        def validate(rows,when,market):
            self.assertEqual(when,day)
            self.assertTrue(rows)
        with tempfile.TemporaryDirectory() as d:
            scope=Scope('DAILY_UNCERTIFIED','UNKNOWN','RAW_UNADJUSTED')
            cache = RawResumeCache(d,scope,dict(KOSPI=1,KOSDAQ=1))
            with self.assertRaises(TimeoutError):
                collect_incremental([day],cache,fetch,validate)
            should_fail=False
            _, stats=collect_incremental([day],RawResumeCache(d,scope,dict(KOSPI=1,KOSDAQ=1)),fetch,validate)
            self.assertEqual(stats,dict(cache_hits=1,new_requests=1))
            self.assertEqual(calls,[(day,'stk_bydd_trd'),(day,'ksq_bydd_trd'),(day,'ksq_bydd_trd')])
