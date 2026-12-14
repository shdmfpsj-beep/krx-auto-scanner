"""Read-only mobile preview from existing approved-for-research artifacts."""
import json,html,sys,collections,zipfile,base64,re
from pathlib import Path
def load(p): return json.loads(Path(p).read_text())
old,overlay,independent,leads=map(load,sys.argv[1:5])
day=old['contract']['asof']
assert day==overlay['asof']==independent['asof']
assert not old['contract']['trade_approved'] and not overlay['trade_approved'] and not independent['trade_approved']
base={r['code']:r for r in old['rows']}
source={r['code']:r for r in leads}
rows=[]
for r in overlay['rows']:
    o=base[r['code']]
    assert r['decision']==o['after']
    rows.append(dict(r,price_state=o.get('price_state'),plan=o.get('nextgen'),weekly=o.get('weekly'),reasons=o.get('reasons'),sector=o.get('sector')))
for r in independent['rows']:
    assert r['code'] not in base and not r['approved']
    rows.append(dict(r,reported_finance=source[r['code']],points=None))
out=dict(asof=day,mode='RESEARCH_PREVIEW',trade_approved=False,rows=rows)
Path('mobile.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
esc=lambda x:html.escape(str(x))
parts=['<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>강현AI PRO ULTIMATE</title><style>body{font:16px system-ui;max-width:640px;margin:auto;padding:16px;background:#f5f6f8;color:#172033}article{background:white;border:1px solid #ddd;border-radius:12px;padding:16px;margin:12px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}small{color:#555}</style><h1>강현AI PRO ULTIMATE</h1>',f'<p>기준일 {esc(day)} · 연구 미리보기 · 매수 승인 없음</p>']
counts=collections.Counter(r['decision'] for r in rows)
parts.append('<p>'+esc(dict(counts))+'</p>')
charts={}
if len(sys.argv)>5:
    with zipfile.ZipFile(sys.argv[5]) as z:
        for n in z.namelist():
            if not n.lower().endswith('.png') or day not in n: continue
            matches=set(re.findall(r'(?<!\d)\d{6}(?!\d)',Path(n).name)) & {r['code'] for r in rows}
            if len(matches)==1:
                c=matches.pop()
                if c not in charts: charts[c]=base64.b64encode(z.read(n)).decode('ascii')
for r in rows:
    if r['code'] in charts:
        chart='<p>기존 기준일 차트 · 분류는 최신 통합 결과 참조</p><img style="width:100%;height:auto" alt="기존 차트" src="data:image/png;base64,'+charts[r['code']]+'">'
    else: chart='<p>차트 미확인</p>'
    parts.append('<article><h2>'+esc(r['name'])+' <small>'+esc(r['code'])+'</small></h2><p>'+esc(r['decision'])+' · 점수 '+esc(r.get('points') if r.get('points') is not None else '미확인')+'</p><p>추격 금지 · 미도달 PASS · 과거 계획 실전 사용 금지</p>'+chart+'<details><summary>근거 및 기존 매매계획</summary><pre>'+esc(json.dumps(r,ensure_ascii=False,indent=2))+'</pre></details></article>')
Path('mobile.html').write_text(''.join(parts)+'</html>')
