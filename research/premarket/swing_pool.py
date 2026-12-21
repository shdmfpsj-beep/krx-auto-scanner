"""Apply the existing technical rules to raw pattern matches; fail closed on missing evidence."""
import csv,io,json,zipfile,hashlib,html
from pathlib import Path
from statistics import mean,median
from collections import Counter
from v3_market_scan import scan
from v3_swing import require
from v3_select import proximity

def industry(history,day):
    if not history:return {}
    z=zipfile.ZipFile(io.BytesIO(history))
    out={}
    for m in ('KOSPI','KOSDAQ'):
        for t in csv.DictReader(io.StringIO(z.read(f'sector_history/{day}/{m}.csv').decode('cp949'))):
            code=t['종목코드']
            require(code not in out)
            out[code]=(t['업종명'],int(t['종가'].replace(',','')))
    return out

def pool(archive,tech,day,history=None,scored=None,known=(),chosen=None,snapshot=None):
    z=zipfile.ZipFile(archive)
    manifest=json.loads(z.read('krx_source_manifest.json'))
    require(manifest['asof']==day)
    hashes={t['file']:t['sha256'] for t in manifest['files']}
    bars={c:[] for c in tech}
    info={}
    for date in manifest['session_dates']:
        for m in ('stk','ksq'):
            fn=f'{m}_bydd_trd_{date}.json'
            blob=z.read('krx_live_attempt/'+fn)
            require(hashlib.sha256(blob).hexdigest()==hashes[fn])
            for t in json.loads(blob)['OutBlock_1']:
                c=t['ISU_CD']
                if c in bars:
                    info[c]=(t['MKT_NM'],t['ISU_NM'])
                    bars[c].append(tuple(int(t[k]) for k in ('TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL','TDD_HGPRC','TDD_LWPRC')))
    valid={c for c,b in bars.items() if len(b)==60 and min(t[2] for t in b)>0 and all(abs(y[0]/x[0]-1)<=.35 for x,y in zip(b,b[1:]))}
    returns={c:b[-1][0]/b[-21][0]-1 for c,b in bars.items()}
    bench={m:median(returns[c] for c in valid if info[c][0]==m) for m in ('KOSPI','KOSDAQ')}
    data=Path(__file__).with_name('work_krx_kind_20261214.json').read_bytes()
    require(hashlib.sha256(data).hexdigest()=='4dd1277e04d1a1c7f915d8f19e4202db14aea8499c1af75687c7b2efadf14d47')
    products=json.loads(data)['companies']['products']
    sectors=industry(history,day)
    evidence={x['code']:x for x in (scored or {}).get('rows',[])}
    if scored:require(scored['asof']==chosen['asof']==day)
    prior={x['code']:x for x in known}
    original={x['code']:x for x in (snapshot or {}).get('candidate_disposition',[])}
    top={t['code'] for t in (chosen or {}).get('top',[])}
    records=[]
    def f(v):return min(1,max(0,v))
    for c,x in tech.items():
        case=x['pullback'] or x['early']
        if not case:continue
        m,name=info[c]
        b=bars[c]
        last=x['close']
        sector,price=sectors.get(c,('',None))
        require(price in (None,last) and last==b[-1][0])
        value=mean(t[2] for t in b[-20:])
        rv=b[-1][1]/mean(t[1] for t in b[-21:-1])
        rs=returns[c]-bench[m]
        why=[]
        if sector=='제약' or any(k in name for k in ('제약','바이오','파마','약품','신약','생명과학','메디','셀트리온','메드')) or c in ('004720','0126Z0') or products.get(c,[])[:2]==[m,name]:why.append('제약·바이오')
        if c not in valid:why.append('가격 연속성·거래대금')
        if value<1e9:why.append('20일 거래대금 미달')
        if returns[c]>.35 or last/mean(t[0] for t in b[-20:])-1>.08 or rv>4:why.append('과열')
        old=evidence.get(c,{})
        if old.get('bucket')=='EXCLUDED':why.append('기존 제외')
        kind,(lo,hi,stop,r1)=case
        require(0<stop<lo<=hi<r1 and 20*(hi-stop)<=hi)
        atr=mean(max(t[3]-t[4],abs(t[3]-p[0]),abs(t[4]-p[0])) for p,t in zip(b[-15:-1],b[-14:]))
        state=proximity(last,lo,hi,stop,r1,atr)
        if state!='ENTRY_READY':why.append('구간 미충족')
        if not sector:why.append('업종 미확인')
        if not old:why.append('기업 심사·중복 확인 필요')
        elif prior[c]['draft'] and prior[c]['draft'][1]!=case[1]:why.append('기존 구간과 불일치')
        elif prior[c]['draft']:why.extend(prior[c]['draft'][2])
        elif c not in top:why.append('정식 신호 미확정')
        sector_pts=old.get('points',{}).get('sector')
        if sector_pts is None:why.append('섹터 점수 미확인')
        activity=(8*f(value/2e9)+7*f((rv-1)/.5))*20/15
        strength=15*f(rs/.1)
        chart=x['score']+{'ENTRY_READY':5,'NEAR_ENTRY':3}.get(state,0)
        rr=10*f((r1-hi)/(2*(hi-stop)))
        parts=[chart,activity,strength,sector_pts,rr]
        total=sum(parts) if None not in parts and c in valid else None
        if c in top and not prior[c]['draft']:
            signal=original.get(c,{})
            if signal.get('band')!=[lo,hi] or signal.get('stop')!=stop or signal.get('r1')!=r1:why.append('정식 구간 대조 필요')
        if not why and c not in top:why.append('기존 TOP 심사 보류')
        records.append(dict(code=c,name=name,sector=sector,market=m,kind=kind,close=last,low=lo,high=hi,stop=stop,r1=r1,
            parts=parts,total=total,why=list(dict.fromkeys(why)),excluded=any(k in why for k in ['제약·바이오','가격 연속성·거래대금','20일 거래대금 미달','과열','기존 제외']),
            value=value,rvol=rv,rs=rs,state=state,bars=b))
    selected=sorted((r for r in records if not r['why'] and r['total']!=None),key=lambda r:(-r['total'],r['code']))[:5]
    for r in records:r['selected']=r in selected
    stats=dict(matches=len(records),excluded=sum(r['excluded'] for r in records),pharma=sum('제약·바이오' in r['why'] for r in records),
               in_band=sum(not r['excluded'] and r['state']=='ENTRY_READY' for r in records),
               complete=sum(not r['excluded'] and r['total']!=None for r in records),top=len(selected))
    print('Swing pool',stats)
    return records,stats

