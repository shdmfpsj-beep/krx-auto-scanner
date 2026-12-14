"""Observe frozen 12/11 plans against WORK's accepted 12/14 OHLC. Read-only."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

CODES = ('473980','439260','011210','039130')
ORIGIN='20261211'
FOLLOW='20261214'
PLAN_SHA='ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee'
HEX=r'[0-9a-f]{64}'
MARKETS={'stk':'KOSPI','ksq':'KOSDAQ'}

def zipped(path,digest):
    if not re.fullmatch(HEX,digest) or sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('ARCHIVE_HASH')
    return ZipFile(path)

def read(z,n):
    if z.namelist().count(n)!=1:raise ValueError('ARCHIVE_MEMBER_IDENTITY')
    return json.loads(z.read(n))

def work_price(d, day, panel):
    c=d.get('contract',d)
    prices=c.get('price_scope',{})
    if not (c.get('asof')==day and c.get('source_sha256')==panel
        and c.get('regular_session_certified') is True
        and c.get('trade_approved') is False and c.get('live_delivery') is False
        and type(c.get('telegram_sends')) is int and c['telegram_sends']==0
        and prices.get('asof')==day and prices.get('price_set')==panel
        and prices.get('asof_ohlc') is True and day in prices.get('verified_dates',[])
        and prices.get('markets')==list(MARKETS.values())
        and (re.fullmatch(HEX,str(prices.get('source',''))) or
             prices.get('source')=='PINNED_KRX_ENDPOINT_DEFINITION')):
        raise ValueError('WORK_REGULAR_SESSION_SCOPE')
    return prices['source']

def panel(z,end,keep):
    sources={}
    for n in z.namelist():
        m=re.fullmatch(r'(krx_source|krx_live_attempt)/((stk|ksq)_bydd_trd_([0-9]{8}))\.json',n)
        if not m:continue
        dir_,stem,kind,day=m.groups()
        if stem in sources:raise ValueError('DUPLICATE_PANEL_MEMBER')
        datetime.strptime(day,'%Y%m%d')
        sources[stem]=(kind,day,n)
    days=sorted({d for _,d,_ in sources.values()})
    if len(days)!=60 or days[-1]!=end or len(sources)!=120:
        raise ValueError('PANEL_SESSION_COVERAGE')
    out={}
    digests={}
    for stem,(kind,d,n) in sources.items():
        raw=z.read(n)
        digests[stem]=sha256(raw).hexdigest()
        if d not in keep:continue
        for r in json.loads(raw)['OutBlock_1']:
            code=r['ISU_CD']
            if r['BAS_DD']!=d or r['MKT_NM']!=MARKETS[kind]:
                raise ValueError('ROW_MARKET_DATE')
            if code not in CODES:continue
            if (d,code) in out:raise ValueError('AMBIGUOUS_CODE')
            out[d,code]=(MARKETS[kind],tuple(int(r[x]) for x in (
                'TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC',
                'ACC_TRDVOL','ACC_TRDVAL','LIST_SHRS','CMPPREVDD_PRC')))
    return sha256(json.dumps(digests,sort_keys=True).encode()).hexdigest(),days,out

def observe(plan, anchor, before, after):
    # Reuse existing distinctions; import lazily for the offline audit entry point.
    from ultimate_reality import observe as band_observation,opening_access,observed_continuity,observed_resistance
    r=dict(observation_role='RESEARCH_ONLY',day=FOLLOW,code=plan['code'],fill=None,
           sequence=None,post_entry_mfe=None,post_entry_mae=None,
           trade_approved=False,live_delivery=False)
    if after is None:return r|dict(state='NO_MATCHED_OFFICIAL_BAR')
    bar=after[1][:4]
    o,h,l,c=bar
    if not (0<l<=min(o,c)<=max(o,c)<=h):return r|dict(state='NO_VALID_REGULAR_SESSION_BAR')
    r.update(official_ohlc=bar,market=after[0],rights_evidence='NOT_EVALUATED_BY_PRICE_AUDIT')
    if anchor is None or anchor!=before or anchor[1][3]!=plan['close']:
        return r|dict(state='PRIOR_BAR_OR_PLAN_NOT_MATCHED')
    continuity=observed_continuity(anchor,after)
    if continuity!='DAILY_ARITHMETIC_MATCH_ONLY':return r|dict(state=continuity)
    band,stop=plan['band'],plan['stop']
    if not 0<stop<band[0]<=band[1] or 100*(band[1]-stop)>5*band[1]:
        raise ValueError('FIXED_PLAN_GEOMETRY')
    # Price comparisons are reported as arithmetic observations only when the
    # prior quote matches; unresolved issuer rights still withhold usable-plan interpretation.
    levels={'r1':plan.get('r1'),'r2':plan.get('r2'),'weekly':plan.get('weekly')}
    r.update(price_comparison=band_observation(bar,band,stop),
             opening_price_comparison=opening_access(bar,band,stop),
             resistance_price_comparison={k:observed_resistance(v,band,bar,True)
                                           for k,v in levels.items()},
             continuity=continuity)
    return r|dict(state='CERTIFIED_PRICE_ONLY_PLAN_COMPARABILITY_UNVERIFIED')

def run(plans,origin_raw,origin_work,next_raw,next_work):
    with (zipped(plans,PLAN_SHA) as p,
          zipped(*origin_raw) as a,zipped(*origin_work[:2]) as ap,
          zipped(*next_raw) as b,zipped(*next_work[:2]) as bp):
        frozen=read(p,ORIGIN+'/daily_decision.json')
        before_work=read(ap,origin_work[2])
        after_work=read(bp,next_work[2])
        pin_a,_,q0=panel(a,ORIGIN,{ORIGIN})
        pin_b,ds,q1=panel(b,FOLLOW,{ORIGIN,FOLLOW})
    if (ds[-2:]!=[ORIGIN,FOLLOW] or frozen['asof']!=ORIGIN or
            frozen['source_sha256']!=pin_a or frozen['trade_approved'] is not False):
        raise ValueError('FROZEN_COHORT_SCOPE')
    sources=[work_price(before_work,ORIGIN,pin_a),work_price(after_work,FOLLOW,pin_b)]
    plans={x['code']:x for x in frozen['candidate_disposition'] if x['code'] in CODES}
    if set(plans)!=set(CODES):raise ValueError('FROZEN_COHORT')
    # Corporate-action comparability is not inferred from price arithmetic.
    rows=[]
    for code in CODES:
        r=plans[code]
        if (r['signal_date']!=ORIGIN or r['entry_valid_until']!='2026-12-14T15:30:00+09:00'):
            raise ValueError('PLAN_EXPIRY')
        w=r['weekly_context']['confirmed_weekly_resistances']
        r=dict(r,weekly=min((v['price'] for v in w if
                             v['known_on']<=ORIGIN and v['price']>r['band'][1]),default=None))
        rows.append(observe(r,q0.get((ORIGIN,code)),q1.get((ORIGIN,code)),q1.get((FOLLOW,code))))
    return dict(signal_day=ORIGIN,observed_day=FOLLOW,panels=[pin_a,pin_b],quote_evidence=sources,
                rows=rows,trade_approved=False,live_delivery=False,telegram_sends=0)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('plans',type=Path)
    for f in ('origin-raw','origin-work','next-raw','next-work'):
        p.add_argument('--'+f,nargs=3 if f.endswith('work') else 2,required=True)
    a=p.parse_args()
    def arg(v):return (Path(v[0]),*v[1:])
    print(json.dumps(run(a.plans,arg(a.origin_raw),arg(a.origin_work),
                         arg(a.next_raw),arg(a.next_work)),indent=2,ensure_ascii=False))
