"""Isolated checkpoint exchange between runners. No production prefix or KRX access."""
import json,os,zipfile,hashlib
from datetime import datetime,timezone
from pathlib import Path
from source import api,download,BRANCH

day='20261218'
prefix='krx_live_attempt/'
missing='stk_bydd_trd_'+day
pin='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
def prepare():
    zpath,h=download(json.loads(api('artifacts/17293847010')))
    assert h==pin
    with zipfile.ZipFile(zpath) as z:
        r=json.loads(z.read('receipt.json'))
        r.update(status='PARTIAL',run_id=os.environ['GITHUB_RUN_ID'],fixture_only=True)
        out=Path('checkpoint')
        (out/prefix).mkdir(parents=True)
        (out/'receipt.json').write_text(json.dumps(r))
        for n in z.namelist():
            if n.startswith(prefix) and n.endswith('.json') and missing not in n:
                (out/prefix/Path(n).name).write_bytes(z.read(n))
        assert len(list((out/prefix).glob('*.json')))==238
        print('PRESERVED_119')
def resume():
    from nextgen_resume_source import collect_resumed
    for page in range(1,6):
        items=json.loads(api(f'artifacts?per_page=100&page={page}'))['artifacts']
        a=next((x for x in items if not x['expired'] and x['name']=='isolated-v2-checkpoint-119' and x['workflow_run']['head_branch']==BRANCH),None)
        if a: break
    assert a
    run=str(a['workflow_run']['id'])
    info=json.loads(api('runs/'+run))
    assert run!=os.environ['GITHUB_RUN_ID'] and info['path']=='.github/workflows/chat_checkpoint_exchange.yml'
    path,h=download(a)
    with zipfile.ZipFile(path) as z:
        r=json.loads(z.read('receipt.json'))
        assert r['fixture_only'] and r['run_id']==run and r['status']=='PARTIAL'
    base,sha=download(json.loads(api('artifacts/17293847010')))
    assert sha==pin
    # Supply the remaining pair from the verified prior capture, without re-dating it.
    with zipfile.ZipFile(base) as z,zipfile.ZipFile('remaining.zip','w') as one:
        one.writestr('receipt.json',json.dumps(r))
        for suffix in ('.json','.meta.json'):
            n=prefix+missing+suffix
            one.writestr(n,z.read(n))
    archives=[('work_partial',day,h,str(a['id']),str(path)),('work_partial',day,hashlib.sha256(Path('remaining.zip').read_bytes()).hexdigest(),'1','remaining.zip')]
    data,proof=collect_resumed(day,Path('restored'),archives,datetime.now(timezone.utc))
    assert proof['requested']==0 and len(data)==120
    with zipfile.ZipFile(base) as z:
        for n in z.namelist():
            if n.startswith(prefix) and n.endswith('.json'): assert (Path('restored')/n).read_bytes()==z.read(n)
    report=dict(producer=run,consumer=os.environ['GITHUB_RUN_ID'],checkpoint_id=a['id'],checkpoint_sha256=h,preserved=119,supplied_from_existing_zip=1,matched=120,live_requests=0,fixture_only=True)
    Path('exchange.json').write_text(json.dumps(report))
    print(report)
if __name__=='__main__':
    (prepare if Path(__file__).with_name('exchange.txt').read_text().strip()=='save' else resume)()
