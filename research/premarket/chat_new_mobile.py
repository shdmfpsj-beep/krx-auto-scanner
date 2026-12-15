import json,zipfile,hashlib,html,base64,collections
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from chat_integrated_overlay import score,W
z=Path('rollover.zip')
assert hashlib.sha256(z.read_bytes()).hexdigest()=='ef2e7c19e82590e69573da2c77c0461846ab6d52a948304dbe6e5d811e384918'
a=json.loads(zipfile.ZipFile(z).read('rollover.json'))
d=json.loads(Path('research/premarket/chat_dots_20261214_v4.json').read_text())
assert a['asof']==d['asof']=='20261214' and not a['trade_approved'] and not d['trade_approved']
by={x['code']:x for x in d['rows']}
old=[];pool=[];rows=[]
gd=json.loads(Path('research/premarket/chat_dots_growth_20261214_v4.json').read_text())
assert gd['asof']==a['asof'] and gd['research_only'] and not gd['trade_approved']
growth=[q for q in gd['rows'] if q.get('score') is not None and q.get('research_only') is True and q.get('approved') is False]
gb={q['code']:q for q in growth}
assert len(gb)==len(growth)
for r in a['rows']:
 c=r['code'];q=by.get(c,{});p=r['plan'] or {};g=p.get('geometry') or {};t=p.get('targets') or {};f=q.get('finance') or {}
 excluded=c in ('0126Z0','053030')
 decision='EXCLUDED' if excluded else 'REVIEW' if not q or q.get('decision')=='REVIEW' or not f else 'WATCH'
 old.append(dict(code=c,name=r['name'],after=decision,price_state=p.get('state'),components={},points=0,sector=dict(business_basis=None,peer_only=dict(coverage=None))))
 pool.append(dict(code=c,bars=r['bars'],geometry_validated=p.get('valid') is True and g.get('valid') is True,entry_low=g.get('entry_low'),entry_high=g.get('entry_high'),stop_ref=g.get('stop'),r1_ref=t.get('r1'),rs20pp=100*r['metrics']['rs']))
 # No substitute growth score: existing cumulative evidence adapter requires original payload.
 rows.append(dict(code=c,name=r['name'],decision=decision,finance=f or None,growth_evidence=gb.get(c),sector=q.get('business'),sector_leading=None,duplicate_clear_20d=None,approved=False,price_state=p.get('state'),reference=g if p.get('valid') and not excluded else None,targets=t if p.get('valid') and not excluded else None,reasons=r['reasons']+q.get('engine_reasons',[]),valid_until=None))
s=score(dict(contract=dict(asof=a['asof'],trade_approved=False,delivery_authorized=False),rows=old),dict(asof=a['asof'],candidates=pool),dict(asof=a['asof'],rows=growth),a['asof'])
from work_krx_minimum import evaluate
def attach_existing_gate(x):
    # No current-date clearance packet or complete delivery history supplied.
    # Existing evaluator must preserve UNKNOWN rather than inherit older clearance.
    x['risk_scope']=evaluate({},None,{},None)
    x['core_pass']=not x['risk_scope']['unresolved'] and not x['risk_scope']['excluded']
    x['duplicate_clear_20d']=None
    x['operational_decision']='EXCLUDED' if x['decision']=='EXCLUDED' else 'REVIEW'
    x['operational_reasons']=['MISSING_REGULAR_SESSION_CERTIFICATION','MISSING_VERIFIED_20D_DELIVERY_HISTORY']+[k.upper()+'_UNVERIFIED' for k in x['risk_scope']['unresolved']]
    x['approved']=False
