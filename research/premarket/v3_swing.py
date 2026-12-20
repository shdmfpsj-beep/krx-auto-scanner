"""Swing scoring. Frozen replay, no delivery."""
from statistics import mean
from v3_daily_join import eligible,require
from v3_select import select,valid_prices

def retest(b):
    # Confirm a close above prior 20 highs, then test that level and hold.
    for i in range(58,53,-1):
        level=max(t[2] for t in b[i-20:i])
        if b[i][4]<=level:continue
        after=b[i+1:]
        stop=min(t[3] for t in after)
        if stop>=level or min(t[4] for t in after)<level:continue
        upper=min(b[i][4],min(t[4] for t in after))
        if (upper-stop)*20>upper:continue
        resistance=[b[j][2] for j in range(1,i-20)
                    if b[j][2]>max(b[j-1][2],b[j+1][2],upper,b[-1][4])]
        if resistance:return [level,upper,stop,min(resistance)]
    return None

def plan(b,early):
    # Use observed prices only. Require a rebound from a recent higher low.
    old=retest(b) if early else None
    if old:return ('돌파 재확인',old)
    closes=[t[4] for t in b]
    last=closes[-1]
    if last<=closes[-2] or last<=b[-1][1]:return
    if not early and not (last>=mean(closes[-20:])>mean(closes[-25:-5])
                          and max(t[2] for t in b[-10:-1])>last):return
    j=min(range(55,60),key=lambda i:b[i][3])
    stop=b[j][3]
    if stop<=min(t[3] for t in b[40:55]):return
    # Lower end is the trough session body, upper end the previous high.
    low=min(b[j][1],b[j][4])
    high=b[-2][2]
    if not 0<stop<low<=high or 20*(high-stop)>high:return
    if min(closes[j:])<low:return
    peaks=[b[i][2] for i in range(1,j) if b[i][2]>max(b[i-1][2],b[i+1][2],last,high)]
    if peaks:return ('상승 초기 반등' if early else '상승 추세 눌림목',[low,high,stop,min(peaks)])

def integrate(s,hist,early,gaps):
    from copy import deepcopy
    out=deepcopy(s)
    plans={}
    for r in out['candidate_disposition']:
        c=r['code']
        if r['bucket']!='WATCH' or r['band']:continue
        result=plan(hist[c],c in early)
        if not result:continue
        name,(low,high,stop,r1)=result
        trial=dict(r,band=[low,high],stop=stop,r1=r1,r2=None)
        state=valid_prices(trial,r['close'])
        blocks=[]
        if r.get('legacy_observation_only') is not False:blocks.append('관찰 전용')
        if r.get('core_pass') is not True or r['core_risk_reasons']:blocks.append('핵심 심사 미통과')
        if r['veto_reasons'] or not r.get('duplicate_clear_20d'):blocks.append('제외 또는 중복 제한')
        if not r.get('entry_valid_until') or r.get('signal_date')!=s['asof']:blocks.append('신호 유효기간 미확인')
        if state!='ENTRY_READY':blocks.append('구간 밖 또는 가격 조건 미충족')
        left=[v for v in r['technical_reasons'] if v!='NO_CONFIRMED_ENTRY_BAND']
        if c in gaps and 'RECOVERY_PENDING' in gaps[c]['reasons']:blocks.append('회복 확인 대기')
        if left or set(r['reasons'])-{'NO_CONFIRMED_ENTRY_BAND','BELOW_SHARED_TOP5_CAP'}:blocks.append('기존 제한 유지')
        plans[c]=(name,[low,high,stop,r1],blocks)
        if not blocks:
            # Re-enter the existing shared-cap queue only after all gates pass.
            trial.update(technical_reasons=[],price_state=state,route=name,outside_band=False,
                         reasons=[],risk_pct=100*(high-stop)/high)
            r.update(trial)
    return out,plans

