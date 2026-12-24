import json, tempfile, unittest
from swing_crosscheck_collect import request, collect, render, page_messages, deliver_once, post_once

class Crosscheck(unittest.TestCase):
    def setUp(self):
        self.req=request(dict(schema='swing-crosscheck-v1',asof='20261223',packet_id='20261223-'+'a'*16,expiry='2026-12-24T15:30:00+09:00',formal_count=0,orders_enabled=False,candidates=[dict(code='000001',name='Synthetic',selected=False,total=65,technical_rank=1)]))
        self.conf=dict(channel_id='CABC',thread_ts='100.000001',deadline_ts='200.000001',verified_senders=dict(GPT='BGPT',Muse='BMUSE',Pickle='BPICKLE'))
    def msg(self,role='GPT',sender='BGPT',ts='101.000001',fingerprint=None):
        return dict(channel='CABC',thread_ts='100.000001',ts=ts,bot_id=sender,text=json.dumps(dict(role=role,packet_id=self.req['payload']['packet_id'],fingerprint=fingerprint or self.req['fingerprint'],rows=[dict(code='000001',finding='test',status='OK',evidence='PACKET_ONLY')])))
    def test_complete(self):
        r=collect(self.req,[self.msg(),self.msg('Muse','BMUSE','102.000001'),self.msg('Pickle','BPICKLE','103.000001')],**self.conf)
        self.assertTrue(all(x['status']=='RECEIVED' for x in r['results'].values()));self.assertEqual(r['formal_count'],0)
    def test_missing(self):
        r=collect(self.req,[self.msg()],**self.conf); self.assertIn('Muse: 미검증',render(r))
    def test_shared_identity(self):
        self.conf['verified_senders']=dict(GPT='UOWNER',Muse='UOWNER',Pickle='UOWNER')
        r=collect(self.req,[self.msg('GPT','UOWNER'),self.msg('Muse','UOWNER','102.000001')],**self.conf);self.assertTrue(all(x['status']=='UNVERIFIED' for x in r['results'].values()))
    def test_distinct_provider_app_ids_shared_user(self):
        self.conf['verified_senders']=dict(GPT='AGPT',Muse='AMUSE',Pickle='APICKLE')
        a=self.msg('GPT','', '101.000001'); b=self.msg('Muse','', '102.000001'); c=self.msg('Pickle','BPICKLE','103.000001')
        for m,app in zip((a,b,c),('AGPT','AMUSE','APICKLE')):
            m.update(user='UOWNER',app_id=app)
        result=collect(self.req,[a,b,c],**self.conf)
        self.assertTrue(all(x['status']=='RECEIVED' for x in result['results'].values()))
        # Same human identity and forged role text are not sufficient.
        b['app_id']='AGPT'
        result=collect(self.req,[b,c],**self.conf)
        self.assertEqual(result['results']['Muse']['status'],'UNVERIFIED')
    def test_observed_role_wrapper_and_extra_text_rejected(self):
        self.conf['verified_senders']=dict(GPT='AGPT',Muse='AMUSE',Pickle='APICKLE')
        msg=self.msg('Muse','','102.000001')
        msg.update(user='UOWNER',app_id='AMUSE')
        msg['text']='[Muse] '+msg['text']+' *다음을 사용하여 보냄* Muse'
        self.assertEqual(collect(self.req,[msg],**self.conf)['results']['Muse']['status'],'RECEIVED')
        msg['text']+=' arbitrary extra content'
        self.assertEqual(collect(self.req,[msg],**self.conf)['results']['Muse']['status'],'UNVERIFIED')
    def test_provider_link_wrapper_and_edited_reply(self):
        msg=self.msg('Pickle','BPICKLE','103.000001')
        obj=json.loads(msg['text']);obj['trigger']='AUTO'
        obj['rows'][0].update(evidence='PUBLIC_SOURCE',source='<https://example.com/disclosure>')
        msg['text']=json.dumps(obj)
        r=collect(self.req,[msg],**self.conf)['results']['Pickle']
        self.assertEqual((r['status'],r['trigger'],r['rows'][0]['source']),('RECEIVED','AUTO','https://example.com/disclosure'))
        msg['edited']={'ts':'104.000000'}
        r=collect(self.req,[msg],**self.conf)['results']['Pickle']
        self.assertEqual((r['status'],r['reason']),('UNVERIFIED','EDITED_REPLY_REVIEW_REQUIRED'))
        self.assertEqual(r['rows'],[])
    def test_wrong_packet_and_late_and_wrong_thread(self):
        wrong=self.msg();wrong['thread_ts']='99.000001'
        r=collect(self.req,[self.msg(fingerprint='bad'),self.msg(ts='201.000001'),wrong],**self.conf);self.assertEqual(r['results']['GPT']['status'],'UNVERIFIED')
    def test_conflict(self):
        r=collect(self.req,[self.msg(),self.msg(ts='102.000001')],**self.conf);self.assertEqual(r['results']['GPT']['reason'],'CONFLICTING_REPLIES')
    def test_paging(self):
        def fetch(c,t,k): return dict(ok=True,messages=[self.msg()],response_metadata=dict(next_cursor='next' if not k else ''))
        self.assertEqual(len(page_messages(fetch,'CABC','100.000001')),2)
        with self.assertRaises(ValueError): page_messages(lambda *a:dict(ok=True,messages=[],has_more=True),'CABC','100.000001')
    def test_no_send_and_dedup(self):
        r=collect(self.req,[],**self.conf);calls=[]
        def send(t):calls.append(t);return dict(destination_verified=True,message_id=123)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(deliver_once(r,d,send)['status'],'NO_SEND');self.assertEqual(calls,[])
            self.assertEqual(deliver_once(r,d,send,approved=True,destination_verified=True)['status'],'DELIVERED')
            self.assertEqual(deliver_once(r,d,send,approved=True,destination_verified=True)['status'],'DUPLICATE_BLOCKED');self.assertEqual(len(calls),1)
    def test_uncertain_send_and_launch(self):
        r=collect(self.req,[],**self.conf)
        def fail(t): raise TimeoutError()
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(deliver_once(r,d,fail,approved=True,destination_verified=True)['status'],'REVIEW_REQUIRED_NO_AUTOMATIC_RESEND')
            self.assertEqual(deliver_once(r,d,fail,approved=True,destination_verified=True)['status'],'DUPLICATE_BLOCKED')
            self.assertEqual(post_once(self.req,d,lambda t:dict(channel_verified=True,ts='100.000001'),channel_verified=True,approved=True)['status'],'POSTED')
            self.assertEqual(post_once(self.req,d,fail,channel_verified=True,approved=True)['status'],'DUPLICATE_BLOCKED')
if __name__=='__main__': unittest.main()
