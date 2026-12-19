"""Reuse verified outputs from the development workflow, including failed runs."""
import json,os,zipfile
from pathlib import Path
from source import api,download,BRANCH

def candidates(prefix):
    for page in range(1,6):
        items=json.loads(api(f'artifacts?per_page=100&page={page}'))['artifacts']
        for a in items:
            run=a.get('workflow_run') or {}
            if a['expired'] or run.get('head_branch')!=BRANCH or not a['name'].startswith(prefix): continue
            info=json.loads(api('runs/'+str(run['id'])))
            if info['path']!='.github/workflows/ultimate_daily_v2.yml' or info['event'] not in ('push','workflow_dispatch'): continue
            if info['head_repository']['full_name']!=os.environ['GITHUB_REPOSITORY']: continue
            path,_=download(a)
            with zipfile.ZipFile(path) as z:
                if z.testzip() or len(z.namelist())!=len(set(z.namelist())): raise ValueError('corrupt cache')
                yield a['id'],z,run['id']
        if len(items)<100: break

def hit(key,run_id):
    with open(os.environ['GITHUB_OUTPUT'],'a') as f: print('cached='+str(key),file=f)
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            url='https://github.com/'+os.environ['GITHUB_REPOSITORY']+'/actions/runs/'+str(run_id)+'/artifacts/'+str(key)
            print(f'기존 결과 재사용 · [{key}]({url})',file=f)
    print('REUSED_ARTIFACT',key)
    return True

def technical(day,pin):
    for key,z,run_id in candidates('ultimate-technical-'):
        pool=json.loads(z.read('qualified_chart_pool.json'))
        if (pool['asof'],pool['source_id'])!=(day,pin): continue
        meta=json.loads(z.read('summary.json'))
        if meta['source_sha256']!=pin or meta['trade_approved'] is not False or meta['delivery_authorized'] is not False: raise ValueError('unsafe pool')
        Path('tech').mkdir(exist_ok=True)
        for name in ('qualified_chart_pool.json','summary.json'):
            Path('tech',name).write_bytes(z.read(name))
        return hit(key,run_id)
    return False

def completed(ctx):
    for key,z,run_id in candidates('ultimate-mobile-'):
        old=json.loads(z.read('intake.json'))
        if old!=ctx: continue
        result=json.loads(z.read('actual_classification.json'))
        if result['trade_approved'] is not False or result['delivery_authorized'] is not False: raise ValueError('unsafe output')
        if result['asof']!=ctx['asof'] or result['source_sha256']!=ctx['source_sha256']: raise ValueError('source mismatch')
        if json.loads(z.read('mobile/audit.json'))['missing']: raise ValueError('missing chart')
        if z.read('mobile/mobile.html').count(b'data:image/png;base64,')!=len(ctx['rows']): raise ValueError('images')
        for row in ctx['rows']: z.getinfo('mobile/charts/'+row['code']+'.png')
        return hit(key,run_id)
    return False