def evaluate(b,r,x,early):
    require(len(b)==60 and b[-1][4]==r['close'])
    prices=[t[4] for t in b]
    last=prices[-1]
    ma=mean(prices[-20:])
    trend=4*(last>ma)+3*(mean(prices[-5:])>ma)+3*(ma>mean(prices[-25:-5]))
    def hi(v):return max(t[2] for t in v)
    def lo(v):return min(t[3] for t in v)
    def spread(v):return hi(v)-lo(v)
    a,z=b[-20:-10],b[-10:]
    rising=4*(hi(z)>hi(a))+4*(lo(z)>lo(a))
    compression=spread(b[-5:])<spread(b[-10:-5])
    pullback=last>=ma and hi(b[-10:-1])>last and lo(b[-5:])>=lo(a)
    base=5*compression+5*pullback
    test=retest(b)
    support=4*(lo(b[-5:])>lo(b[-20:-5]))+3*bool(test or last>hi(b[-21:-1]))
    structure=trend+rising+base+support
    t=eligible(r,'turnover',15)
    rs=eligible(r,'relative_strength',5)
    sector=x['points']['sector']
    parts=[structure,None if t is None else t*20/15,None if rs is None else rs*3,sector]
    watch=sum(parts) if None not in parts and r['bucket']=='WATCH' else None
    access=reward=None
    state=valid_prices(r,last)
    if state in ('ENTRY_READY','NEAR_ENTRY','TOO_FAR_ABOVE_BAND','BELOW_BAND_NEEDS_NEW_CONFIRMATION','RESISTANCE_ALREADY_REACHED'):
        upper=r['band'][1]
        access={'ENTRY_READY':5,'NEAR_ENTRY':3}.get(state,0)
        reward=10*min(1,(r['r1']-upper)/(2*(upper-r['stop'])))
    parts.extend([access,reward])
    missing=[i for i,v in enumerate(parts) if v is None]
    return dict(code=r['code'],bucket=r['bucket'],early=early,parts=parts,missing=missing,
                total=None if missing else round(sum(parts),6),watch=watch,
                draft=test if early and not r['band'] and r['bucket']=='WATCH' else None,
                detail=[trend,rising,base,support])

import json,html,io,zipfile,hashlib
esc=html.escape

