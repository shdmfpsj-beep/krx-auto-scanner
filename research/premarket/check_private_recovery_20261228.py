"""Private offline test. No credentials, network, uploads or archive writes."""
import ast,hashlib,json,sys,os,zipfile
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime,timezone
from unittest.mock import patch

def check(v):
    if not v:raise ValueError('blocked')
def sha(data):return hashlib.sha256(data).hexdigest()
def exercise(approved,fail,mutate):
    with zipfile.ZipFile('swing.zip') as z:
        saved={k:z.read(k) for k in z.namelist() if k.startswith(('20261224/','delivery/swing-charts/20261224-'))}
    orig=next(k for k in saved if k.endswith('/claim.json'))
    pre=orig[:-10]
    # Substitute a synthetic test destination only in the in-memory fixture.
    chat='-12345'
    prefix='delivery/swing-charts/20261224-'+sha(chat.encode())[:16]+'/'
    saved={k.replace(pre,prefix):v for k,v in saved.items()}
    if mutate:saved[next(k for k in saved if k.endswith('.png'))]+=b'changed'
    sends=[]
    class Session:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def mount(self,url,adapter):assert adapter==0
        def post(self,url,data,files,timeout,allow_redirects):
            assert not allow_redirects
            group=dict(id=chat,type='group',title='강현AI')
            if url.endswith('/getChat'):result=group
            else:
                assert url.endswith('/sendMediaGroup') and len(files)==5
                sends.append([sha(f[1][1]) for f in files])
                assert sends[0]==json.loads(saved[prefix+'claim.json'])['photos']
                if fail:raise ConnectionError('mock') from ConnectionResetError()
                result=[dict(chat=group,message_id=i) for i in range(1,6)]
            return SimpleNamespace(status_code=200,json=lambda:dict(ok=True,result=result))
    def append(index,old,extra):
        assert not set(saved).intersection(extra)
        saved.update(extra)
    src=ast.parse(Path(__file__).with_name('swing_daily.py').read_text())
    src.body=[x for x in src.body if isinstance(x,ast.FunctionDef) and x.name in ('deliver','_deliver_saved')]
    env=dict(os=os,json=json,sha=sha,require=check,datetime=datetime,KST=timezone.utc,DAY='20261224',
        pins=['inputs','results'],read=lambda n:saved,unpack=lambda data:data,append=append,
        official=SimpleNamespace(guard=lambda n:None,encoded=lambda v:json.dumps(v).encode()))
    import re
    env['re']=re
    exec(compile(src,'swing_daily.py','exec'),env)
    fake=SimpleNamespace(Session=Session,adapters=SimpleNamespace(HTTPAdapter=lambda max_retries:max_retries))
    with patch.dict(sys.modules,requests=fake),patch.dict(os.environ,SWING_DELIVERY='1',TELEGRAM_CHAT_ID=chat,TELEGRAM_BOT_TOKEN='dummy',SWING_RECONCILED_RETRY='20261224' if approved else ''):
        for _ in range(2):
            try:env['deliver']()
            except ValueError:pass
    assert len(sends)==int(approved and not mutate)
    if sends:
        o=json.loads(saved[prefix+'reconciled-retry/outcome.json'])
        assert o['status']==('REVIEW_REQUIRED_NO_AUTOMATIC_RESEND' if fail else 'DELIVERED')
        if fail:assert 'ConnectionResetError' in o['error_classes']
for args in [(False,False,False),(True,False,False),(True,True,False),(True,False,True)]:exercise(*args)
print('4 checks passed')