def render(records,stats,day):
    esc=html.escape
    def fmt(x):return '미확인' if x is None else f'{x:.2f}'
    parts=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SWING | 전 종목 검토</title>
<style>body{margin:auto;max-width:650px;font:16px/1.55 system-ui;color:#15324a;background:#eff3f6;padding:12px;word-break:keep-all}header,article,aside{padding:16px;border-radius:16px;background:white;margin:10px 0}header{background:#102d43;color:white}h1,h2,p{margin:6px 0}h2{font-size:19px}b{color:#086754}small{font-size:14px}select,input{font:inherit;padding:9px;box-sizing:border-box;width:100%;border-radius:9px;border:1px solid #bed2da}nav{position:sticky;top:0;background:#eff3f6;padding:6px 0}svg{width:100%}summary{padding:9px 0}em{font-style:normal;color:#9b461c}section{display:flex;justify-content:space-between;border-top:1px solid #edf1f5;padding:5px}</style>''']
    add=parts.append
    n=stats['matches']-stats['excluded']
    add(f"""<header>ULTIMATE　 /　SWING　{day}<h1>TOP {stats['top']} · 과거 자료</h1>패턴 {len(records)}　제외 {stats['excluded']}　관찰 {n}<br>구간 내 {stats['in_band']}　참고 총점 산출 {stats['complete']}</header>
    <aside>가격은 기준일 종가로 계산한 참고값입니다. 매수 승인 없음. 섹터 증빙 누락 시 총점을 표시하지 않습니다. 구간 상단 기준 손절 거리 5% 이내이며 실제 손실 한도를 보장하지 않습니다.</aside>
    <nav><select id="mode" onchange="filterList()"><option value="watch">제외 후 관찰</option><option value="inside">관찰 · 구간 내</option><option value="complete">관찰 · 참고 총점 있음</option><option value="missing">관찰 · 점수 미완성</option><option value="excluded">제외 사유 확인</option><option value="all">전체</option></select><input id="search" oninput="filterList()" placeholder="이름 · 종목코드 · 업종 검색"><small id="count"></small></nav>""")
    for r in sorted(records,key=lambda r:(r['excluded'],r['total'] is None,-(r['total'] or 0),r['code'])):
        group='excluded' if r['excluded'] else 'watch '+('inside ' if r['state']=='ENTRY_READY' else '')+('complete' if r['total']!=None else 'missing')
        lo,hi,st,res=r['low'],r['high'],r['stop'],r['r1']
        label='제외' if r['excluded'] else '구간 내' if r['state']=='ENTRY_READY' else '구간 밖'
        add(f"""<article data-group="{group}"><h2>{esc(r['name'])} · {r['code']} <small>{esc(r['sector'])}</small></h2>
        {r['kind']} · {label} · 종가 {r['close']:,}원<br><b>참고 총점 {fmt(r['total'])}</b><p>참고 구간 {lo:,}~{hi:,}원<br>구조손절 {st:,}원 ({100*(hi-st)/hi:.2f}%) · 저항 {res:,}원</p>
        <em>{esc(' · '.join(r['why']))}</em><details><summary>60거래일 종가 · 거래량과 점수</summary>""")
        b=r['bars']
        mn=min(t[0] for t in b);mx=max(t[0] for t in b);vol=max(t[1] for t in b)
        pts=' '.join(f'{4+5*i},{105-95*(t[0]-mn)/max(1,mx-mn):.1f}' for i,t in enumerate(b))
        vs=''.join(f'M{4+5*i} 150v{-36*t[1]/vol:.1f}' for i,t in enumerate(b))
        add(f'<svg viewBox="0 0 305 154"><polyline points="{pts}" fill="none" stroke="#007566" stroke-width="2"/><path d="{vs}" stroke="#527ba3" stroke-width="3"/></svg>')
        add(f"<small>종가 범위 {mn:,}~{mx:,}원<br>20일 평균 대금 {r['value']/1e8:.1f}억원 · 상대 거래량 {r['rvol']:.2f}배 · 시장 대비 {100*r['rs']:+.2f}%p</small>")
        for title,v,w in zip(['차트·접근성','거래량·대금','상대강도','주도 섹터','손익비'],r['parts'],[40,20,15,15,10]):
            add(f'<section>{title}<b>{fmt(v)} / {w}</b></section>')
        add('</details></article>')
    add("""<script>function filterList(){const m=document.querySelector('#mode').value,q=document.querySelector('#search').value.trim().toLowerCase();let n=0;for(const a of document.querySelectorAll('article')){a.hidden=!((m=='all'||a.dataset.group.split(' ').includes(m))&&a.querySelector('h2').textContent.toLowerCase().includes(q));if(!a.hidden)n++}document.querySelector('#count').textContent=n+'종목'}filterList()</script></html>""")
    return ''.join(parts)

if __name__=='__main__':
    import os
    counts,tech=scan('c3.zip')
    _,stats=pool('c3.zip',tech,counts['asof'])
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
        print(f"### 공개 입력 1차 검사 · {counts['asof']}\n\n형태 일치 {stats['matches']} · 기업명·KIND 제약바이오 제외 {stats['pharma']} · 중복 제거한 전체 1차 제외 {stats['excluded']} · 잔여 구간 내 {stats['in_band']}\n\n비공개 업종·기업 심사 전이며 정식 총점 및 TOP은 보류합니다.",file=f)
