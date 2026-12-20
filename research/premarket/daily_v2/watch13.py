"""Dated, offline WATCH supplement. Run from the directory containing focus.zip."""
import json,hashlib,zipfile,html
from pathlib import Path
f=Path('focus.zip')
z=json.loads((Path(__file__).resolve().parent.parent/'dots_v3_watch_focus_20261218.json').read_bytes())
assert z['observation_only'] and z['focus_sha256']==hashlib.sha256(f.read_bytes()).hexdigest()=='a02293e7ec87ba5de2a3e5191c99c66caee440b069d4f11f6fc71d04317bb421'
assert z['raw_sha256']=='deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988'
d=json.loads(zipfile.ZipFile(f).read('decision.json'))
assert d['asof']==z['asof']=='20261218' and d['official_sector_state']==z['sector_state']=='DATA_PENDING'
lookup={r['code']:r for r in d['rows'] if r['bucket']=='WATCH' and (r['diag']['structure'] or (r['recovery'] and r['compression']))}
assert len(lookup)==len(z['rows'])==13
out=['<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WATCH 13</title><style>body{max-width:600px;margin:auto;padding:14px;background:#eef3f8;font:16px/1.6 system-ui;color:#123654}header,article{border-radius:16px;padding:16px;margin-bottom:12px;background:white}header{background:#123654;color:white}h3{margin:0}b{color:#925317}</style><header>ULTIMATE · 2026.12.18<h2>WATCH 13종목 관찰 기록</h2>정식 진입 계획 0건 · 섹터 미확인<br>과거 참고 가격 · 12월 21일 15시 30분 시한<br>R1은 첫 저항선입니다. 저점 변화는 직전 5일과 최근 5일의 최저가를 비교합니다.</header>']
for q in z['rows']:
    r=lookup.pop(q['code'])
    assert q['existing_diagnostics']==r['diag'] and q['latest_bar']['close']==r['close'] and q['entry_plan'] is r['plan'] is None
    assert q['structure_observed']==r['diag']['structure'] and q['recovery_compression']==bool(r['recovery'] and r['compression'])
    a,b=q['lows_by_5_sessions']
    detail='전일 지지 회복 · 가격폭과 거래량 감소'
    if q['structure_observed']:
        g=r['g']
        assert all(g[k]==q['historical_levels'][k] for k in ['low','high','r1','stop','r2'])
        gap=100*(g['r1']/g['high']-1)
        assert abs(gap-q['upper_to_r1_pct'])<.000051
        detail=f'가격 구조 확인 · 구간 상단 → R1 {gap:.2f}%'
    lines=[detail,f'5일 저점 {a:,} → {b:,}원',r['trend'],r['prices'],r['targets'],r['condition'],' · '.join(r['diag']['gates']) or r['reason']]
    out.append(f'<article><h3>{html.escape(r["name"])} · {r["close"]:,}원</h3><b>'+html.escape(lines[0])+'</b><br>'+'<br>'.join(map(html.escape,lines[1:]))+'</article>')
Path('V3_WATCH13.html').write_text('\n'.join(out))
