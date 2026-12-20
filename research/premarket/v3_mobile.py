"""Offline mobile view for the verified 20261218 snapshot only."""
import json,html,io,zipfile,hashlib
esc=html.escape

def render(payload,s,d,chosen,raw):
    if s['asof']!=d['asof'] or d['asof']!=chosen['asof'] or d['asof']!='20261218':
     raise ValueError('snapshot mismatch')
    with zipfile.ZipFile(io.BytesIO(payload)) as bundle:
     a={x['code']:x for x in json.loads(bundle.read('V3_entry_20261218.json'))['rows']}
    rows=d['rows']
    if d["watch65"]!=261 or d["ranked"]!=1 or chosen["states"]!={"NO_CONFIRMED_ENTRY_BAND":350,"TOO_FAR_ABOVE_BAND":1}:raise ValueError("frozen coverage changed")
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
    s='<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ULTIMATE · 12.18 항목별 점수</title>\n<style>body{overflow-wrap:anywhere}input{box-sizing:border-box}body{max-width:640px;margin:auto;background:#edf2f5;color:#143048;font:16px/1.6 system-ui;padding:14px;word-break:keep-all}header,article{padding:17px;background:white;margin-bottom:13px;border-radius:16px}header{background:#112c44;color:white}h1,h2{margin:4px 0}small{font-size:14px}b,a{color:#007362}svg{display:block;width:100%;margin:10px 0}input{font:inherit;padding:10px;width:90%;border:1px solid #9bafb9;border-radius:8px}summary{cursor:pointer}p{margin:8px 0}</style>\n\n<style>summary{padding:8px 0}section{padding:12px;background:white;border-radius:12px;margin:8px 0}section div{display:flex;justify-content:space-between;border-top:1px solid #edf2f5;padding:4px}select{font:inherit;border:0;background:white;padding:9px}input{width:100%;margin:8px 0}</style>\n'
    def emit(s):print(s,file=f)
    emit(s.split('<header>')[0].replace('항목별 점수','관찰 후보'))
    emit("""<style>svg{display:block;width:100%}section{padding:12px;margin:12px 0;background:white;border-left:4px solid #9cb8c9}section[data-kind=full]{border-color:#007362}section p{margin:6px 0}select{max-width:100%}h2{font-size:21px}summary{font-weight:bold}header b{color:#8be8ce}</style>
    <header>ULTIMATE V3　 /　2026.12.18 종가<h1>"""+esc(chosen["decision"])+" · TOP "+str(len(chosen["top"]))+"""</h1>정식 총점 1종목　 /　관찰 비교 261종목<p>정식 구간 미확정 350종목 · 상단 초과 1종목<br>추격 금지 · 매수 승인 없음</p></header>
    <section><b>관찰 비교는 차트 제외 65점 만점</b><p>성장성 25 · 수익성 20 · 업종 15 · 대금과 상대강도 5. 네 항목이 모두 있는 WATCH 종목을 비교점수 순으로 표시합니다. 매수 순위가 아닙니다.</p>
    <details><summary>자료 기준과 미확인 항목</summary>3분기 단독 연결 실적 349건을 사용했습니다. 성장성은 매출 증가 8점, 영업이익 증가 8점, 이익률 5점, 이익률 개선 4점입니다. 수익성은 영업이익률 1%당 1점입니다. 공시 정정 이력은 별도로 재검증하지 않았습니다. 업종 비교 340건은 복수 기간 주도 미충족으로 0점이며, 나머지 11건은 미확인입니다. 대시는 미확인을 뜻합니다. 참고 차트 점수는 정식 총점과 매수 판단에서 제외했습니다.</details></section>
    <small>KRX 원시 일봉 · 빨강 상승, 파랑 하락 · 60일선은 마지막 값만 점으로 표시합니다. 과거 기준 자료이며 12월 21일 15시 30분 이후 매매 판단에 사용하지 마세요.</small><input id="query" placeholder="현재 필터에서 종목명 또는 코드 검색" oninput="filterRows()"><select id="group" onchange="filterRows()"><option value="compare">관찰 비교 65점</option><option value="full">정식 총점</option><option value="ref">참고 차트 보유</option><option value="WATCH">전체 WATCH</option><option value="EXCLUDED">제외 종목</option><option value="">전체 종목</option></select>　<span id="count"></span>""")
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

    for j,x in enumerate(sorted(rows,key=lambda x:-(x['watch_score_65'] if x['watch_score_65']!=None else -1))):
     c=x['code'];r=p[c];b=x['bucket'];ref=x['reference_chart'];score=x['watch_score_65']
     kind='full' if x['total']!=None else 'ref' if ref!=None else 'other'
     emit(f"""<section data-b="{b}" data-kind="{kind}" data-comparable="{int(score!=None)}"><strong>{esc(x['name'])} · {c}</strong><br><small>{b} · 종가 {r['close']:,}원</small>""")
     if score!=None:emit(f'<div>관찰 비교<b>{n(score)} / 65</b></div>')
     if kind=='full':emit(f'<div>정식 총점<b>{n(x["total"])} / 100</b></div>')
     if c in a:emit('<p>'+esc(a[c]['reason'])+' · '+esc(a[c]['condition'])+'</p>')
     chart(c,r,j<5)
     if ref!=None:emit(f'<small>참고 차트 {n(ref)} / 35 · 정식 구간 미확정</small>')
     emit('<details><summary>점수 내역과 공시</summary>')
     for title,k in zip(['정식 차트','성장성','수익성','주도 섹터','거래대금·상대강도'],d['weights']):
      emit(f'<div>{title}<b>{n(x["points"][k])} / {d["weights"][k]}</b></div>')
     u=(r.get('source_growth') or {}).get('source_url') or ''
     if u.startswith(('https://dart.fss.or.kr/','https://kind.krx.co.kr/')):emit(f'<a href="{esc(u)}">공시 원문</a>')
     emit('</details></section>')
    emit("""<script>function filterRows(){let n=0,q=document.querySelector('#query').value.trim().toLowerCase(),g=document.querySelector('#group').value;for(let el of document.querySelectorAll('[data-b]')){el.hidden=!((!g||g===el.dataset.b||g===el.dataset.kind||g==='compare'&&el.dataset.comparable==='1')&&el.querySelector('strong').textContent.toLowerCase().includes(q));if(!el.hidden)n++}document.querySelector('#count').textContent=n+'종목'}filterRows()</script></html>""")

    return f.getvalue()
