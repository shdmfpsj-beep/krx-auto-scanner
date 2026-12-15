import argparse, hashlib, html, itertools, json, math
from datetime import datetime
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('growth',type=Path);p.add_argument('rollover',type=Path);p.add_argument('output',type=Path)
a=p.parse_args()
g=json.loads(a.growth.read_text());r=json.loads(a.rollover.read_text())
day='20261214'
assert g['asof']==r['asof']==day and not g['trade_approved'] and not r['trade_approved']
assert not g['regular_session_certified'] and not g['orders_enabled'] and not r['errors']
raw={x['code']:x for x in r['rows']}; rows=g['rows']; exclusions=g['exclusion_audit']
assert len(raw)==len(r['rows'])==48 and len({x['code'] for x in rows+exclusions})==48
assert set(raw)=={x['code'] for x in rows+exclusions}

def dates(b):
    return [datetime.strptime(x['date'],'%Y%m%d').date() for x in b]
def aggregate(b):
    res=[]
    for _,s in itertools.groupby(zip(dates(b),b),lambda e:e[0].isocalendar()[:2]):
        q=[x for _,x in s]
        res.append(dict(date=q[-1]['date'],open=q[0]['open'],close=q[-1]['close'],low=min(x['low'] for x in q),high=max(x['high'] for x in q),volume=sum(x['volume'] for x in q)))
    return res
e=lambda x:html.escape(str(x),quote=True)
money=lambda x:f'{x:,.0f}' if x is not None else '미확인'
pct=lambda x:f'{x:+.2f}%' if x is not None else '미산출'
def chart(data,code,frame):
    lo=min(x['low'] for x in data); hi=max(x['high'] for x in data); span=max(hi-lo,1)
    yn=lambda y:16+(hi-y)/span*134
    dx=345/len(data); w=max(2,min(12,dx*.65)); vmax=max(x['volume'] for x in data)
    parts=[f'<svg role="img" aria-label="{frame} OHLC와 거래량" data-code="{code}" data-day="{day}" data-timeframe="{frame}" viewBox="0 0 426 194">']
    for k in [0,.5,1]:
        y=yn(lo+span*k)
        parts.append(f'<path d="M6 {y:.1f}H350" stroke="#dbe2eb"/><text x="354" y="{y+4:.1f}">{money(lo+span*k)}</text>')
    for i,d in enumerate(data):
        x=6+dx*(i+.5); yo,yc=yn(d['open']),yn(d['close']); col='#a83127' if d['close']>=d['open'] else '#225db0'; v=24*d['volume']/vmax
        parts.append(f'<path d="M{x:.1f} {yn(d["high"]):.1f}V{yn(d["low"]):.1f}" stroke="{col}"/><rect x="{x-w/2:.1f}" y="{min(yo,yc):.1f}" width="{w:.1f}" height="{max(1,abs(yo-yc)):.1f}" fill="{col}"/><rect x="{x-w/2:.1f}" y="{178-v:.1f}" width="{w:.1f}" height="{v:.1f}" fill="{col}" opacity=".45"/>')
    for x,d in [(6,data[0]),(309,data[-1])]:
        parts.append(f'<text x="{x}" y="191">{d["date"][4:6]}/{d["date"][6:]}</text>')
    return ''.join(parts)+'</svg>'

