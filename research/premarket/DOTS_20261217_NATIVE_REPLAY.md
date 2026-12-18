# 12/17 공식 일별 원본으로 기존 NEXTGEN 무발송 재현

- 연구 전용. 정규장 범위 미인증, 운영 승인 없음. C3/NEXTGEN 60거래일 연구 재현이며 별도 65일 V4, 전체시장 성장성·섹터 통합 실행이 아니다.
- 입력: [12/16 정상 원본](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49935541342/artifacts/17061928885), [12/17 공식 일별 CSV](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50211661890/artifacts/17189381058). ZIP 해시와 12/16 원본 120개 파일 해시 일치. 기존 NEXTGEN normalize_payloads → build만 오프라인 실행.
- 대조 12/16: 2,524개 분석, ENTRY_READY 1 / NEAR_ENTRY 3 / WATCH 17. 모든 후보 코드·판정·매수구간·손절·R1/R2가 보관 출력과 정확히 일치.
- 12/17: 2,771행 입력, 2,528개 유효 분석. ENTRY_READY 0 / NEAR_ENTRY 2 / WATCH 10. 참고 구조 3개 모두 12/17 종가가 구간 상단보다 높았다.
- 아모레퍼시픽홀딩스: 종가 28,750 / 상단 28,550, 위험 3.50%, 기존 20일 중복 차단 유지.
- 현대글로비스: 216,500 / 214,000, 위험 4.21%, 재무 REVIEW. 경동나비엔: 64,200 / 62,300, 위험 3.37%, WATCH 및 재무 REVIEW. 둘 다 추격 금지. 기존 공시 성장성 점수는 각각 8.670726, 21.980273/25. 새 점수나 공식 섹터 가점은 산정하지 않았다.
- 종가의 구간 상단 초과를 익일 체결 또는 미도달 PASS로 간주하지 않는다. 5·10·20거래일 성과, 독립 성장주 발굴, 별도 날짜 성과 비교 미완료. 배점과 위험 기준 불변, 주문·발송·예약 변경 없음. 새 Actions 없음.

## 실행 코드
아래 파일은 두 ZIP과 기존 12/16 복원에 사용한 NEXTGEN 모듈을 준비한 상태에서 실행한다.

```python
import csv,io,json,hashlib,sys
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
sys.path.insert(0,'futures/dec16-incident')
from c3_nextgen_operating import build
from c3_nextgen_shadow import normalize_payloads
r=Path('futures/dec18-native'); h=lambda b:hashlib.sha256(b).hexdigest()
a,b=[(r/n).read_bytes() for n in ('raw16.zip','eod17.zip')]
assert h(a)=='8d434cb5aacc4dbc786b7dde86552e3fd63b73bc5d8993a1946924f08954f748'
assert h(b)=='82b4b93c6ff47356711d59bdb60e4db34ff470b40385a95f65d59e91125fd374'
z,e=ZipFile(io.BytesIO(a)),ZipFile(io.BytesIO(b))
m=json.loads(z.read('krx_source_manifest.json')); days=sorted(m['session_dates']); assert len(set(days))==60
hs={q['file']:q['sha256'] for q in m['files']}
eps={'KOSPI':'stk_bydd_trd','KOSDAQ':'ksq_bydd_trd'}
F=('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL'); P={}
for day in days:
 for ep in eps.values():
  f=f'{ep}_{day}.json'; raw=z.read('krx_source/'+f); assert hs[f]==h(raw)
  P[day,ep]=json.loads(raw)['OutBlock_1']
for board,ep in eps.items():
 rows=list(csv.DictReader(io.StringIO(e.read(f'2026-12-17/{board}_official.csv').decode('utf-8-sig'))))
 assert len(rows)==len({v['ticker'] for v in rows})=={'KOSPI':934,'KOSDAQ':1837}[board]
 assert all(v['asof']=='2026-12-17' and v['market']==board for v in rows)
 P['20261217',ep]=[dict(zip(F,[v[k] for k in ('open','high','low','close','volume','turnover_krw')]),ISU_CD=v['ticker'],ISU_NM=v['name']) for v in rows if v['valid_daily_bar']=='True']
def run(ds,expiry):
 s,inv,last,_=normalize_payloads(P,ds)
 ids={(m,c) for m,c,_ in last};s=[x for x in s if (x['market'],x['code']) in ids]
 pack,_,summary=build(s,'LOCAL_RESEARCH_'+ds[-1],expiry)
 keys=('code','name','market','entry_status','entry_low','entry_high','stop_ref','r1_ref','r2_ref','risk_pct','geometry_validated','rs20pp','pattern')
 return {'summary':{k:summary[k] for k in ('asof','valid_data_symbols','states','executable_price_candidates')},'candidates':[{k:x.get(k) for k in keys} for x in pack['candidates']]}
control=run(days,'2026-12-17T15:30:00+09:00')
arch=json.loads(z.read('qualified_chart_pool.json'))['candidates']
def keyed(rows):return {x['code']:tuple(x[k] for k in ('entry_status','entry_low','entry_high','stop_ref','r1_ref','r2_ref')) for x in rows}
assert keyed(control['candidates'])==keyed(arch), (control['summary'],len(arch))
new=run(days[1:]+['20261217'],'2026-12-18T15:30:00+09:00')
output={'research_only':True,'regular_session_certified':False,'live_approved':False,'control_exact_candidate_and_geometry':True,'control':control['summary'],'new':new}
(r/'result.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(output['control'],new['summary'])
print([x for x in new['candidates'] if x['geometry_validated']])
```
