"""Matched pre/post growth comparison. Observations are not trade P&L."""
import hashlib,json,sys,zipfile
from pathlib import Path
from collections import Counter
from statistics import mean
DAY='20261218'
def load(path,digest):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest: raise ValueError('unexpected baseline')
    with zipfile.ZipFile(path) as z:
        r=json.loads(z.read('actual_classification.json'))
    assert r['asof']==DAY and not r['trade_approved']
    return {x['code']:x for x in r['candidate_disposition']}

def compare(old,new,prices):
    audit=json.loads(Path(__file__).with_name('cohort_20261218.json').read_bytes())
    plan=audit['observation']
    a=load(old,audit['actual']['artifact_sha256'])
    b=load(new,'313437768d5ddfceb244c9e7fb7e86a0964d60ff87f6cf3d791dd3f74e6fa1e0')
    assert set(a)=={k for k,v in plan['codes'].items() if v['group']=='TECHNICAL'}
    assert set(b)==set(plan['codes'])
    assert all(b[k]['close']==plan['codes'][k]['close'] for k in b)
    shared=('close','band','stop','r1','r2')
    assert all(a[k][f]==b[k][f] for k in a for f in shared)
    out=dict(matched=len(a),additional=len(b)-len(a),bucket_changes=[k for k in a if a[k]['bucket']!=b[k]['bucket']],
             added_buckets=Counter(b[k]['bucket'] for k in b.keys()-a.keys()),same_price_plan=True,
             growth_added=sum(b[k]['research_score']['components']['growth'] is not None and a[k]['research_score']['components']['growth'] is None for k in a),
             strategy_pnl=None,close_observations={})
    with zipfile.ZipFile(prices) as z:
        manifest=json.loads(z.read('krx_source_manifest.json'))
        days=manifest['session_dates']
        assert days==sorted(set(days)) and DAY in days
        for n,iso in plan['horizons'].items():
            dt=iso.replace('-','')
            if dt>days[-1]:
                out['close_observations'][n]='NOT_MATURED'
                continue
            if days[days.index(DAY)+int(n)]!=dt: raise ValueError('calendar mismatch')
            closes={}
            for ep in ['stk','ksq']:
                path=f'krx_live_attempt/{ep}_bydd_trd_{dt}'
                raw=z.read(path+'.json')
                assert hashlib.sha256(raw).hexdigest()==json.loads(z.read(path+'.meta.json'))['sha256']
                for row in json.loads(raw)['OutBlock_1']:
                    code=row['ISU_CD']
                    if code in b:
                        assert row['BAS_DD']==dt and code not in closes
                        closes[code]=int(row['TDD_CLSPRC'].replace(',',''))
            if set(closes)!=set(b) or min(closes.values())<=0: raise ValueError('incomplete close cohort')
            out['close_observations'][n]={label:round(100*mean(closes[k]/b[k]['close']-1 for k in keys),4) for label,keys in [('technical',a),('added',b.keys()-a.keys()),('combined',b)]}
    return out
if __name__=='__main__': print(json.dumps(compare(*sys.argv[1:]),indent=2))