labels={'NO_FRESH_CONFIRMED_PATTERN':'신규 진입 패턴 미확정','MAJOR_UP_STRUCTURE_NOT_CONFIRMED':'상승 구조 미확인','CLOSE_ABOVE_BAND_NO_CHASE':'종가가 참고구간 상단을 넘음. 추격 금지','SHARE_COUNT_CHANGE_CAUSE_UNVERIFIED':'상장주식수 변동 원인 미확인','RECOVERY_PENDING':'가격 회복 대기','TOO_FAR_ABOVE':'가격이 진입 기준에서 너무 멂','OPERATING_PROFIT_YOY_DECLINED':'분기 영업이익 전년비 감소','COMPARABLE_PRIMARY_FINANCE_UNVERIFIED':'비교 가능한 공식 분기 수치 미확인'}
sources={'ARCHIVED_DART_COMPARABLE_QUARTER':'DART 분기보고서 보관본','KIND_QUARTERLY_STATEMENT':'KIND 분기보고서','KIND_PRELIMINARY':'KIND 잠정 공시','ISSUER_IR_NOT_REGULATORY_VALIDATION':'기업 IR (공시 심사와 별도)'}
out=['<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ULTIMATE · 12월 14일 연구판</title><style>body{background:#edf1f7;color:#15253d;font:16px/1.5 system-ui,sans-serif;max-width:670px;margin:auto;padding:14px}header,article{background:white;padding:16px;border-radius:14px;margin:0 0 12px}h1,h2,p{margin:.25em 0 .55em}small,.muted{color:#435773}strong{color:#85330d}details{margin:.55em 0}summary{font-weight:650}svg{width:100%;color:#2d4260}svg text{font-size:11px;fill:#2d4260}a{color:#204484}.badge{border-radius:.5em;background:#fff0d7;padding:.15em .45em}figure{margin:.35em 0}</style><header><h1>강현AI PRO ULTIMATE</h1><p>2026년 12월 14일 종가 기준 · 모바일 연구판</p><p><strong>매수 승인 0건 · 검증 보류</strong></p><p>48개 기술 후보 중 46개 연구 카드, 제약·바이오 제외 2개. 실적 근거 18개. 일별 원본의 정규장 범위는 미인증.</p><p>정규장·주도 섹터·중복 승인 미확인. 미도달 PASS, 추격·분할매수 금지. 아래 가격은 유효한 매수 주문이 아닙니다.</p></header>']
for j in sorted(rows,key=lambda x:(not x['priority'],not x['outside_prior_mobile'],x['code'])):
    c=j['code']; x=raw[c]; b=x['bars']; ds=dates(b); assert len(b)==60 and ds==sorted(set(ds)) and b[-1]['date']==day
    assert j['asof']==day and x['market']==j['market'] and x['name']==j['name'] and b[-1]['close']==j['close_krw'] and not j['approved'] and not j['trade_eligible']
    assert all(all(math.isfinite(d[k]) and d[k]>0 for k in ('open','high','low','close','volume')) and d['low']<=min(d['open'],d['close'])<=max(d['open'],d['close'])<=d['high'] for d in b)
    f=j['finance']; q=j['unapproved_chart_reference']
    label='검증 보류' if j['decision']=='REVIEW' else '연구 관찰'
    out.append(f'<article id="ticker-{c}"><h2>{e(j["name"])} <small>{c}</small></h2><span class="badge">{label} · 매수 승인 없음</span><p>종가 {money(j["close_krw"])}원 · 시장 대비 20일 상대강도 {j["relative_strength_20d_pp"]:+.2f}%p</p><p>사업: {e(j["business"] or "확인 근거 미연결")} · 주도 섹터 미산출</p>')
    if f:
        assert f['published']<=day
        out.append(f'<p>2026년 3분기 매출 {pct(f["sales_yoy_pct"])} · 영업이익 {pct(f["operating_profit_yoy_pct"])} · 이익률 {f["operating_margin_pct"]:.2f}% <a href="{e(f["source_url"])}">{sources[f["evidence_status"]]}</a></p>')
        if f.get('profit_change')=='TURNED_LOSS':out.append('<p>영업적자 전환</p>')
        if f.get('note'):out.append(f'<p class="muted">{e(f["note"])}</p>')
    else:out.append('<p>비교 가능한 공식 실적 수치 미확인</p>')
    if q:
        assert q['risk_pct']<=5 and q['valid_until'] is None
        out.append(f'<p><b>연구 참고구간</b> {money(q["entry_low"])}~{money(q["entry_high"])}원 · 구조손절 {money(q["stop"])}원 ({q["risk_pct"]:.2f}%)</p><p>R1 {money(q["r1"])} · R2 {money(q["r2"])} · 실전 유효기간 없음</p>')
    else:out.append('<p>확정 매수구간·구조손절·저항 없음</p>')
    known=[labels[s] for s in j['engine_reasons'] if s in labels]
    if known:out.append('<p>'+e(' / '.join(known))+'</p>')
    out.append('<details'+(' open' if j['priority'] else '')+'><summary>일봉·주봉 차트</summary><figure><figcaption>일봉 · 60거래일</figcaption>'+chart(b,c,'daily')+'</figure><figure><figcaption>주봉 · 일봉에서 집계. 마지막 주는 12/14 현재까지.</figcaption>'+chart(aggregate(b),c,'weekly')+'</figure></details></article>')
out.append('<footer><h2>제외 기록</h2><ul>'+''.join(f'<li>{e(x["name"])} ({e(x["code"])}) · 제약·바이오 제외</li>' for x in exclusions)+'</ul><p><a href="https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49452968410/artifacts/16839840188">가격 차트의 원본 실행 파일</a></p></footer></html>')
result=''.join(out)
assert result.count('<article ')==46 and result.count('data-timeframe="weekly"')==46 and result.count('data-timeframe="daily"')==46
assert 'ticker-0126Z0' not in result and 'ticker-053030' not in result and 'ticker-035900' in result and '상장주식수 변동 원인 미확인' in result and '기업 IR (공시 심사와 별도)' in result
a.output.write_text(result)
print(f'PASS: 46 ledger-matched cards, 92 dated charts, {len(result.encode())} bytes')
