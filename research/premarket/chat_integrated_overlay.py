"""Offline, non-operative score overlay. Inputs are explicit JSON files."""
import argparse,json,math,statistics,collections
from pathlib import Path
W=dict(structure=35,growth=25,sector=20,turnover=15,relative_strength=5)
def frac(x,t): return max(0,min(1,x/t))
def finite(x): return type(x) in (int,float) and math.isfinite(x)
def unique(rows):
    out={}
    for r in rows:
        if r['code'] in out: raise ValueError('duplicate source code')
        out[r['code']]=r
    return out
def dated(p,day):
    bars=p.get('bars',[])
    dates=[str(x.get('date','')).replace('-','') for x in bars]
    return len(dates)>=20 and dates==sorted(set(dates)) and dates[-1]==day and all(len(d)==8 and d.isdigit() for d in dates)
def score(old,pool,growth,day):
    if old['contract']['asof']!=day: raise ValueError('date mismatch')
    if old['contract']['trade_approved'] or old['contract']['delivery_authorized']: raise ValueError('not offline')
    if growth['asof']!=day: raise ValueError('growth date mismatch')
    if pool.get('asof',day)!=day: raise ValueError('pool date mismatch')
    by=unique(pool['candidates'])
    g=unique(growth['rows'])
    rows=[]
    for r in old['rows']:
        c=r['code']; p=by.get(c); pts=dict.fromkeys(W)
        q=g.get(c)
        if q and q.get('research_only') is True and finite(q.get('score')) and 0<=q['score']<=25: pts['growth']=q['score']
        s=r['sector']; peer=s['peer_only']; windows=peer.get('windows',{})
        if s['business_basis']=='KIND_BUSINESS_REVIEWED' and peer['coverage']=='COMPLETE_5_10_20' and all(type(windows.get(k,{}).get('leading')) is bool for k in ('5','10','20')):
            pts['sector']=sum(w for k,w in [('5',8),('10',8),('20',4)] if windows[k]['leading'])
        if p and dated(p,day):
            lo,hi,stop,r1=[p.get(k) for k in ('entry_low','entry_high','stop_ref','r1_ref')]
            if p.get('geometry_validated') is True and all(map(finite,(lo,hi,stop,r1))) and 0<stop<lo<=hi<r1 and 20*(hi-stop)<=hi:
                pts['structure']=8+{'ENTRY_READY':12,'NEAR_ENTRY':8}.get(r['price_state'],0)+10*frac((r1-hi)/hi,.1)+5*(1-20*(hi-stop)/hi)
            bars=p.get('bars',[])
            if len(bars)>=20 and str(bars[-1]['date']).replace('-','')==day:
                v=[x.get('value') for x in bars[-20:]]
                if all(finite(x) and x>=0 for x in v) and statistics.mean(v[:15])>0:
                    pts['turnover']=8*frac(statistics.mean(v),2e9)+7*frac(statistics.mean(v[-5:])/statistics.mean(v[:15])-1,.5)
                if finite(p.get('rs20pp')): pts['relative_strength']=5*frac(p['rs20pp']/100,.1)
        if not all(x is None or 0<=x<=W[k]+1e-9 for k,x in pts.items()): raise ValueError('score bounds')
        evidence=tuple(k for k in W if pts[k] is not None)
        rows.append(dict(code=c,name=r['name'],decision=r['after'],old_components=r['components'],old_points=r['points'],new_components=pts,evidence=evidence,weight=sum(W[k] for k in evidence),points=round(sum(x for x in pts.values() if x is not None),3)))
    if len({r['code'] for r in rows})!=len(rows): raise ValueError('duplicate')
    groups=collections.defaultdict(list)
    for r in rows: groups[(r['evidence'],tuple(sorted(k for k,v in r['old_components'].items() if v is not None)))].append(r)
    for group in groups.values():
        for key,rank in [('old_points','old_rank'),('points','new_rank')]:
            for i,r in enumerate(sorted(group,key=lambda r:(-r[key],r['code'])),1): r[rank]=i
    outside=[dict(code=c,decision='RESEARCH_WATCH_UNVERIFIED',growth_score=q.get('score'),entry=None,stop=None,approved=False) for c,q in sorted(g.items()) if c not in {r['code'] for r in rows} and q.get('research_only') is True and finite(q.get('score')) and 0<=q['score']<=25]
    return dict(asof=day,weights=W,rows=rows,outside_pool=outside,rank_scope='MATCHED_OLD_AND_NEW_EVIDENCE_GROUPS',trade_approved=False,used_to_select_candidates=False,point_in_time_certified=False)
def main():
    p=argparse.ArgumentParser()
    for k in ('replay','pool','growth','asof','output'): p.add_argument('--'+k,required=True)
    a=p.parse_args()
    out=score(*(json.loads(Path(getattr(a,k)).read_text()) for k in ('replay','pool','growth')),a.asof)
    Path(a.output).write_text(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