def run(payload,s,d,gaps,raw,now=None):
    require(s['asof']==d['asof']==gaps['asof']=='20261218' and s['source_sha256']==gaps['raw_sha256']==d['source_sha256'])
    early={x['code'] for x in gaps['rows'] if x['generic_double_missing'] and x['direction']=='UP_CANDIDATE'}
    with zipfile.ZipFile(io.BytesIO(payload)) as bundle:
     a={x['code']:x for x in json.loads(bundle.read('V3_entry_20261218.json'))['rows']}
    rows=d['rows']
    f=io.StringIO()
    p={x['code']:x for x in s['candidate_disposition']}
    assert hashlib.sha256(raw).hexdigest()==s['source_sha256']
    z=zipfile.ZipFile(io.BytesIO(raw))
    dates=json.loads(z.read('krx_source_manifest.json'))['session_dates']
    assert len(dates)==60 and dates[-1]==s['asof']
    hist={c:[] for c in p}
    for day in dates:
     seen=set()
     for e in ('stk','ksq'):
      for row in json.loads(z.read(f'krx_live_attempt/{e}_bydd_trd_{day}.json'))['OutBlock_1']:
       c=row['ISU_CD']
       if c not in p:continue
       assert c not in seen and row['BAS_DD']==day
       seen.add(c)
       o,h,l,cl,v=[int(row[k]) for k in ('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL')]
       hist[c].append([day,o,h,l,cl,v])
    for c,b in hist.items():assert b[-1][4]==p[c]['close'] and b[-1][0]==dates[-1]

    require(len(early)==24 and early<=p.keys())
    s,plans=integrate(s,hist,early,{x['code']:x for x in gaps['rows']})
    p={r['code']:r for r in s['candidate_disposition']}
    print('Entry plans',len(plans),'early',len(early & plans.keys()),'submitted',sum(not v[2] for v in plans.values()))
    scored=[evaluate(hist[x['code']],p[x['code']],x,x['code'] in early) for x in rows]
    for item in scored:
        item['draft']=plans.get(item['code'])
    chosen=select(s,dict(d,rows=scored),now,eligible_plans={c for c,v in plans.items() if not v[2]})
    scored.sort(key=lambda x:(x['watch'] is None,-(x['watch'] or 0),x['code']))
    print("Swing",chosen["decision"],"TOP",len(chosen["top"]),"early",sum(x['early'] for x in scored),
          "draft",sum(bool(x['draft']) for x in scored),"watch",sum(x['watch']!=None for x in scored),
          "full",sum(x['total']!=None for x in scored))
    s='<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ULTIMATE · 12.18 항목별 점수</title>\n<style>body{overflow-wrap:anywhere}input{box-sizing:border-box}body{max-width:640px;margin:auto;background:#edf2f5;color:#143048;font:16px/1.6 system-ui;padding:14px;word-break:keep-all}header,article{padding:17px;background:white;margin-bottom:13px;border-radius:16px}header{background:#112c44;color:white}h1,h2{margin:4px 0}small{font-size:14px}b,a{color:#007362}svg{display:block;width:100%;margin:10px 0}input{font:inherit;padding:10px;width:90%;border:1px solid #9bafb9;border-radius:8px}summary{cursor:pointer}p{margin:8px 0}</style>\n\n<style>summary{padding:8px 0}section{padding:12px;background:white;border-radius:12px;margin:8px 0}section div{display:flex;justify-content:space-between;border-top:1px solid #edf2f5;padding:4px}select{font:inherit;border:0;background:white;padding:9px}input{width:100%;margin:8px 0}</style>\n'
    def emit(s):print(s,file=f)
    emit(s.split('<header>')[0].replace('항목별 점수','관찰 후보'))
    emit("""<style>svg{display:block;width:100%}section{padding:12px;margin:12px 0;background:white;border-left:4px solid #9cb8c9}section[data-kind=full]{border-color:#007362}section p{margin:6px 0}select{max-width:100%}h2{font-size:21px}summary{font-weight:bold}header b{color:#8be8ce}</style>

    <header>ULTIMATE　/　SWING　·　2026.12.18<h1>"""+esc(chosen['decision'])+"""　·　TOP """+str(len(chosen['top']))+"""</h1>신규 구간 검토 필터에서 보류 사유 확인 · 상승 초기 24종목 · 과거 종가 기준<br>관찰용 자료 · 매매 승인 없음</header>
    <section>관찰점수 85점은 기술 구조 35점과 거래대금·상대강도·섹터 합계입니다. 정식 구간이 있으면 접근성 5점과 손익비 10점을 더합니다. 대시는 미확인입니다. 재무는 참고용입니다.</section>
    <small>KRX 원시 일봉 · 빨강 상승, 파랑 하락 · 60일선은 마지막 값만 점으로 표시합니다. 과거 기준 자료이며 12월 21일 15시 30분 이후 매매 판단에 사용하지 마세요.</small><input id="query" placeholder="현재 필터에서 종목명 또는 코드 검색" oninput="filterRows()"><select id="group" onchange="filterRows()"><option value="early">상승 초기 24</option><option value="compare">관찰 비교 85점</option><option value="full">정식 총점</option><option value="draft">신규 구간 검토</option><option value="WATCH">전체 WATCH</option><option value="EXCLUDED">제외 종목</option><option value="">전체 종목</option></select>　<span id="count"></span>""")
    def n(v):return '—' if v is None else f'{v:.2f}'

    if any(len(t)!=60 for t in hist.values()):raise ValueError("incomplete chart")
    def chart(c,r,opened):
     bars=hist[c];cl=[t[4] for t in bars]
     low=min(t[3] for t in bars);high=max(t[2] for t in bars)
     vol=max(t[5] for t in bars) or 1
     def y(v):return 14+151*(high-v)/max(1,high-low)
     last=bars[-1]
     emit('<details'+(' open' if opened else '')+'><summary>60거래일 일봉 · 거래량</summary>')
     emit(f'<small>시 {last[1]:,}　고 {last[2]:,}　저 {last[3]:,}<br>거래량 {last[5]:,}주</small>')
     emit(f'<svg viewBox="0 0 360 245" role="img" aria-label="60거래일 차트"><rect width="360" height="245" rx="7" fill="#f3f7f9"/>')
     for v in [high,(high+low)//2,low]:
      emit(f'<path d="M4 {y(v):.1f}H303" stroke="#d7e0e6"/><text x="356" y="{y(v)+4:.1f}" text-anchor="end" font-size="11" fill="#365469">{v:,}</text>')
     for color,sign in [('#c23f45',1),('#2768bf',-1),('#688392',0)]:
      wick=[];body=[];volume=[]
      for j,(_,o,h,l,k,v) in enumerate(bars):
       if (k>o)-(k<o)!=sign:continue
       x=6+j*5
       wick.append(f'M{x} {y(h):.1f}V{y(l):.1f}')
       body.append(f'M{x} {y(max(o,k)):.1f}v{max(.8,abs(y(o)-y(k))):.1f}')
       volume.append(f'M{x} 220v{-42*v/vol:.1f}')
      for parts,width,opacity in [(wick,1,1),(body,3.5,1),(volume,3.5,.65)]:
       if parts:emit(f'<path stroke="{color}" fill="none" opacity="{opacity}" stroke-width="{width}" d="{"".join(parts)}"/>')
     for window,col in [(5,'#c57c00'),(20,'#00836e'),(60,'#7849b3')]:
      pts=[(6+5*j,y(sum(cl[j-window+1:j+1])/window)) for j in range(window-1,60)]
      if len(pts)>1:emit(f'<polyline points="{" ".join(f"{x},{v:.1f}" for x,v in pts)}" stroke="{col}" fill="none" stroke-width="1.6"/>')
      emit(f'<circle cx="301" cy="{pts[-1][1]:.1f}" fill="{col}" r="2.6"/>')
     emit('<text x="4" y="237" font-size="11">9.22</text><text x="300" y="237" text-anchor="end" font-size="11">12.18</text><text x="308" y="208" font-size="11">거래량</text></svg>')
     emit('　'.join(f'<small style="color:{col}">{i}일 {sum(cl[-i:])/i:,.0f}</small>' for i,col in [(5,'#995700'),(20,'#006e60'),(60,'#7340a6')]))
     if r.get('band'):
      emit(f'<p>정식 구간 {r["band"][0]:,}~{r["band"][1]:,}원<br>손절 {r["stop"]:,}원 · R1 {r["r1"]:,}원 · R2 미확정</p>' if not r.get('r2') else f'<p>정식 구간 {r["band"][0]:,}~{r["band"][1]:,}원<br>손절 {r["stop"]:,}원 · R1 {r["r1"]:,}원 · R2 {r["r2"]:,}원</p>')
     emit('</details>')

    opened=0
    for j,x in enumerate(scored):
     c=x['code'];r=p[c];b=x['bucket'];score=x['watch']
     kind='full' if x['total']!=None else 'draft' if x['draft'] else 'other'
     emit(f"""<section data-early="{int(x['early'])}" data-b="{b}" data-kind="{kind}" data-comparable="{int(score!=None)}"><strong>{esc(r['name'])} · {c}</strong><br><small>{b} · 종가 {r['close']:,}원</small>""")
     if score!=None:emit(f'<div>관찰 비교<b>{n(score)} / 85</b></div>')
     if kind=='full':emit(f'<div>정식 총점<b>{n(x["total"])} / 100</b></div>')
     if c in a and not r['band']:emit('<p>'+esc(a[c]['reason'])+' · '+esc(a[c]['condition'])+'</p>')
     chart(c,r,x['early'] and opened<5)
     opened+=int(x['early'])

     if x['draft']:
      name,(low,high,stop,res),blocks=x['draft']
      emit(f'<p>{name} · 참고용 {low:,}~{high:,}원 · 저점 {stop:,}원 · 저항 {res:,}원<br>{esc(" · ".join(blocks) or "선정 심사 제출")}</p>')
     emit('<p>추세 / 고저점 / 압축·눌림 / 지지·돌파<br>'+ ' · '.join(map(str,x['detail']))+'</p>')
     emit('<details><summary>점수 내역과 공시</summary>')
     for title,val,cap in zip(['차트 구조','거래량·대금','상대강도','주도 섹터','접근성','손익비'],x['parts'],[35,20,15,15,5,10]):
      emit(f'<div>{title}<b>{n(val)} / {cap}</b></div>')
     growth=r.get('growth') or {}
     emit(f"<p>참고 · 매출 증가율 {n(growth.get('sales_yoy_pct'))}% · 영업이익률 {n(growth.get('margin_pct'))}%</p>")
     u=(r.get('source_growth') or {}).get('source_url') or ''
     if u.startswith(('https://dart.fss.or.kr/','https://kind.krx.co.kr/')):emit(f'<a href="{esc(u)}">공시 원문</a>')
     emit('</details></section>')
    emit("""<script>function filterRows(){let n=0,q=document.querySelector('#query').value.trim().toLowerCase(),g=document.querySelector('#group').value;for(let el of document.querySelectorAll('[data-b]')){el.hidden=!((!g||g==='early'&&el.dataset.early==='1'||g===el.dataset.b||g===el.dataset.kind||g==='compare'&&el.dataset.comparable==='1')&&el.querySelector('strong').textContent.toLowerCase().includes(q));if(!el.hidden)n++}document.querySelector('#count').textContent=n+'종목'}filterRows()</script></html>""")

    return f.getvalue(),scored,chosen
