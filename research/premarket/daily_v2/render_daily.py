from labels import geometry
import json,zipfile,hashlib,re,base64,html,io,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Rectangle
raw,classified,out,day=sys.argv[1:5]
assert re.fullmatch(r'\d{8}',day)
from datetime import datetime
label=datetime.strptime(day,'%Y%m%d').date().isoformat()
z=zipfile.ZipFile(raw); d=json.loads(zipfile.ZipFile(classified).read('actual_classification.json')); rows=d['candidate_disposition']; assert len({r['code'] for r in rows})==len(rows)
assert not d['trade_approved'] and not d['delivery_authorized']
pin=hashlib.sha256(Path(raw).read_bytes()).hexdigest()
assert all(r['panel_hash']==pin for r in rows)
assert d['asof']==day and d['source_sha256']==pin
assert z.testzip() is None
assert d['decision'] in ('HOLD','CASH','RESEARCH_TOP')
charts={re.search(r'_(\d{6})_all_candidate\.png$',n).group(1):z.read(n) for n in z.namelist() if re.search(r'_(\d{6})_all_candidate\.png$',n)}
charts={k:v for k,v in charts.items() if k in {r['code'] for r in rows}}
if len(sys.argv)>5:
 with zipfile.ZipFile(sys.argv[5]) as previous:
  old=json.loads(previous.read('actual_classification.json'))
  assert old['source_sha256']==pin and old['asof']==day and len(old['candidate_disposition'])==28
  index={r['code']:r for r in rows}
  for row in old['candidate_disposition']:
   c=row['code']
   assert index[c]==row
   charts[c]=previous.read('mobile/charts/'+c+'.png')
series={r['code']:[] for r in rows if r['code'] not in charts}
for n in z.namelist():
 if not re.fullmatch(r'krx_live_attempt/(stk|ksq)_bydd_trd_\d{8}\.json',n):continue
 for x in json.loads(z.read(n))['OutBlock_1']:
  if x['ISU_CD'] in series:
   try: series[x['ISU_CD']].append([x['BAS_DD']]+[float(x[k].replace(',','')) for k in ['TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL']])
   except ValueError: pass