Path('charts').mkdir(exist_ok=True)
parts=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{font:16px system-ui;max-width:720px;margin:auto;padding:12px}article{border:1px solid #aaa;border-radius:10px;padding:12px;margin:12px 0}img{width:100%}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>강현AI PRO ULTIMATE</h1><p>2026-12-14 연구용 / TOP 0 / 정규장 인증 미완료 / 추격 금지 / 미도달 PASS / 매수 승인 없음</p>']
for r,x,y in zip(a['rows'],rows,s['rows']):
 attach_existing_gate(x)
 x['components']=y['new_components'];x['evidence_weight']=y['weight'];x['partial_points']=y['points']
 if x['decision']=='EXCLUDED':continue
 bars=r['bars'];assert len(bars)==60 and bars[-1]['date']==a['asof']
 from datetime import datetime
 weeks=collections.defaultdict(list)
 for b in bars:weeks[datetime.strptime(b['date'],'%Y%m%d').isocalendar()[:2]].append(b)
 wb=[dict(open=v[0]['open'],close=v[-1]['close'],high=max(b['high'] for b in v),low=min(b['low'] for b in v),volume=sum(b['volume'] for b in v)) for v in weeks.values()]
 fig,axes=plt.subplots(3,1,figsize=(9,8),gridspec_kw={'height_ratios':[3,1,2]})
 for ax,bs in [(axes[0],bars),(axes[2],wb)]:
  for i,b in enumerate(bs):
   color='red' if b['close']>=b['open'] else 'blue'
   ax.vlines(i,b['low'],b['high'],color=color);ax.vlines(i,b['open'],b['close'],color=color,linewidth=4)
  ax.grid(alpha=.2)
  if x['reference']:
   g=x['reference'];ax.axhspan(g['entry_low'],g['entry_high'],alpha=.15);ax.axhline(g['stop'],linestyle='--')
   if x['targets'].get('r1'):ax.axhline(x['targets']['r1'],linestyle=':')
 for n in (5,20,60):
  axes[0].plot(range(n-1,60),[sum(b['close'] for b in bars[i-n+1:i+1])/n for i in range(n-1,60)],label='MA'+str(n))
 axes[0].legend();axes[0].set_title(r['code']+' Daily / research only / 2026-12-14')
 axes[1].bar(range(60),[b['volume'] for b in bars]);axes[2].set_title('Weekly (partial boundary weeks)')
 fig.tight_layout();p=Path('charts')/(r['code']+'.png');fig.savefig(p,dpi=110);plt.close(fig)
 parts.append('<article><h2>'+html.escape(r['name'])+'</h2><img src="data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()+'"><pre>'+html.escape(json.dumps(x,ensure_ascii=False,indent=2))+'</pre></article>')
# Preserve independent research leads without inventing price geometry or charts.
seen={x['code'] for x in rows}
for q in gd.get('independent_replay',{}).get('rows',[]):
 c=q['code']
 if c in seen: continue
 assert q['approved'] is False and q.get('reference') is None
 x=dict(code=c,name=q['name'],decision='RESEARCH_WATCH_UNVERIFIED',approved=False,finance=q.get('finance'),growth_evidence=gb.get(c),reference=None,targets=None,valid_until=None,duplicate_clear_20d=None,sector_leading=None,reasons=q.get('engine_reasons',[]),components=dict(structure=None,growth=gb.get(c,{}).get('score'),sector=None,turnover=None,relative_strength=None),chart_status='NOT_AVAILABLE_IN_CANDIDATE_ARTIFACT')
 attach_existing_gate(x)
 rows.append(x);seen.add(c)
 parts.append('<article><h2>'+html.escape(q['name'])+' — independent research WATCH</h2><p>No confirmed entry or chart in this artifact. No trade approval.</p><pre>'+html.escape(json.dumps(x,ensure_ascii=False,indent=2))+'</pre></article>')
Path('mobile.html').write_text(''.join(parts))
Path('mobile.json').write_text(json.dumps(dict(asof=a['asof'],trade_approved=False,regular_session_certified=False,sector_diagnostics=gd.get('sector_coverage'),weights=W,rows=rows),ensure_ascii=False,indent=2))
print(collections.Counter(x['decision'] for x in rows),len(list(Path('charts').glob('*.png'))))
