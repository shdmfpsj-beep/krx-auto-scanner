import ast
import io
import json
import os
import tempfile
import urllib.error
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from swing_recovery import missing_sessions, recover_sessions, retry_read, session_names

HERE=Path(__file__).resolve().parent
TREE=ast.parse((HERE/'swing_daily.py').read_text())
def fn(name,ns):
    n=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[n],type_ignores=[]),str(HERE/'swing_daily.py'),'exec'),ns)
    return ns[name]
def triplet(day):
    return {n:(n+' synthetic fixture').encode() for n in session_names(day)}
def zipped(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for k,v in files.items():z.writestr(k,v)
    return b.getvalue()
def unpack(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:return {n:z.read(n) for n in z.namelist()}
def require(c):
    if not c:raise ValueError('REQUIRE')

class Recovery(unittest.TestCase):
    def setUp(self):
        self.days=['20261221','20261222','20261223']
        self.old=triplet(self.days[0])
    def test_cache_hit_no_collection(self):
        data={k:v for day in self.days for k,v in triplet(day).items()}
        self.assertEqual(recover_sessions(self.days,data,lambda _:self.fail('must not fetch'),lambda _:self.fail('must not write')),{})
    def test_missing_historical_and_latest_in_order(self):
        got=[]; checkpoints=[]
        def one(d):got.append(d); return triplet(d)
        r=recover_sessions(self.days,self.old,one,checkpoints.append)
        self.assertEqual(got,self.days[1:])
        self.assertEqual(len(checkpoints),2)
        self.assertEqual(len(r),6)
        self.assertFalse(set(r)&set(self.old))
    def test_partial_cache_fails_before_any_fetch(self):
        self.old[session_names(self.days[1])[0]]=b'preserve'
        with self.assertRaisesRegex(ValueError,'PARTIAL_SESSION'):
            recover_sessions(self.days,self.old,lambda _:self.fail('must not fetch'),lambda _:self.fail('must not write'))
    def test_failure_after_first_preserves_checkpoint(self):
        out=[]
        def get(day):
            if day==self.days[2]:raise TimeoutError()
            return triplet(day)
        with self.assertRaises(TimeoutError):
            recover_sessions(self.days,self.old,get,out.append)
        self.assertEqual(out,[triplet(self.days[1])])
        self.assertEqual(missing_sessions(self.days,{**self.old,**out[0]}),[self.days[2]])
    def test_limit_preserves_two_not_stale_analysis(self):
        out=[]
        with self.assertRaisesRegex(ValueError,'MORE_SESSIONS_PENDING'):
            recover_sessions(self.days,{},triplet,out.append)
        self.assertEqual(len(out[-1]),6)
    def test_wrong_names_rejected(self):
        with self.assertRaisesRegex(ValueError,'INVALID_RECOVERY_TRIPLET'):
            recover_sessions(self.days,self.old,lambda _:triplet('20261230'),lambda _:self.fail('bad checkpoint'))
    def test_retry_read_transient_and_denial(self):
        attempts=[]; pauses=[]
        def unstable():
            attempts.append(1)
            if len(attempts)==1:raise TimeoutError()
            return b'ok'
        self.assertEqual(retry_read(unstable,pauses.append),b'ok')
        self.assertEqual((len(attempts),pauses),(2,[3]))
        attempts.clear()
        def denied():
            attempts.append(1); raise urllib.error.HTTPError('https://example.invalid',403,'Denied',None,None)
        with self.assertRaises(urllib.error.HTTPError):retry_read(denied,pauses.append)
        self.assertEqual(len(attempts),1)
    def test_actual_collect_checkpoint_then_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'days.json').write_text(json.dumps(self.days))
            (root/'missing-days.json').write_text(json.dumps(self.days[1:]))
            (root/'cache.zip').write_bytes(zipped(self.old));(root/'old.zip').write_bytes(zipped(self.old))
            calls=[]
            def child(argv,env,check,timeout):
                day=env['SWING_SESSION'];calls.append(day)
                self.assertEqual(timeout,150);self.assertEqual(argv[-1],'collect-one')
                if day==self.days[2]:raise TimeoutError()
                self.assertEqual(unpack((Path(env['RUNNER_TEMP'])/'cache.zip').read_bytes()),{})
                (Path(env['RUNNER_TEMP'])/'delta.zip').write_bytes(zipped(triplet(day)))
            ns=dict(root=root,os=os,sys=__import__('sys'),json=json,Path=Path,datetime=SimpleNamespace(now=lambda _:None),KST=None,
                    official=SimpleNamespace(guard=lambda _:None),require=require,subprocess=SimpleNamespace(run=child),
                    missing_sessions=missing_sessions,recover_sessions=recover_sessions,zipped=zipped,unpack=unpack,__file__=str(HERE/'swing_daily.py'))
            with patch.dict(os.environ,{'SWING_ALLOW_NEW_SESSION':'1'}):
                with self.assertRaises(TimeoutError):fn('collect',ns)()
            self.assertEqual(calls,self.days[1:])
            self.assertEqual(unpack((root/'delta.zip').read_bytes()),triplet(self.days[1]))
            saved=[]
            ns.update(append=lambda idx,old,extra:saved.append((idx,unpack(old),extra)))
            fn('save',ns)()
            self.assertEqual(saved,[(0,self.old,{**self.old,**triplet(self.days[1])})])
    def test_actual_delivery_claim_blocks_second_send(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from hashlib import sha256
        import sys
        day='20261223';chat='-100123456789';kst=ZoneInfo('Asia/Seoul')
        review=dict(asof=day,expiry='2026-12-24T15:30:00+09:00',orders_enabled=False,trade_approved=False,
                    candidates=[],stats=dict(top=0,technical_top=0))
        encoded=lambda x:json.dumps(x).encode()
        for scenario in ('confirmed','timeout','reject'):
            saved={day+'/review.json':encoded(review)}
            calls=[]
            def read(_):return zipped(saved)
            def append(idx,old,extra):
                self.assertEqual(unpack(old),saved)
                self.assertFalse(set(saved)&set(extra))
                saved.update(extra)
            def post(url,**kwargs):
                method=url.rsplit('/',1)[-1];calls.append(method)
                if method=='getChat':obj=dict(ok=True,result=dict(id=int(chat),type='group',title='강현AI'))
                elif scenario=='confirmed':obj=dict(ok=True,result=dict(chat=dict(id=int(chat)),message_id=7))
                elif scenario=='timeout':raise TimeoutError()
                else:obj=dict(ok=False,description='Bad Request')
                return SimpleNamespace(status_code=200 if obj['ok'] else 400,json=lambda:obj)
            clock=SimpleNamespace(now=lambda _:datetime(2026,12,24,8,35,tzinfo=kst),fromisoformat=datetime.fromisoformat)
            context=dict(DAY=day,pins={'in':1,'out':2},read=read,append=append,unpack=unpack,json=json,
                         os=os,re=__import__('re'),require=require,sha=lambda b:sha256(b).hexdigest(),
                         datetime=clock,KST=kst,official=SimpleNamespace(guard=lambda _:None,encoded=encoded))
            with patch.dict(os.environ,{'SWING_DELIVERY':'1','SWING_RECONCILED_RETRY':'','TELEGRAM_BOT_TOKEN':'FAKE','TELEGRAM_CHAT_ID':chat}),patch.dict(sys.modules,{'requests':SimpleNamespace(post=post)}):
                run=fn('deliver',context)
                if scenario=='confirmed':
                    run();run()
                else:
                    with self.assertRaises(ValueError):run()
                    with self.assertRaisesRegex(ValueError,'DELIVERY_RECONCILIATION_REQUIRED'):run()
            self.assertEqual(calls,['getChat','sendMessage'])
            outcome=next(json.loads(v) for k,v in saved.items() if k.endswith('outcome.json'))
            self.assertEqual(outcome['status'],'DELIVERED' if scenario=='confirmed' else 'REVIEW_REQUIRED_NO_AUTOMATIC_RESEND')
    def test_year_end_calendar(self):
        try:
            import exchange_calendars as xc
        except ImportError:
            self.skipTest('calendar dependency installed in remote smoke')
        from datetime import datetime
        from zoneinfo import ZoneInfo
        kst=ZoneInfo('Asia/Seoul')
        calendar=xc.get_calendar('XKRX')
        self.assertFalse(calendar.is_session('2026-12-31'))
        now=datetime(2027,1,4,8,35,tzinfo=kst)
        ns=dict(KST=kst,require=require)
        days,trading=fn('window',ns)(now)
        self.assertEqual((days[-1],trading),('20261230','20270104'))
    def test_workflow_all_external_steps_guarded_on_holiday(self):
        s=(HERE/'swing_operations_integration.yml.example').read_text()
        items=s.split('      - name: ')
        for name in ('Obtain short-lived Drive reader credentials','Verify private cache and detect missing session','Install isolated official adapter only if needed','Fetch only the absent session','Check public notices without sharing private selections','Review candidates and verify PNGs','Obtain short-lived Drive output credentials','Append to two restricted archives and verify hashes','Deliver saved SWING decision once'):
            step=next(x for x in items if x.startswith(name+'\n'))
            self.assertIn("steps.calendar.outputs.trading == 'true'",step.split('\n        env:')[0].split('\n        run:')[0])
        self.assertIn("steps.collect.outcome == 'failure'",s)
        self.assertIn("if: success() && steps.calendar.outputs.trading == 'true' && steps.review.outcome == 'success'",s)
if __name__=='__main__':unittest.main(verbosity=2)
