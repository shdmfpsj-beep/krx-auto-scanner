"""Discover trusted snapshots and resume only missing market sessions."""
import hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
from datetime import datetime,timedelta,time
from zoneinfo import ZoneInfo

BRANCH='work/chat-ultimate-handoff-20261214'
BASE='repos/shdmfpsj-beep/krx-auto-scanner/actions/'
KST=ZoneInfo('Asia/Seoul')
seed='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'

def target(now,sessions):
    local=now.astimezone(KST)
    eligible=[d for d in sessions if datetime.strptime(d,'%Y%m%d').replace(tzinfo=KST,hour=8)+timedelta(days=1)<=local]
    day=max(eligible)
    return day,min(d for d in sessions if d>day)

def api(path):
    return subprocess.check_output(['gh','api',BASE+path])

def download(a):
    key=str(int(a['id']))
    path=Path(key+'.zip')
    digest=a['digest']
    if a['expired'] or not digest.startswith('sha256:'): raise ValueError('artifact metadata')
    if not path.exists(): path.write_bytes(api('artifacts/'+key+'/zip'))
    h=hashlib.sha256(path.read_bytes()).hexdigest()
    if digest!='sha256:'+h or (key=='17200497416' and h!=seed): raise ValueError('digest '+key)
    return path,h

def origins(day):
    from recover_official_panel import inspect
    from c3_source_archive import ENDPOINTS,expected_sessions
    archives=[]
    needed={(d,e) for d in expected_sessions(day) for e in ENDPOINTS.values()}
    for page in range(1,101):
        items=json.loads(api(f'artifacts?per_page=100&page={page}'))['artifacts']
        for a in items:
            if a['expired']: continue
            run=a.get('workflow_run') or {}
            branch=run.get('head_branch')
            main=branch=='main' and a['name']=='c3-top5-daily-classic-per-stock'
            own=branch==BRANCH and a['name'].startswith(('chat-krx-no-send-','ultimate-source-'))
            if not (main or own): continue
            info=json.loads(api('runs/'+str(run['id'])))
            if info['event']=='pull_request' or info['head_repository']['full_name']!=os.environ['GITHUB_REPOSITORY']: continue
            if info['path'].split('/')[-1] not in (['c3_top5_daily_telegram.yml'] if main else ['chat_krx_incremental.yml','ultimate_daily_v2.yml']): continue
            path,h=download(a)
            with zipfile.ZipFile(path) as z:
                if 'receipt.json' not in z.namelist(): continue
                r=json.loads(z.read('receipt.json'))
                origin=r.get('asof')
                if not origin or origin>day: continue
                if main and r.get('stage') not in ('TECHNICAL_PREVIEW_COMPLETE','DATA_COLLECTION'): continue
                complete=r.get('stage')=='TECHNICAL_PREVIEW_COMPLETE' if main else r['status']=='COMPLETE'
                prefix='krx_source/' if main and complete else 'krx_live_attempt/'
                if not any(n.startswith(prefix) for n in z.namelist()): continue
            _,slots=inspect(path,h,prefix,origin,work_checkpoint=own)
            if not needed.intersection(slots): continue
            kind=('work_' if own else '')+('complete' if complete else 'partial')
            archives.append((kind,origin,h,str(a['id']),str(path)))
            needed.difference_update(slots)
            if not needed or complete:
                if needed and min(d for d,e in needed)<=origin: raise ValueError('unexpected gap')
                return archives
        if len(items)<100: break
    raise ValueError('No verified base. Full collection disabled.')

def main():
    import exchange_calendars as xc
    from c3_source_archive import LiveKRX,write
    from nextgen_resume_source import collect_resumed
    now=datetime.now(KST)
    cal=xc.get_calendar('XKRX',start=str(now.date()-timedelta(days=160)),end=str(now.date()+timedelta(days=30)))
    day,nxt=target(now,[s.strftime('%Y%m%d') for s in cal.sessions])
    expiry=cal.session_close(datetime.strptime(nxt,'%Y%m%d').date().isoformat()).tz_convert('Asia/Seoul').isoformat()
    if day <= "20261217": raise ValueError("Frozen research already complete")
    archives=origins(day)
    print(day,expiry,archives,flush=True)
    write('scope.json',dict(asof=day,expiry=expiry))
    first=archives[0]
    if first[0]=='work_complete' and first[1]==day:
        Path('raw.zip').write_bytes(Path(first[4]).read_bytes())
        with open(os.environ['GITHUB_OUTPUT'],'a') as f: print('reuse='+first[3],file=f)
        return
    if day=="20261218": raise ValueError("Existing Dec18 archive required")
    root=Path('evidence')
    diagnostics={'requests':[]}
    def defer(_): raise ValueError('KRX_TRANSPORT_RETRY_DEFERRED')
    live=LiveKRX(os.getenv('KRX_AUTH_KEY',''),root/'krx_live_attempt',diagnostics,pause=defer)
    status='PARTIAL'
    try:
        _,proof=collect_resumed(day,root,archives,now,live)
        print(proof['reused'],proof['requested'])
        status='COMPLETE'
    finally:
        write(root/'receipt.json',dict(schema='C3_WORK_KRX_CHECKPOINT_V1',asof=day,status=status,run_id=os.environ['GITHUB_RUN_ID'],run_attempt=os.environ['GITHUB_RUN_ATTEMPT'],delivery_authorized=False,regular_session_certified=False,corporate_actions_certified=False,trade_approved=False))

if __name__=='__main__': main()
