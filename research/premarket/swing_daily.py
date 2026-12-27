import re,zipfile,io,hashlib
def trim(blob,old):
    out=io.BytesIO()
    prefix='krx_source/' if old else 'krx_live_attempt/'
    with zipfile.ZipFile(io.BytesIO(blob)) as src,zipfile.ZipFile(out,'w') as dest:
        for name in sorted(src.namelist()):
            if re.fullmatch(prefix+r'(stk|ksq)_bydd_trd_[0-9]{8}\.json',name) or (not old and name=='krx_source_manifest.json'):
                dest.writestr(zipfile.ZipInfo(name),src.read(name))
    return out.getvalue()
import os,sys,json,subprocess,urllib.request,urllib.parse
from pathlib import Path
from swing_roll import *
import swing_official as official
import swing_cards as cards
from swing_recovery import missing_sessions, recover_sessions, retry_read
root=Path(os.environ.get('RUNNER_TEMP','.'))
pins={'SWING_INPUTS_DAILY.zip':'189c2b0834ef7b83524affa0c59dbfb6aba276465a19e1e5a0d74d3690b2f111','SWING_RESULTS_DAILY.zip':'ed7b74391b640413e03a35a241dcb95f9c1bc101ec2269b3bb8c00b924458a94'}
service='v3-drive-reader@ultimate-v3-7e80f19694be.iam.gserviceaccount.com'
seeds={17393842468:(BASE,'0cd5c20500f1aa8440152c0f91680e30a35a257251ac5a7f8b7f347f77606c5d'),14980471712:('33d731603d2f2f167003bbeed9ae9a625ab36d5c6b210f48bb1acdf9371dc77b','0f0fa87ff9cfb92a91d0cfcf229d6e865983aaaf8e5f2d2323d0f5f775342cad')}
initial={'SWING_RAW_20261221.zip':'1ba30bdd84979482ae1a9b14c637339a469b34f5cfb761d3cc93b323c7f4ceb9','KRX_session_20261221.zip':'08e5ec59439a143524c5a77ecaeb580956ea800bbfec014a46270ac6fcaa8115','KRX_12025_delta_20261221.zip':'3d9c1391c02fb42294edf41bb98c3712b9972ce51f29c7a9c2f45d254145b155'}
class Locked(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def drive(path,data=None):
    request=urllib.request.Request('https://www.googleapis.com/'+path,data=data,method='PATCH' if data else 'GET',headers={'Authorization':'Bearer '+os.environ['DRIVE_TOKEN'],'Content-Type':'application/zip'})
    def once():
        with urllib.request.build_opener(Locked).open(request,timeout=35) as f:return f.read()
    return once() if data is not None else retry_read(once)
def locate(name):
    q=urllib.parse.urlencode(dict(q=f"trashed=false and name='{name}'",fields='nextPageToken,files(id,sha256Checksum)'))
    listing=json.loads(drive('drive/v3/files?'+q))
    item,=listing['files']
    fid=item['id']
    require(not listing.get('nextPageToken') and re.fullmatch('[a-zA-Z0-9_-]+',fid))
    path='drive/v3/files/'+fid
    if name in pins:
        require(sha(fid.encode())==pins[name])
        m=json.loads(drive(path+'?fields=permissions(type,role,emailAddress),capabilities(canEdit)'))
        perms=m['permissions']
        require(m['capabilities']['canEdit'] and len(perms)==2 and all(p['type']=='user' for p in perms))
        require(any(p['role']=='owner' for p in perms) and any(p['role']=='writer' and p['emailAddress']==service for p in perms))
    return path,item['sha256Checksum']
def read(name):
    path,digest=locate(name)
    data=drive(path+'?alt=media')
    require(sha(data)==digest)
    return data
def unpack(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(len(z.namelist())==len(set(z.namelist())))
        return {n:z.read(n) for n in z.namelist()}
def append(index,old,extra):
    name=list(pins)[index]
    path,digest=locate(name)
    require(sha(old)==digest)
    files=unpack(old)
    for n,b in extra.items():
        if n in files:require(files[n]==b)
    if set(extra)-files.keys():
        data=zipped({**files,**extra})
        require(locate(name)==(path,digest))
        drive('upload/'+path+'?uploadType=media&fields=id',data)
        require(locate(name)==(path,sha(data)))
    print('Private archive verified',index,len(set(files)|set(extra)))
def gh(path):
    return subprocess.run(['gh','api','repos/shdmfpsj-beep/krx-auto-scanner/'+path],capture_output=True,check=True).stdout
def window(now):
    import exchange_calendars as xc
    cal=xc.get_calendar('XKRX')
    local=now.astimezone(KST)
    require(8<=local.hour and (local.hour,local.minute)<(15,30))
    ds=cal.sessions_in_range('2026-12-18',local.strftime('%Y-%m-%d')).strftime('%Y%m%d').tolist()
    require(ds[:2]==['20261218','20261221'] and ds[-1]==local.strftime('%Y%m%d') and len(ds)>=3)
    return ds[1:-1],ds[-1]
def prepare():
    import exchange_calendars as xc
    now=datetime.now(KST)
    if not xc.get_calendar('XKRX').is_session(now.strftime('%Y-%m-%d')):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('trading=false',file=f)
        print('SWING non-trading day')
        return
    days,trading=window(now)
    with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('trading=true',file=f)
    (root/'days.json').write_text(json.dumps(days))
    with open(os.environ['GITHUB_ENV'],'a') as f:
        print('SWING_SESSION='+days[-1],file=f)
        print('SWING_TRADING='+trading,file=f)
    print('SWING session',days[-1],'valid on',trading)
def load_inputs():
    raw=read(list(pins)[0])
    (root/'old.zip').write_bytes(raw)
    data=unpack(raw)
    if not data:
        for aid,(h,d) in seeds.items():
            blob=gh('actions/artifacts/'+str(aid)+'/zip')
            require(sha(blob)==h)
            data[str(aid)]=trim(blob,aid==14980471712)
        for name,h in initial.items():data[name]=read(name)
    for aid,(h,d) in seeds.items():require(sha(data[str(aid)])==d)
    for n,h in initial.items():require(sha(data[n])==h)
    days=json.loads((root/'days.json').read_bytes())
    require(DAY==days[-1])
    missing=missing_sessions(days,data)
    (root/'missing-days.json').write_text(json.dumps(missing))
    print('SWING missing sessions',len(missing))
    (root/'cache.zip').write_bytes(zipped(data))
    b=read('V3_private_20261218.zip')
    require(sha(b)=='b93329e6102bc9757e4ac07adab757c4c6b0a07cf096e936f1605ed7c83b3bca')
    (root/'baseline.zip').write_bytes(b)
    with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('missing='+str(bool(missing)).lower(),file=f)
def names(d):return ['SWING_RAW_'+d+'.zip','KRX_session_'+d+'.zip','KRX_12025_delta_'+d+'.zip']
def collect_one():
    from c3_source_archive import LiveKRX
    official.guard(datetime.now(KST))
    require(os.environ.get('SWING_ALLOW_NEW_SESSION')=='1')
    require(not any(n in unpack((root/'cache.zip').read_bytes()) for n in names(DAY)))
    official.obtain(root,[0,1])
    krx=LiveKRX(os.environ['KRX_AUTH_KEY'],root,dict(requests=[]))
    files={}
    for e in ENDPOINTS.values():
        krx.fetch(DAY,e)
        name=e+'_'+DAY+'.json'
        files[name]=(root/name).read_bytes()
    data=zipped(files)
    inputs=official.bind(root,current(data),sha(data),datetime.now(KST))
    require(set(inputs)==set(NAMES[:2]))
    (root/'delta.zip').write_bytes(zipped({names(DAY)[0]:data,**inputs}))
def collect():
    # Per-date subprocess isolates the existing dated KRX adapter globals.
    # No historical result rendering or delivery is invoked.
    import tempfile
    official.guard(datetime.now(KST))
    require(os.environ.get('SWING_ALLOW_NEW_SESSION')=='1')
    days=json.loads((root/'days.json').read_bytes())
    data=unpack((root/'cache.zip').read_bytes())
    require(missing_sessions(days,data)==json.loads((root/'missing-days.json').read_bytes()))
    require(not (root/'delta.zip').exists())
    def fetch_one(day):
        with tempfile.TemporaryDirectory(dir=root,prefix='swing-recover-'+day+'-') as tmp:
            folder=Path(tmp)
            (folder/'cache.zip').write_bytes(zipped({}))
            env={**os.environ,'RUNNER_TEMP':tmp,'SWING_SESSION':day}
            subprocess.run([sys.executable,str(Path(__file__).resolve()),'collect-one'],
                           env=env,check=True,timeout=150)
            return unpack((folder/'delta.zip').read_bytes())
    def checkpoint(files):
        p=root/'delta.checkpoint'
        p.write_bytes(zipped(files))
        p.replace(root/'delta.zip')
        print('SWING verified recovery components',len(files))
    recover_sessions(days,data,fetch_one,checkpoint,limit=2)

def analyze():
    now=datetime.now(KST)
    official.guard(now)
    days=json.loads((root/'days.json').read_bytes())
    data=unpack((root/'cache.zip').read_bytes())
    if (root/'delta.zip').exists():data.update(unpack((root/'delta.zip').read_bytes()))
    require(not missing_sessions(days,data))
    baseline=(root/'baseline.zip').read_bytes()
    base=data['17393842468']
    with zipfile.ZipFile(io.BytesIO(base)) as z:
        m=json.loads(z.read('krx_source_manifest.json'))
        original=m['session_dates']
        require(original[-1]=='20261218' and m['verification']['valid'] is True)
        dates=(original+days)[-60:]
    with zipfile.ZipFile(io.BytesIO(baseline)) as z:
        prior=json.loads(z.read('V3_session_classification_20261218.json'))
    hist=recent_history(lambda path:json.loads(gh(path)),dates,prior,original)
    raw=data[names(DAY)[0]]
    inputs={n:data[n] for n in NAMES[:2]}
    inputs[NAMES[2]]=observation_snapshot(current(raw),inputs,dates,now,sha(raw),hist,prior)
    chain=[(day,*(data[n] for n in names(day))) for day in days[:-1]]
    records,stats=standalone(base,raw,baseline,inputs,now,chain)
    official.dated_notes(records,cards.EVENTS,root)
    def fetch(aid):return data[str(aid)]
    weekly=[]
    if len(days)>=60:
        # Add overlapping 60-session windows to bridge the original weekly source.
        with zipfile.ZipFile(io.BytesIO(base)) as z:
            for offset in range(40,len(days),40):
                chunk=(original+days[:offset])[-60:]
                parts={'krx_source_manifest.json':json.dumps(dict(session_dates=chunk))}
                for day in chunk:
                    for e in ENDPOINTS.values():
                        key=e+'_'+day+'.json'
                        path='krx_live_attempt/'+key
                        parts[path]=z.read(path) if day in original else unpack(data[names(day)[0]])[key]
                block=zipped(parts)
                data[str(offset)]=block
                weekly.append(dict(asof=chunk[-1],market_artifact=offset,market_sha256=sha(block)))
    cards.extend_weekly(records,fetch,weekly)
    out=root/'cards'
    out.mkdir()
    cards.preview(records,stats,DAY,out)
    files={DAY+'/'+p.name:p.read_bytes() for p in out.glob('*.png')}
    expected={r['code'] for r in records if r['technical_rank'] or r['selected']}
    require(len(files)==len(expected)<=10)
    require({p.stem.rsplit('_',1)[-1] for p in out.glob('*.png')}==expected)
    require(sum(bool(r['selected']) for r in records)==stats['top']<=5)
    files[DAY+'/review.json']=official.encoded(dict(asof=DAY,expiry=END.isoformat(),stats=stats,orders_enabled=False,trade_approved=False,delivery_authorized=False,
        candidates=[{k:r[k] for k in ('code','name','technical_rank','total','why','selected','native_notes','signal_valid_until')} for r in records if r['technical_rank'] or r['selected']],
        audit=[{k:r.get(k) for k in ('code','name','technical_rank','total','parts','why','selected','native_notes','signal_valid_until','confirmed_entry','technical_blocks','state','low','high','stop','risk_pct','targets','evidence','windows','sector_diagnostics')} for r in records if not r['technical_blocks']]))
    (root/'result.zip').write_bytes(zipped(files))
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:print(DAY,'· 기술 후보',stats['technical_top'],'· 실전 검토',stats['top'],'· 발송 0',file=f)
def save():
    cache=unpack((root/'cache.zip').read_bytes())
    if (root/'delta.zip').exists():cache.update(unpack((root/'delta.zip').read_bytes()))
    append(0,(root/'old.zip').read_bytes(),cache)
    if not (root/"result.zip").exists():return
    new=unpack((root/'result.zip').read_bytes())
    old=read(list(pins)[1])
    saved=unpack(old)
    key=DAY+'/review.json'
    if os.environ.get('SWING_VALIDATION')=='1':
        prefix='validation/all-eligible-v2/'+str(os.environ['GITHUB_RUN_ID'])+'/'
        append(1,old,{prefix+k:v for k,v in new.items()})
        return
    if key in saved:
        # Same inputs may acquire new headlines. Keep the first verified day intact.
        review=json.loads(saved[key])
        require(review['asof']==DAY and review['expiry']==END.isoformat())
        require(review['candidates']==json.loads(new[key])['candidates'])
        require({k for k in saved if k.startswith(DAY+'/')}==set(new))
        print('Reused saved day without replacement',DAY)
    else:
        append(1,old,new)
def deliver():
    # Separate SWING receipt namespace; never retry an uncertain send.
    import unicodedata
    require(os.environ.get('SWING_DELIVERY')=='1')
    official.guard(datetime.now(KST))
    old=read(list(pins)[1])
    saved=unpack(old)
    key=DAY+'/review.json'
    review=json.loads(saved[key])
    require(review['asof']==DAY and datetime.now(KST)<datetime.fromisoformat(review['expiry']))
    require(review['orders_enabled'] is False and review['trade_approved'] is False)
    token=os.environ['TELEGRAM_BOT_TOKEN']
    chat=os.environ['TELEGRAM_CHAT_ID']
    require(bool(token) and re.fullmatch(r'-?[0-9]{4,20}',chat))
    prefix='delivery/swing-charts/'+DAY+'-'+sha(chat.encode())[:16]+'/'
    if prefix+'claim.json' in saved:
        if os.environ.get('SWING_RECONCILED_RETRY')==DAY and json.loads(saved.get(prefix+'outcome.json',b'{}')).get('status')=='REVIEW_REQUIRED_NO_AUTOMATIC_RESEND':
            prefix+='reconciled-retry/'
        if prefix+'claim.json' in saved:
            receipt=json.loads(saved.get(prefix+'outcome.json',b'{}'))
            if receipt.get('status')=='DELIVERED':
                print('SWING delivery ALREADY_DELIVERED')
                return
            print('SWING delivery REVIEW_REQUIRED: existing claim without confirmed delivery')
            raise ValueError('DELIVERY_RECONCILIATION_REQUIRED')
    import requests
    with requests.Session() as session:
        session.mount("https://", requests.adapters.HTTPAdapter(max_retries=0))
        _deliver_saved(session,old,saved,review,key,token,chat,prefix)

def _deliver_saved(session,old,saved,review,key,token,chat,prefix):
    import unicodedata
    def api(method,payload,files=None):
        response=session.post('https://api.telegram.org/bot'+token+'/'+method,data=payload,files=files,timeout=(90,90) if files else (10,65),allow_redirects=False)
        obj=response.json()
        if response.status_code!=200 or obj.get('ok') is not True:
            print('Telegram rejected',method,response.status_code,obj.get('error_code'))
            raise ValueError('TELEGRAM_API_REJECTED')
        return obj['result']
    group=api('getChat',{'chat_id':chat})
    require(str(group['id'])==chat and group['type'] in ('group','supergroup') and ''.join(unicodedata.normalize('NFKC',group['title']).split())=='강현AI')
    picks=sorted([r for r in review['candidates'] if r['technical_rank'] or r['selected']],key=lambda r:(not r['selected'],r['technical_rank'] or 999,r['code']))
    require(sum(bool(r['selected']) for r in picks)==review['stats']['top']<=5)
    require(sum(bool(r['technical_rank']) for r in picks)==review['stats']['technical_top']<=5 and len(picks)<=10)
    photos=[]
    for row in picks:
        matches=[v for k,v in saved.items() if k.startswith(DAY+'/') and k.endswith('_'+row['code']+'.png')]
        require(len(matches)==1)
        photos.append(matches[0])
    claim=dict(asof=DAY,review_sha256=sha(saved[key]),photos=[sha(p) for p in photos],automatic_resend_allowed=False)
    if prefix.endswith('reconciled-retry/'):
        prev=json.loads(saved[prefix.removesuffix('reconciled-retry/')+'claim.json'])
        require(all(prev[k]==claim[k] for k in ('asof','review_sha256','photos')))
        require(prefix+'outcome.json' not in saved)
    append(1,old,{prefix+'claim.json':official.encoded(claim)})
    try:
        if not photos:
            messages=[api('sendMessage',{'chat_id':chat,'text':DAY+' 기준 강현AI PRO SWING\nCASH · 실전 후보 0종목\n기술적 TOP '+str(review['stats']['technical_top'])+'종목 · 진입 조건 충족 대기'})]
        elif len(photos)==1:
            messages=[api('sendPhoto',{'chat_id':chat},[('photo',('swing.png',photos[0],'image/png'))])]
        else:
            messages=api('sendMediaGroup',{'chat_id':chat,'media':json.dumps([{'type':'photo','media':'attach://p'+str(i)} for i in range(len(photos))])},[('p'+str(i),('swing'+str(i)+'.png',p,'image/png')) for i,p in enumerate(photos)])
        require(len(messages)==max(1,len(photos)) and all(str(m['chat']['id'])==chat and type(m['message_id']) is int and m['message_id']>0 for m in messages))
        require(len({m['message_id'] for m in messages})==len(messages))
        outcome=dict(status='DELIVERED',message_ids=[m['message_id'] for m in messages],photos=len(photos))
    except Exception as e:
        # Only type names. Exception strings and URLs may contain bot credentials.
        causes=[]
        pending=[e]
        while pending and len(causes)<6:
            item=pending.pop()
            if type(item).__name__ in causes:continue
            causes.append(type(item).__name__)
            pending.extend(v for v in (item.__cause__,item.__context__,*item.args) if isinstance(v,BaseException))
        print('Telegram send uncertain; no retry',len(photos),sum(map(len,photos)),causes)
        outcome=dict(status='REVIEW_REQUIRED_NO_AUTOMATIC_RESEND',error_type=type(e).__name__,error_classes=causes)
    append(1,read(list(pins)[1]),{prefix+'outcome.json':official.encoded(outcome)})
    print('SWING delivery',outcome['status'])
    require(outcome['status']=='DELIVERED')

if __name__=='__main__':
    try:
        {'prepare':prepare,'load':load_inputs,'collect':collect,'collect-one':collect_one,'analyze':analyze,'save':save,'deliver':deliver,
         'news':lambda:official.public_sources(root,datetime.now(KST))}[sys.argv[1]]()
    except Exception as e:
        import traceback
        print('SWING failed',sys.argv[1],type(e).__name__,[(Path(t.filename).name,t.lineno) for t in traceback.extract_tb(e.__traceback__)[-4:]])
        sys.exit(1)