out=Path(out);out.mkdir(exist_ok=True); (out/'charts').mkdir(exist_ok=True)
def chart(r):
 f=pd.DataFrame(series[r['code']],columns=['date','open','high','low','close','volume']).sort_values('date'); assert len(f)==60 and f.date.is_unique and f.iloc[-1].close==r['close'] and pd.Timestamp(f.iloc[-1].date).strftime('%Y%m%d')==day
 f.index=pd.to_datetime(f.date); w=f.resample('W-FRI').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna(); w=w[w.index<=f.index[-1]]
 fig,axes=plt.subplots(3,1,figsize=(9,9),gridspec_kw={'height_ratios':[3,1,2]},layout='constrained'); g=(r.get('source_growth') or {}).get('reference_geometry') or {}
 if r.get('band'): g=dict(low=r['band'][0],high=r['band'][1],stop=r.get('stop'),r1=r.get('r1'),r2=r.get('r2'))
 for ax,t in [(axes[0],f),(axes[2],w)]:
  for i,(_,v) in enumerate(t.iterrows()):
   c='#c62828' if v.close>=v.open else '#1565c0';ax.vlines(i,v.low,v.high,color=c);ax.add_patch(Rectangle((i-.3,min(v.open,v.close)),.6,max(abs(v.close-v.open),.1),color=c))
  for k in ([5,20,60] if ax==axes[0] else [5,10]):ax.plot(range(len(t)),t.close.rolling(k).mean(),marker='o' if len(t)==k else None,label=f'MA{k}')
  if g.get('low') and g.get('high'):ax.axhspan(g['low'],g['high'],alpha=.12,color='green')
  for k in ['stop','r1','r2']:
   if g.get(k):ax.axhline(g[k],linestyle='--',label=k)
  ax.set_xlim(-1,len(t));ax.set_xticks(range(0,len(t),max(1,len(t)//6)),[v.strftime('%m/%d') for v in t.index[::max(1,len(t)//6)]]);ax.legend(fontsize=8);ax.grid(alpha=.15)
 axes[0].set_title(r['code']+' | Daily | Research only');axes[2].set_title('Completed weekly bars');axes[1].bar(range(len(f)),f.volume,color='#64748b');axes[1].set_title('Volume');b=io.BytesIO();fig.savefig(b,format='png',dpi=120);plt.close(fig);return b.getvalue()
e=html.escape;parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ULTIMATE '+day+'</title><style>body{font-family:system-ui;background:#f1f5f9;color:#172033;max-width:850px;margin:auto;padding:12px}article{background:white;border:1px solid #ddd;border-radius:12px;padding:14px;margin:14px 0}img{width:100%;height:auto}small{color:#475569}h2{font-size:19px}p{line-height:1.5}</style><h1>강현AI PRO ULTIMATE</h1><p>'+label+' 기준 · 연구용 '+e(d['decision'])+' · 실전 승인 0 · 정규장 미인증 · 중복 이력 '+('확인' if d['duplicate_scope_verified'] else '미확인')+' · 성장성 자료 '+('대기' if d['growth_status']=='DATA_PENDING' else '연결')+'. 독립 차트의 가격선은 참고용이며 매수 승인 아님.</p><p>'+e(str(d['disposition_counts']))+'</p>'];missing=[]
if len(sys.argv)>5:
 parts.append('<p>추가 성장주 연구 · 동일 공시 비교금액 대조 · 정정 이력 미인증 · 참고구간은 정식 매수 신호가 아닙니다.</p><input aria-label="종목 검색" placeholder="종목명 또는 코드 검색" style="width:95%;padding:12px;font-size:17px" oninput="document.querySelectorAll(&quot;article&quot;).forEach(a=>a.hidden=!a.querySelector(&quot;h2&quot;).textContent.toLowerCase().includes(this.value.trim().toLowerCase()))">')
for r in sorted(rows,key=lambda x:({'REVIEW':0,'WATCH':1,'EXCLUDED':2}.get(x['bucket'],3),x['code'])):
 c=r['code'];g=r.get('source_growth') or {};s=r['research_score'];p=charts.get(c);kind='기존 원본 PNG'
 if p is None:
  kind='독립 연구 일봉·주봉'
  try:p=chart(r)
  except Exception as ex:missing.append((c,str(ex)))
 parts.append(f'<article><h2>{e(r["name"])} ({c}) · {r["bucket"]}</h2><p style="font-weight:bold;border:2px solid #9a3412;padding:8px">실전 매수 미승인 — {e(r["bucket"])} · 아래 가격 및 원본 차트는 연구 참고용이며 가격 도달만으로 매수 승인되지 않습니다.</p><p>종가 {r["close"]:,}원 · 확인 점수 {s["observed_points"]} / 확인 배점 {s["observed_weight"]} (100점 만점 환산 아님)</p><p>참고 가격 구조 (매수 지시 아님) {e(str(r.get("band")))} · 참고 손절 {r.get("stop")} · R1 {r.get("r1")} · R2 {r.get("r2")}</p><p>독립 연구 참고 구조 (매수 지시 아님): {e(geometry(g))}</p><p>성장성 {("· 9개월 누적 " if g.get("score_period")=="NINE_MONTH_CUMULATIVE" else "")}{s["components"].get("growth") if s["components"].get("growth") is not None else "미확인"} / 25 · 주도 섹터 {s["components"].get("sector") if s["components"].get("sector") is not None else "미확인"} · 실전 승인 없음</p>')
 from labels import explain, validity, SUPPORT
 if g.get('finance_asof'):
  parts.append('<p>재무 근거 '+e(g['finance_asof'])+' 기준 · 이후 정정 이력 미인증</p>')
 if r.get('prior_support_observation'):
  parts.append('<p>전일 지지 관찰 · '+e(SUPPORT[r['prior_support_observation']['state']])+' · 점수 미반영</p>')
 parts.append('<p>유효기간 '+e(validity(r,d))+' · 분류 근거 '+e(explain(r))+'</p>')
 if p:
  (out/'charts'/f'{c}.png').write_bytes(p);parts.append(f'<small>{kind} · 이미지 내부 매수구간도 연구 참고용</small><img loading="lazy" alt="{c} chart" src="data:image/png;base64,{base64.b64encode(p).decode()}">')
 else:parts.append('<p>차트 생성 불가</p>')
 parts.append('</article>')
assert not missing and len(list((out/'charts').glob('*.png')))==len(rows)
parts.append('</html>');(out/'mobile.html').write_text(''.join(parts).replace('None','미확인'));(out/'audit.json').write_text(json.dumps({'rows':len(rows),'original_png':len(charts),'independent_png':len(series)-len(missing),'missing':missing,'trade_approved':False},ensure_ascii=False));print((out/'audit.json').read_text())
