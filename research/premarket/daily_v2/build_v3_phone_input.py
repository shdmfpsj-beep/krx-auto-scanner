"""V3 research-only mobile data input. Reads existing daily classification, never writes a trade.
python build_v3_phone_input.py class351.zip --input-sha256 HASH --asof 20261218 --view-at ISO_KST --out output.json
"""
import argparse, hashlib, json, math, re
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile
from collections import Counter

BUCKETS={'TOP A','TOP B','WATCH','REVIEW','EXCLUDED'}
WEIGHTS={'structure':35,'growth':25,'sector':20,'turnover':15,'relative_strength':5}

def timestamp(value):
    try:
        d=datetime.fromisoformat(value)
        if d.tzinfo is not None: return d
    except (TypeError,ValueError): pass
    return None

def number(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0

def levels(low,high,stop,r1,r2,expiry):
    if not all(number(v) for v in (low,high,stop,r1)): return None
    if not (stop<low<=high<r1 and (high-stop)*100<=5*high): return None
    if r2 is not None and (not number(r2) or r2<=r1): return None
    return dict(low=low,high=high,stop=stop,r1=r1,r2=r2,expiry=expiry,
        upper_risk_pct=round(100*(high-stop)/high,4),upper_to_r1_pct=round(100*(r1/high-1),4))

def make(data,asof,view,input_sha):
    if not re.fullmatch(r'\d{8}',asof) or data['asof']!=asof: raise ValueError('session mismatch')
    if type(data.get('source_artifact')) is not int or not re.fullmatch('[a-f0-9]{64}',data.get('source_sha256','')):
        raise ValueError('source provenance missing')
    scope_expiry=timestamp(data.get('expiry'))
    if not scope_expiry: raise ValueError('scope expiry missing')
    if view.date()<datetime.strptime(asof,'%Y%m%d').date(): raise ValueError('view before signal day')
    rows=[]; seen=set()
    for r in data['candidate_disposition']:
        c=r['code']; bucket=r['bucket']; close=r.get('close')
        if c in seen or not re.fullmatch('[0-9A-Z]{6}',c) or bucket not in BUCKETS or not number(close):
            raise ValueError('invalid candidate')
        seen.add(c)
        points=(r.get('research_score') or {}).get('components',{})
        if any(v is not None and (type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=WEIGHTS[k]) for k,v in points.items()):
            raise ValueError('invalid score')
        g=(r.get('source_growth') or {}).get('reference_geometry') or {}
        ref=levels(*(g.get(k) for k in ('low','high','stop','r1','r2','expiry')))
        if ref:
            ref['label']='REFERENCE_ONLY'
            ends=timestamp(ref['expiry'])
            ref['stale']=not ends or view>=min(ends,scope_expiry)
        band=r.get('band'); plan=None
        formal=levels(*band,r.get('stop'),r.get('r1'),r.get('r2'),r.get('entry_valid_until')) if isinstance(band,list) and len(band)==2 else None
        e=timestamp(r.get('entry_valid_until'))
        if (formal and e and view<min(e,scope_expiry) and data.get('source_complete') is True
            and data.get('signal_active') is True and data.get('duplicate_scope_verified') is True
            and r.get('duplicate_clear_20d') is True and r.get('bucket') in ('TOP A','TOP B') and not r.get('veto_reasons')
            and formal['low']<=close<=formal['high']):
            plan=formal
        rows.append(dict(code=c,name=r['name'],close=close,bucket=bucket,plan=plan,reference=ref,
            candidate_reasons=r.get('native_reasons') or [],attention_reasons=r.get('technical_reasons') or [],veto_reasons=r.get('veto_reasons') or [],
            observed_scores={k:points.get(k) for k in WEIGHTS},route=r.get('route')))
    counts=dict(Counter(r['bucket'] for r in rows))
    if counts!=data.get('disposition_counts'): raise ValueError('bucket count mismatch')
    return dict(schema='ULTIMATE_V3_PHONE_INPUT_V1',asof=asof,view_at=view.isoformat(),
        source_artifact=data['source_artifact'],source_sha256=data['source_sha256'],classification_input_sha256=input_sha,
        upstream_decision=data.get('decision'),display_state='DATED_REFERENCE' if view>=scope_expiry else 'REVIEW_ONLY',
        official_sector_state='VERIFIED' if data.get('official_sector_certified') is True else 'DATA_PENDING',
        historical_return_is_release_gate=False,weights=WEIGHTS,counts=counts,trade_approved=False,delivery_authorized=False,rows=rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path); p.add_argument('--input-sha256',required=True)
    p.add_argument('--asof',required=True); p.add_argument('--view-at',required=True)
    p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    h=hashlib.sha256(a.archive.read_bytes()).hexdigest()
    if h!=a.input_sha256: raise ValueError('classification archive digest mismatch')
    with ZipFile(a.archive) as z:
        if z.testzip(): raise ValueError('invalid archive')
        data=json.loads(z.read('actual_classification.json'))
    view=timestamp(a.view_at)
    if not view: raise ValueError('view-at requires timezone')
    result=make(data,a.asof,view,h)
    a.out.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf-8')
    print(result['counts'],sum(r['plan'] is not None for r in result['rows']))
if __name__=='__main__':main()

