"""Summarise existing reasons without reclassifying."""
from pathlib import Path
from collections import Counter
from html import escape
import json,zipfile,hashlib,sys
if '--frozen' in sys.argv:
    p=Path('evidence.zip')
    assert hashlib.sha256(p.read_bytes()).hexdigest()=='25858823d6ac4be18f0a1d2a388a5d22c480c8a0880a7080b7b19b81b3d4b5c4'
    d=json.loads(zipfile.ZipFile(p).read('actual_classification.json'))
else:d=json.loads(Path('actual_classification.json').read_bytes())
assert d['trade_approved'] is False and d['delivery_authorized'] is False
rows=[r for r in d['candidate_disposition'] if r['bucket']=='WATCH']
counts=Counter(k for r in rows for k in dict.fromkeys(r['reasons']))
day=d['asof']
out=Path('audit')
out.mkdir(exist_ok=True)
result=dict(asof=day,source_sha256=d['source_sha256'],buckets=d['disposition_counts'],watch_reason_counts=counts,
            evidence=d.get('evidence_audit'),delivery_authorized=False,trade_approved=False,
            watch=[dict(code=r['code'],name=r['name'],reasons=r['reasons']) for r in rows])
(out/f'V3_reasons_{day}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
labels={'NO_CONFIRMED_ENTRY_BAND':'정식 진입 구간 미확정','TOO_FAR_ABOVE_BAND':'진입 구간 상회','MISSING_REGULAR_SESSION_CERTIFIED':'정규장 증빙 미확인','OBSERVATION_ONLY_IN_ARCHIVE':'과거 관찰 자료만 존재','HALT_UNVERIFIED':'거래정지 여부 미확인','MANAGEMENT_UNVERIFIED':'관리종목 여부 미확인','LIQUIDATION_UNVERIFIED':'정리매매 여부 미확인','DELISTED_UNVERIFIED':'상장폐지 여부 미확인','DELISTING_RISK_UNVERIFIED':'상장폐지 위험 미확인','AUDIT_OPINION_UNVERIFIED':'감사의견 미확인','GOING_CONCERN_UNVERIFIED':'계속기업 관련 사항 미확인','CAPITAL_IMPAIRMENT_UNVERIFIED':'자본잠식 여부 미확인','INSOLVENCY_UNVERIFIED':'부도 여부 미확인','RIGHTS_UNVERIFIED':'권리 변동 미확인'}
page=['''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WATCH 사유</title><style>body{font:16px/1.6 system-ui;margin:auto;max-width:580px;padding:14px;background:#eff4f7;color:#17324b}header,details{padding:12px;border-radius:12px;background:white;margin-bottom:8px}header{background:#14314a;color:white}summary{cursor:pointer}b{float:right;color:#08685a}input{padding:12px;width:100%;box-sizing:border-box;font:inherit}</style>''',f'<header>ULTIMATE · {day}<h2>WATCH {len(rows)}종목 선정 사유</h2>미확인은 해당 문제가 실제로 발생했다는 뜻이 아닙니다. 사유는 중복 집계됩니다.</header>']
for k,n in counts.most_common():
    names=' · '.join(escape(r['name']) for r in rows if k in r['reasons'])
    page.append(f'<details><summary><b>{n}개</b>{escape(labels.get(k,k))}</summary>{names}</details>')
page.append("""<input type="search" placeholder="종목명 또는 코드" oninput="for(const x of document.querySelectorAll('article'))x.hidden=!x.textContent.toLowerCase().includes(this.value.toLowerCase())">""")
for r in rows:
    page.append('<article><details><summary>'+escape(r['name']+' '+r['code'])+'</summary>'+'<br>'.join(escape(labels.get(k,k)) for k in r['reasons'])+'</details></article>')
(out/f'V3_reasons_{day}.html').write_text('\n'.join(page)+'</html>')
print('WATCH_REASON_COUNTS',day,len(rows),counts['NO_CONFIRMED_ENTRY_BAND'],counts['TOO_FAR_ABOVE_BAND'])
