import hashlib,json,os,sys,zipfile,subprocess,re,shutil
from pathlib import Path
from source import api,download
from datetime import datetime,timezone

def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def snapshot(key,path):
    a=json.loads(api('artifacts/'+str(int(key))))
    if a['id']!=int(key): raise ValueError('artifact id')
    data,h=download(a)
    if not Path(path).exists(): shutil.copyfile(data,path)
    if sha(path)!=h: raise ValueError('artifact mismatch')
    return h

def history(days):
    from work_krx_evidence import history_check,FOLDER,LEDGER
    repo=Path('history')
    prior=days[-21:-1]
    blocked=set()
    try:
        for path in (repo/FOLDER).glob('*.json'):
            d=path.stem
            if d not in prior: continue
            r=read(path)
            if r.get('status')!='RESERVED_BEFORE_SEND' or not isinstance(r.get('selected_codes'),list):
                raise ValueError('invalid reservation')
            if r['asof']!=d: raise ValueError('receipt date')
            blocked.update(r['selected_codes'])
        for x in read(repo/LEDGER)['positions'].values():
            p=x['plan']
            if str(p['selection_date']).replace('-','') in prior: blocked.add(p['ticker'])
        scope=dict(asof=days[-1],calendar_sessions=prior,blocked_codes=sorted(blocked))
        result=history_check(repo,os.environ['HISTORY_SHA'],datetime.now(timezone.utc),scope,blocked)
        return dict(result,sessions=prior,reservations=[x for x in prior if (repo/FOLDER/(x+'.json')).exists()])
    except (OSError,KeyError,ValueError,TypeError) as err:
        return dict(verified=False,reason=str(err)[:100])

def overlays(day,pin,key):
    base=Path('research/premarket')
    growth=base/f'dots_growth_overlay_{day}.json'
    sector=base/f'dots_official_sector_{day}.json'
    data=[]
    for path in (growth,sector):
        rows={}
        if path.exists():
            x=read(path)
            if (x['asof'],x['source_sha256'],x['source_artifact'])!=(day,pin,key) or x['trade_approved'] is not False or x['delivery_authorized'] is not False: raise ValueError('scope '+str(path))
            for row in x['rows']:
                c=row['code']
                if not re.fullmatch('[0-9A-Z]{6}',c) or c in rows: raise ValueError('duplicate or invalid')
                if path==sector:
                    if row.get('official') is not True or not row.get('source_url') or type(row.get('sector_evidence'))!=bool or not row.get('basis'): raise ValueError('sector evidence')
                rows[c]=row
        data.append(rows)
    return data

def main():
    scope=read('scope.json')
    day=scope['asof']
    key=int(os.environ['RAW_ID'])
    pin=snapshot(key,'raw.zip')
    if sys.argv[1]=='technical':
        from reuse import technical
        if technical(day,pin): return
        if day=="20261218": raise ValueError("Existing Dec18 technical pool required")
        from chat_incremental_technical import run
        run(Path('raw.zip'),pin,day,scope['expiry'],Path('tech'))
        return
    from c3_source_archive import expected_sessions
    tech=int(os.environ['TECH_ID'])
    tp=snapshot(tech,'tech.zip')
    with zipfile.ZipFile('tech.zip') as z:
        if z.testzip() or z.read('qualified_chart_pool.json')!=Path('tech/qualified_chart_pool.json').read_bytes(): raise ValueError('technical zip')
    pool=read('tech/qualified_chart_pool.json')
    if pool['asof']!=day or pool['source_id']!=pin: raise ValueError('pool identity')
    native={x['code']:x for x in pool['candidates']}
    if len(native)!=len(pool['candidates']): raise ValueError('duplicate native')
    from dots_feed import sync
    sync(day,key,pin,tech)
    grow,sectors=overlays(day,pin,key)
    if grow:
        from chat_finance_compat import WEIGHTS
        meta=read(f"research/premarket/dots_growth_overlay_{day}.json")
        if meta["technical_artifact"]!=tech or meta["weights"]!=WEIGHTS: raise ValueError("growth source or weights")
        if any(q.get("trade_approved") is not False or q.get("approved") is not False for q in grow.values()): raise ValueError("unexpected approval")
    from rolling import attach
    grow,expanded=attach(day,expected_sessions(day),native,grow)
    rows=[]
    for c in sorted(native.keys()|grow.keys()):
        p,q=native.get(c),grow.get(c)
        close=(p or q)['close']
        if any(x is not None and x['close']!=close for x in (p,q)): raise ValueError('close mismatch')
        rows.append(dict(code=c,close=close,technical=p,growth=q))
    h=history(expected_sessions(day))
    ctx=dict(**scope,expanded=expanded,source_artifact=key,source_sha256=pin,technical_artifact=tech,technical_sha256=tp,rows=rows,history=h,sectors=sectors,growth_status='AVAILABLE' if grow else 'DATA_PENDING',trade_approved=False,delivery_authorized=False)
    from dated_evidence import reference
    ref=reference(day,pin)
    if ref:ctx['dated_evidence']=ref
    Path('intake.json').write_text(json.dumps(ctx,ensure_ascii=False,allow_nan=False))
    from reuse import completed
    if completed(ctx): return
    import classify_daily
    classify_daily.run(ctx)
    with zipfile.ZipFile('classified.zip','w') as z: z.write('actual_classification.json')
    subprocess.run([sys.executable,str(Path(__file__).with_name('render_daily.py')),'raw.zip','classified.zip','mobile',day],check=True)
    from PIL import Image
    out=Path('mobile')
    assert (out/'mobile.html').read_text().count('data:image/png;base64,')==len(rows)
    for row in rows:
        with Image.open(out/'charts'/(row['code']+'.png')) as im: im.load()
    print(read('actual_classification.json')['decision'],day,len(rows),ctx['growth_status'],len(sectors),h.get('verified'))
if __name__=='__main__': main()
