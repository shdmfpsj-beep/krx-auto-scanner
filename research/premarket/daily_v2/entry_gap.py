"""Display-only diagnosis. Never convert a cross-check into a certificate."""
import json,hashlib,zipfile,sys
from pathlib import Path
from html import escape
from collections import Counter
from audit_regular_ohlc import audit
base=Path(__file__).parent
frozen='--frozen' in sys.argv
if frozen:
    f=Path('focus.zip')
    assert hashlib.sha256(f.read_bytes()).hexdigest()=='a02293e7ec87ba5de2a3e5191c99c66caee440b069d4f11f6fc71d04317bb421'
    data=json.loads(zipfile.ZipFile(f).read('decision.json'))
    expected=json.loads((base/'dots_krx_ohlc_crosscheck_20261218.json').read_bytes())
    pin=expected['raw_sha256']
else:
    data=json.loads(Path('layers/decision.json').read_bytes())
    actual=json.loads(Path('actual_classification.json').read_bytes())
    assert data['asof']==actual['asof']
    pin=actual['source_sha256']
day=data['asof']
assert not data['trade_approved'] and not data['delivery_authorized']
folder=Path('krx_exports')
ref=base/'evidence_refs'/('crosscheck_'+day+'.sha256')
proof=audit(day,Path('raw.zip').read_bytes(),pin,folder,ref.read_text().strip() if ref.exists() else None)
if frozen and not ref.exists():assert proof==expected
groups=['구조·기술 조건 모두 미충족','기술 조건 충족 · 구조 미확정','구조 확인 · 기술 조건 미충족','구조·기술 조건 모두 충족']
out=Path('audit');out.mkdir(exist_ok=True)
rows=[]
for r in data['rows']:
    if r['bucket']!='WATCH':continue
    d=r['diag']
    assert r['date']==day and d['formal_candidate']==(d['structure'] and d['technical_scope'])
    group=int(d['structure'])*2+int(d['technical_scope'])
    rows.append(dict(code=r['code'],name=r['name'],group=groups[group],gates=d['gates'],state=d['state'],
        band=r['prices'],condition=r['condition'],reason=r['reason'],expiry=r['expiry'],has_levels=bool(r['g'])))
counts=Counter(r['group'] for r in rows)
page=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WATCH 진입 조건</title><style>body{background:#eef4f8;color:#183248;margin:auto;max-width:620px;padding:12px;font:15px/1.6 system-ui}header,details{padding:14px;margin:8px 0;border-radius:14px;background:white}header{background:#103048;color:white}summary{cursor:pointer}h2{margin:4px 0}b{color:#09685a}input{width:100%;box-sizing:border-box;padding:12px;font:inherit;border:1px solid #bfd1db;border-radius:10px}small{color:#526b80}</style>''',
 f'<header>ULTIMATE · {day} 종가<h2>WATCH {len(rows)}종목 진입 조건</h2>관찰 전용 · 매수 미승인 · 무발송</header><p>구조는 NEXTGEN의 가격 패턴 판정입니다. 기술 조건에는 거래대금과 상대강도 등이 포함됩니다. 두 조건을 충족해도 현재 가격과 정식 진입 구간을 별도로 확인해야 합니다.</p>']
for i,g in enumerate(groups):page.append(f'<div>{g}　<b>{counts[g]}개</b></div>')
page.append("""<p><input placeholder="종목명 또는 코드 검색" oninput="for(let d of document.querySelectorAll('details'))d.hidden=!d.querySelector('summary').textContent.toLowerCase().includes(this.value.toLowerCase())"></p>""")
for r in sorted(rows,key=lambda r:(-groups.index(r['group']),r['code'])):
    page.append(f"<details><summary>{escape(r['name'])} · {escape(r['code'])}<br><small>{r['group']}</small></summary>"+'<br>'.join(escape(s) for s in dict.fromkeys([*r['gates'],r['reason'],r['band'],r['condition'],'분석 시한 '+r['expiry']]))+'</details>')
(out/f'V3_entry_{day}.html').write_text('\n'.join(page)+'</html>')
(out/f'V3_entry_{day}.json').write_text(json.dumps(dict(asof=day,crosscheck=proof,counts=counts,rows=rows,observation_only=True),ensure_ascii=False,indent=2))
print('ENTRY_GAP',day,proof['status'],[counts[g] for g in groups])
