import copy, hashlib, json, tempfile, unittest, zipfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from swing_crosscheck_daily import *
from swing_crosscheck_collect import canonical

DAY='20270104'
NOW=datetime(2027,1,5,0,25,tzinfo=timezone.utc)
CHAT='-100123'
CHANNEL='CTEST001'
IDENTITIES={'GPT':'ATEST001','Muse':'ATEST002','Pickle':'ATEST003'}
def fixture(path, *, receipt=True, picks=True):
    price=10000; stop=9700
    rows=[dict(code='000001',name='TEST',technical_rank=1,selected=False,confirmed_entry=False,state='WATCH',
               parts=[30,10,10,10,5],total=65.0,low=9900,high=price,stop=stop,risk_pct=3.0,
               targets=[dict(price=11000,upside_pct=10.,reward_risk=1000/300)])] if picks else []
    review=dict(asof=DAY,expiry='2027-01-05T15:30:00+09:00',orders_enabled=False,trade_approved=False,candidates=rows,audit=rows,stats={'top':0,'technical_top':len(rows)})
    raw=json.dumps(review).encode(); h=hashlib.sha256(raw).hexdigest(); photo=b'synthetic-not-image'; ps=[hashlib.sha256(photo).hexdigest()] if picks else []
    with zipfile.ZipFile(path,'w') as z:
        z.writestr(DAY+'/review.json',raw)
        if picks:z.writestr(DAY+'/1_000001.png',photo)
        if receipt:
            root='delivery/swing-charts/'+DAY+'-'+h[:16]+'/'
            z.writestr(root+'claim.json',json.dumps(dict(asof=DAY,review_sha256=h,photos=ps)))
            z.writestr(root+'outcome.json',json.dumps(dict(status='DELIVERED',photos=len(ps),message_ids=[1])))

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'fake.zip'; fixture(self.path)
        self.storage=ledger();self.posts=0;self.sends=0
    def tearDown(self): self.tmp.cleanup()
    def read(self): return json.loads(json.dumps(self.storage))
    def write(self,v): self.storage=json.loads(json.dumps(v))
    def post(self,req):
        self.posts+=1
        return dict(channel_verified=True,channel=CHANNEL,ts=ts(NOW))
    def start(self,**kw): return begin(self.path,DAY,DAY,self.read,self.write,self.post,approved=True,channel_verified=True,channel_id=CHANNEL,verified_senders=IDENTITIES,now=NOW,**kw)
    def chat(self): return dict(id=CHAT,type='group',title='강현 AI')
    def send(self,text):
        self.sends+=1
        return dict(chat={'id':CHAT},message_id=100)
    def prepare(self,messages=()):return prepare(DAY,self.read,self.write,list(messages),complete_read=True,now=NOW+timedelta(minutes=21))
    def deliver(self,send=None,now=None):return deliver_day(DAY,self.read,self.write,self.chat,send or self.send,chat_id=CHAT,approved=True,now=now or NOW+timedelta(minutes=21))
    def test_new_daily_e2e(self):
        self.assertEqual(self.start(),'POSTED')
        self.assertEqual(self.prepare(),'READY')
        self.assertEqual(self.storage['days'][DAY]['local_gpt_checks'],[['000001','OK']])
        self.assertEqual(self.deliver(),'DELIVERED')
        self.assertEqual(self.storage['days'][DAY]['delivery']['message_id'],100)
        self.assertEqual(self.deliver(),'NOT_READY_OR_ALREADY_CLAIMED')
        self.assertEqual(self.start(),'DAY_ALREADY_CLAIMED')
        self.assertEqual((self.posts,self.sends),(1,1))
    def test_source_receipt_required(self):
        fixture(self.path,receipt=False)
        with self.assertRaises(ValueError):self.start()
        self.assertEqual(self.posts,0)
    def test_wrong_day(self):
        with self.assertRaises(ValueError):begin(self.path,DAY,'20270103',self.read,self.write,self.post,approved=True,channel_verified=True,channel_id=CHANNEL,verified_senders=IDENTITIES,now=NOW)
        self.assertEqual(self.posts,0)
    def test_no_picks_skip(self):
        fixture(self.path,picks=False)
        self.assertEqual(self.start(),'NO_CANDIDATES'); self.assertEqual((self.posts,self.sends),(0,0))
    def test_uncertain_post_blocks_repeat(self):
        def bad(req):raise TimeoutError()
        with self.assertRaises(TimeoutError):begin(self.path,DAY,DAY,self.read,self.write,bad,approved=True,channel_verified=True,channel_id=CHANNEL,verified_senders=IDENTITIES,now=NOW)
        self.assertEqual(self.start(),'DAY_ALREADY_CLAIMED')
    def test_wait_and_malformed_reply(self):
        self.start()
        with self.assertRaises(ValueError):prepare(DAY,self.read,self.write,[],complete_read=True,now=NOW)
        self.assertEqual(self.prepare([dict(channel=CHANNEL,thread_ts=ts(NOW),ts=ts(NOW+timedelta(seconds=30)),app_id=IDENTITIES['Muse'],text='garbage')]),'READY')
        self.assertEqual(self.storage['days'][DAY]['report']['results']['Muse']['status'],'UNVERIFIED')
    def test_edited_reply_remains_unverified(self):
        self.start()
        req=self.storage['days'][DAY]['request']
        obj=dict(role='Pickle',packet_id=req['payload']['packet_id'],fingerprint=req['fingerprint'],trigger='AUTO',rows=[dict(code='000001',finding='test',status='OK',evidence='PACKET_ONLY')])
        self.prepare([dict(channel=CHANNEL,thread_ts=ts(NOW),ts=ts(NOW+timedelta(seconds=30)),app_id=IDENTITIES['Pickle'],text=canonical(obj),edited={'ts':ts(NOW+timedelta(seconds=35))})])
        self.assertEqual(self.storage['days'][DAY]['report']['results']['Pickle']['reason'],'EDITED_REPLY_REVIEW_REQUIRED')
    def test_send_timeout_no_repeat(self):
        self.start();self.prepare()
        with self.assertRaises(TimeoutError):self.deliver(send=lambda x: (_ for _ in ()).throw(TimeoutError()))
        self.assertEqual(self.deliver(),'NOT_READY_OR_ALREADY_CLAIMED')
        self.assertEqual(self.storage['days'][DAY]['state'],'DELIVERY_CLAIMED')
    def test_tamper_and_expiry(self):
        self.start();self.prepare()
        with self.assertRaises(ValueError):self.deliver(now=NOW+timedelta(days=1))
        self.storage['days'][DAY]['message']+='tampered'
        with self.assertRaises(ValueError):self.deliver()
        self.assertEqual(self.sends,0)
    def test_other_day_claim_survives(self):
        self.storage['days']['20261223']={'state':'DELIVERED'}
        self.start();self.prepare();self.deliver()
        self.assertEqual(self.storage['days']['20261223'],{'state':'DELIVERED'})
if __name__=='__main__':unittest.main()
