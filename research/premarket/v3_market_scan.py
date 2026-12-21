"""Read existing C3 raw bars only. Market structure discovery is separate from approval."""
import json,zipfile,hashlib,os,re
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
from v3_swing import evaluate,plan,require

def scan(archive):
    z=zipfile.ZipFile(archive)
    def load(name):return json.loads(z.read(name+'.json'))
    m=load('krx_source_manifest')
    a=load('entry_geometry_audit')
    o=load('execution_outcome')
    day=m['asof']
    dates=m['session_dates']
    require(m['verification']['valid'] is True and dates==sorted(set(dates)) and len(dates)==60 and dates[-1]==day==a['asof']==o['asof'])
    require(o['program_status']=='COMPLETED')
    files={x['file']:x['sha256'] for x in m['files']}
    hist={}
    for d in dates:
        seen=set()
        for market in ('stk','ksq'):
            name=f'{market}_bydd_trd_{d}.json'
            blob=z.read('krx_live_attempt/'+name)
            require(hashlib.sha256(blob).hexdigest()==files[name])
            for t in json.loads(blob)['OutBlock_1']:
                c=t['ISU_CD']
                require(t['BAS_DD']==d and c not in seen)
                seen.add(c)
                try:
                    vals=[int(t[k]) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL')]
                except (ValueError,TypeError):continue
                op,h,l,cl,v=vals
                if 0<l<=min(op,cl)<=max(op,cl)<=h and v>0:
                    hist.setdefault(c,[]).append([d,*vals])
    tech={}
    for c in sorted(seen):
        bars=hist.get(c,[])
        if len(bars)!=60:continue
        row=dict(code=c,close=bars[-1][4],bucket='WATCH',band=None)
        x=evaluate(bars,row,dict(points={'sector':None}),False)
        # Structural screen only. Never assume sector eligibility or a new approved signal.
        tech[c]=dict(score=x['parts'][0],close=row['close'],pullback=plan(bars,False),early=plan(bars,True))
    pool={r['code'] for r in a['candidates']}
    require(len(pool)==len(a['candidates']) and len(tech)>0)
    for r in a['candidates']:
        c=r['code']
        require(c in seen and hist.get(c) and hist[c][-1][0]==day and hist[c][-1][4]==r['close'])
    setups={c for c,x in tech.items() if x['pullback'] or x['early']}
    counts=dict(asof=day,market=len(seen),complete=len(tech),skipped=len(seen)-len(tech),
                raw_patterns=len(setups),outside_c3=len(setups-pool),c3=len(pool))
    return counts,tech

def summary(counts):
    return (f"## SWING · {counts['asof']} · 기술 관찰 전용\n\n"
            f"전체 {counts['market']} · 60일 유효 {counts['complete']} · 자료 부족·거래 정지 등 {counts['skipped']}\n\n"
            f"구간 형태 일치 {counts['raw_patterns']} · 기존 C3 후보 {counts['c3']}개 밖에서 {counts['outside_c3']}개\n\n"
            "업종 제외 및 위험 심사 전 집계입니다. 신규 수집 · 정식 TOP 선정 · 발송 없음.")
if __name__=='__main__':
    counts,_=scan('c3.zip')
    print('Market scan',json.dumps(counts,sort_keys=True))
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:print(summary(counts),file=f)

def mobile(page,counts,tech,rows,day):
    require(day==counts['asof'])
    for x in rows:
        if x['code'] in tech:require(tech[x['code']]['score']==x['parts'][0])
    verified=[x for x in rows if x['draft'] and x['code'] in tech]
    total=len(verified)
    inside=sum('구간 밖 또는 가격 조건 미충족' not in x['draft'][2] for x in verified)
    header=f"""<section><h2>전체시장 · 60거래일</h2>
    <div>기준일 상장 종목<b>{counts['market']:,}</b></div>
    <div>일봉·거래량 연속 확인<b>{counts['complete']:,}</b></div>
    <div>거래량 0 또는 자료 부족 등<b>{counts['skipped']:,}</b></div>
    <div>반등 또는 눌림목 형태 일치<b>{counts['raw_patterns']:,}</b></div>
    <small>업종 및 위험 심사 전 집계입니다. 아래 종목 목록은 기존 SWING 자료에 포함된 종목으로 한정합니다.</small>
    <h2>기존 SWING · {len(rows)}종목</h2>
    <div>참고 구간 확인<b>{total}</b></div>
    <div>종가가 구간 안에 있는 종목<b>{inside}</b></div>
    <p>관찰 전용입니다. 구간 안에 있어도 핵심 심사와 신호 유효기간을 확인해야 합니다.</p></section>"""
    return page.replace('</header>','</header>'+header,1).replace('value="draft"','value="draft" selected',1)
