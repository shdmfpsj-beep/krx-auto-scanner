"""Read-only split artifact intake; no execution or delivery authorization."""
import hashlib,json,zipfile,argparse
from pathlib import Path
def read_zip(path,pin):
    with open(path,'rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=pin: raise ValueError('SHA mismatch')
    z=zipfile.ZipFile(path)
    if z.testzip() or len(set(z.namelist()))!=len(z.namelist()): raise ValueError('ZIP integrity')
    return z
def run(raw,technical,growth,join,out):
    day='20261217'
    pin='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
    tp='74e5b760517d91ef526684adb7d72c279f974808d00bbc1aa235f4012f1099d3'
    g=json.loads(Path(growth).read_text()); j=json.loads(Path(join).read_text())
    for x in (g,j):
        if x['asof']!=day or x['source_sha256']!=pin or x['source_artifact']!=17200497416 or x['trade_approved'] is not False or x['delivery_authorized'] is not False: raise ValueError('source scope')
    if j['technical_artifact']!=17206736553 or j['technical_artifact_sha256']!=tp: raise ValueError('technical scope')
    with read_zip(raw,pin) as z,read_zip(technical,tp) as t:
        pool=json.loads(t.read('qualified_chart_pool.json'))
        if pool['asof']!=day: raise ValueError('pool date')
        native={x['code']:x for x in pool['candidates']}
        grow={x['code']:x for x in g['rows']}
        joined={x['code']:x for x in j['rows']}
        if len(native)!=len(pool['candidates']) or len(grow)!=len(g['rows']) or len(joined)!=len(j['rows']) or set(joined)!=set(native)|set(grow): raise ValueError('join mismatch')
        prices={}
        for name in z.namelist():
            if name.startswith('krx_live_attempt/') and name.endswith('_'+day+'.json'):
                for row in json.loads(z.read(name))['OutBlock_1']:
                    code=row['ISU_CD']
                    if code in prices: raise ValueError('duplicate market code')
                    prices[code]=int(str(row['TDD_CLSPRC']).replace(',',''))
        rows=[]
        for code in sorted(joined):
            p=native.get(code); q=grow.get(code); close=prices[code]
            for x in (p,q):
                if x is not None and x['close']!=close: raise ValueError('close mismatch '+code)
            rows.append(dict(code=code,close=close,technical=p,growth=q,join=joined[code]))
    result=dict(asof=day,source_sha256=pin,technical_sha256=tp,rows=rows,decision='HOLD',classification_executed=False,trade_approved=False,delivery_authorized=False)
    Path(out).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k in ('raw','technical','growth','join','out'): a.add_argument(k)
    run(**vars(a.parse_args()))
