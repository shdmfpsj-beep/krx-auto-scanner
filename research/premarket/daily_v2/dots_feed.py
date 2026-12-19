"""Read data blobs only, at a single DOTS revision. Never execute branch code."""
import hashlib,json,subprocess,base64
from pathlib import Path
from urllib.parse import quote

def api(endpoint):
    return json.loads(subprocess.check_output(['gh','api','repos/shdmfpsj-beep/krx-auto-scanner/'+endpoint]))

def sync(day,raw_id,pin,tech_id,fetch=api):
    commit=fetch('commits/'+quote('research/premarket-swing-20261203',safe=''))
    tree=commit['commit']['tree']['sha']
    for folder in ('research','premarket'):
        listing=fetch('git/trees/'+tree)
        if listing.get('truncated'): raise ValueError('incomplete directory')
        tree=next(x['sha'] for x in listing['tree'] if x['path']==folder and x['type']=='tree')
    directory=fetch('git/trees/'+tree)
    if directory.get('truncated'): raise ValueError('partial DOTS directory')
    files={x['path']:x['sha'] for x in directory['tree'] if x['mode']=='100644'}
    updates={}
    for name in ('growth_overlay','official_sector'):
        filename=f'dots_{name}_{day}.json'
        if filename not in files: continue
        sha=files[filename]
        raw=base64.b64decode(fetch('git/blobs/'+sha)['content'])
        if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=sha: raise ValueError('DOTS blob integrity')
        x=json.loads(raw)
        if (x['asof'],x['source_artifact'],x['source_sha256'])!=(day,raw_id,pin): raise ValueError('DOTS price scope')
        if name=='growth_overlay' and x['technical_artifact']!=tech_id: raise ValueError('DOTS technical scope')
        if x['trade_approved'] is not False or x['delivery_authorized'] is not False: raise ValueError('unexpected approval')
        updates[filename]=raw
        print('DOTS_INPUT',commit['sha'],filename,sha,len(x['rows']))
    for f,raw in updates.items():
        target=Path('research/premarket')/f
        if not target.exists() or target.read_bytes()!=raw: target.write_bytes(raw)
    return list(updates)

if __name__=='__main__':
    sync('20261218',17293847010,'deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988',17293647445)
