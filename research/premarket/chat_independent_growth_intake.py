"""Import independently documented issuer leads without granting trade eligibility."""
import argparse,json,re
from pathlib import Path
def build(universe,leads,existing,day):
    codes=set(universe)
    seen=set()
    rows=[]
    for x in leads:
        c=x['code']
        if c in seen: raise ValueError('duplicate issuer')
        seen.add(c)
        if c not in codes or c in existing: continue
        if not re.fullmatch(r'[0-9]{14}',x['receipt']) or x['receipt'][:8]>day: continue
        if not re.fullmatch(r'[0-9a-f]{64}',x['source_hash']): continue
        if not x.get('source','').startswith(('https://dart.fss.or.kr/','https://kind.krx.co.kr/')): continue
        if x.get('all_growth') is not True: continue
        rows.append(dict(code=c,name=x['name'],decision='RESEARCH_WATCH_UNVERIFIED',source=x['source'],source_hash=x['source_hash'],receipt=x['receipt'],growth_evidence='DOTS_REPORTED_PRIMARY_NOT_INDEPENDENTLY_REVERIFIED',growth_score=None,entry=None,stop=None,r1=None,r2=None,approved=False))
    return dict(asof=day,universe_count=len(codes),input_leads=len(leads),rows=rows,trade_approved=False)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('universe','leads','existing','asof','output'): p.add_argument('--'+k,required=True)
    a=p.parse_args()
    load=lambda p:json.loads(Path(p).read_text())
    Path(a.output).write_text(json.dumps(build(load(a.universe),load(a.leads),set(load(a.existing)),a.asof),ensure_ascii=False,indent=2))
