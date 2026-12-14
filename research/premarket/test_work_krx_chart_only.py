import json,unittest,tempfile
from pathlib import Path
from datetime import datetime,timedelta
from unittest.mock import patch
from work_krx_chart_only import encode,photo_parts,sha256,Image,PngImagePlugin
from c3_all_candidate_report import image_identity
from work_krx_diagnostics import transport
import test_work_krx_preview_gate as gate
from work_krx_minimum import REQUIRED,risk_hash

class Chart(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.out=self.root/'charts'
        self.out.mkdir()
        t=gate.Checks();t.setUp();self.t=t
        code='000001'
        bars=[dict(date=(datetime(2026,12,10)-timedelta(days=i)).strftime('%Y%m%d'),code=code,name='검증',open=9900,high=10100,low=9800,close=10000,volume=10) for i in reversed(range(60))]
        self.bars={code:bars}
        e={k:dict(asof=t.day,field=k,code=code,url='https://kind.krx.co.kr/example',document_sha256='a'*64,state='CLEAR') for k in ('halt','management','delisting','rights')}
        self.pins={(t.day,code,k):sha256(json.dumps(v,sort_keys=True,ensure_ascii=False).encode()).hexdigest() for k,v in e.items()}
        self.pins.update(t.pins)
        common=dict(name='검증',code=code,entry_low=9800,entry_high=10000,stop_ref=9600,risk_pct=4,r1_ref=10500,r2_ref=None,entry_valid_until=t.r['entry_valid_until'],asof_close=10000)
        u=dict(common,core_pass=True,duplicate_clear_20d=True,evidence=e,**{'class':'TOP_A'})
        u['minimum']=dict(states=dict.fromkeys(REQUIRED,'CLEAR'),references=dict.fromkeys(REQUIRED,'f'*64),
                          unresolved=[],excluded=[])
        self.pins[t.day,code,'minimum']=risk_hash(u,t.day,t.u['source_sha256'])
        t.u.update(top=[u],decision='TOP',trade_approved=True)
        r=dict(common,rank=1,top5=True,financial_eligibility='PASS',composite_score=77,status='ENTRY_READY',geometry_validated=True,image='1_000001_all_candidate.png')
        meta=PngImagePlugin.PngInfo()
        meta.add_text('c3_candidate',json.dumps(image_identity(r,t.day)))
        im=Image.new('RGB',(1400,1710),'white')
        im.save(self.root/r['image'],pnginfo=meta,compress_level=0)
        r['image_sha256']=sha256((self.root/r['image']).read_bytes()).hexdigest()
        t.r.update(candidates=[r],selected_codes=[code])
        self.f=self.out/'000001_ULTIMATE_TOP_A.png'
        self.f.write_bytes(encode(t.day,'TOP_A',dict(common,close=10000,bars=bars),t.now))
    def call(self):
        t=self.t
        with patch('c3_delivery_authorization.session_plan',return_value={'asof':t.day}):
            return photo_parts(self.out,self.root,t.r,t.u,t.env,t.now,[],self.pins,self.bars)
    def test_photo(self):
        self.assertEqual(self.call(),(('photo',self.f.name,self.f.read_bytes(),'image/png'),))
    def test_extra_report(self):
        (self.out/'report.png').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'MIXED'):self.call()
    def test_relabel_report(self):
        self.f.write_bytes((self.root/'1_000001_all_candidate.png').read_bytes())
        with self.assertRaisesRegex(ValueError,'CHART_HASH'):self.call()
    def test_mixed_bars(self):
        self.bars['000001'][2]['code']='000002'
        with self.assertRaisesRegex(ValueError,'BAR_ID'):self.call()
    def test_hold(self):
        self.t.u['decision']='HOLD'
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):self.call()
    def test_pin(self):
        self.pins=dict(self.t.pins)
        with self.assertRaisesRegex(ValueError,'RISK'):self.call()
    def test_duplicate(self):
        self.t.u['top'][0]['duplicate_clear_20d']=False
        with self.assertRaisesRegex(ValueError,'RISK'):self.call()
    def test_errors(self):
        for row,result in [({'status':'EMPTY_OUTBLOCK','http_status':200},'NO_ROWS_RETURNED'),({'status':'INVALID_RESPONSE'},'BAD_RESPONSE'),({'attempts':[{'exception_type':'TimeoutError'}]},'TIMEOUT'),({},'UNRESOLVED_VALIDATION_OR_INTERNAL')]:
            self.assertEqual(transport(row),result)

    def test_work_adapter_in_memory_only(self):
        from work_krx_classify import delivery
        t=self.t
        x=t.u['top'][0]
        row=dict(x,close=x['asof_close'],band=[x['entry_low'],x['entry_high']],
            stop=x['stop_ref'],r1=x['r1_ref'],r2=x['r2_ref'],bucket='TOP A',
            risk_scope=x['minimum'],market_evidence=x['evidence'],weekly_context={},research_score={},entry_quality={})
        contract=delivery(dict(top=[row],decision='RESEARCH_TOP'),t.day,'b'*64,dict(regular_session_certified=True,corporate_actions_certified=True,duplicate_scope_verified=True))
        contract["price_scope"]=t.u["price_scope"]
        self.pins[t.day,x['code'],'minimum']=risk_hash(contract['top'][0],t.day,contract['source_sha256'])
        t.u=contract
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):self.call()
        # Separate synthetic approved fixture; never change the original research object.
        t.u=dict(contract,decision='TOP',trade_approved=True)
        self.assertFalse(contract['trade_approved'])
        self.assertEqual(self.call()[0][2],self.f.read_bytes())
        t.u['top'][0]['core_pass']=False
        with self.assertRaisesRegex(ValueError,'RISK'):self.call()

    def test_code_mismatch(self):
        self.t.u['top'][0]['code']='000002'
        with self.assertRaisesRegex(ValueError,'NATIVE_SELECTION'):self.call()

    def test_engine_status_mismatch(self):
        self.t.r['candidates'][0]['status']='WATCH'
        with self.assertRaisesRegex(ValueError,'ENTRY_STATUS_MISMATCH'):self.call()
