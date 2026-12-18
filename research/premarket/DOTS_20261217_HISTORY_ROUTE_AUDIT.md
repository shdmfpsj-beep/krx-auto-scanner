# DOTS 2026-12-18: 증분 수집 실행 경로 및 65일 이력 독립 검증

## 확인한 두 가지 별도 병목
1. [WORK 무발송 증분 수집 YAML](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/8a7415c92f3123dcbb52c14d570621667b7630c4/.github/workflows/work_krx_incremental_validation.yml)은 WORK의 지정 경로 push와 workflow_dispatch만 받고 job도 WORK ref로 한정한다. main d3272081431eedc5fe21acc530711e079eba5e01 디렉터리에는 동일 파일이 없다. Actions 카탈로그에서 active(ID 448989394)인 것과 수동 발행이 가능하다는 것은 별개다. [GitHub 공식 수동 실행 문서](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)는 기본 브랜치의 workflow 등록이 필요하다고 명시한다. 단순히 --ref만 바꾸거나, main에서 해당 YAML을 그대로 호출해 이 조건이 해결된다고 가정하지 않는다.
2. 기존 수집 50181518661 / 50186176577의 timeout과 위 등록 문제는 별개다. [50211661890 / 17189381058](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50211661890/artifacts/17189381058)에 12/17 KRX 공식 일별 2,771행이 존재하되 정규장 범위 미인증이다. [후속 caller 50211759418 / 17189815646](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50211759418/artifacts/17189815646)은 연구 결과를 저장했지만 로그상 연속 이력 0·분석 적격 0·매수 승인 false. [운영 재검증 50220992286](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50220992286)은 입구에서 GUARD_PRIOR_ARTIFACT_UNVERIFIED로 멈췄고 verify/dispatch는 건너뛰었다. 정상 분석 후 무후보가 아니라 HOLD다.

## 이번 신규 오프라인 검산
main d327208의 `scripts/c3_source_recovery_analysis_v1.py`에서 `extended_history`를, 실제 caller가 고정한 엔진 54e7120b01966930e176d431e85b679347210c41의 `scripts/c3_daily_research_v8.py`에서 `histories`를 AST로 **함수 본문 그대로** 실행했다. 새 거래일 종목 집합과 가격은 고정하고 최근 이력만 바꿨다. 60일 0개 대 보관 자료 65일 2,499개(코스피 869, 코스닥 1,630). 두 함수의 통과 종목과 종목별 가격 접미 이력 일치. 272개는 65연속일 미충족. 앞서 확인한 양수 OHLC만의 2,521개와 달리 거래량·거래대금, 유효 OHLC, 이름 및 급격한 가격 변화/이력 단절을 적용한다.

공식 기업행위 목록·실제 벤치마크와 등록된 운영 패널은 이번 실행에 입력하지 않았으며, 본 날짜 그리드는 보관 원본의 양 시장 거래일이다. 2,499는 **오프라인 연속 이력 통과 수**, 운영 분석 적격 종목·새 성장주 수·실전 매수 후보 수가 아니다. 정규장 인증, 정확한 기준일 기준 업종 5/10/20, 동일 조건의 독립 성과 비교 및 실제 체결 검증은 미완료. 과거 사례는 탐색 자료로 보존하며 점수·위험 기준·운영 브랜치와 예약은 변경하지 않았다. KRX 재수집 및 새 Actions·발송·주문 없음.

## WORK 인계
```text
동일 거래일 공식 정규장·권리변동 증빙을 먼저 확인한다. 기존 보관 원본으로
65일 연속 이력을 공급하는 무발송 입력 경로를 검증한다. 증분 수집 코드와
수동 발행 경로를 분리하고, 파일 존재·트리거·job ref 조건을 각각 검증한다.
미인증/이력 미충족은 HOLD로 유지한다. main 등록·배포는 사용자 승인 전 금지.
```

## 다음 DOTS 검증
```text
12/17 기준 공식 업종·권리변동 및 벤치마크를 확보하면 같은 원본을 양쪽에
사용해 기존 방식과 기존 연구안을 별도 거래일에 비교한다. 4개 복기 사례는
독립 표본에서 제외한다. 가격구간 도달, 체결 미확인, 종가 손절, 5/10/20일
관측을 분리하고 미성숙 기간은 미확정으로 둔다. 배점 35/25/20/15/5 유지.
```

## 실행 출력
```json
{
  "asof": "2026-12-17",
  "market_rows": 2771,
  "action_events_verified": false,
  "regular_session_certified": false,
  "run_scope": "history functions only; no classification or trading",
  "archive_hashes": {
    "raw16.zip": "8d434cb5aacc4dbc786b7dde86552e3fd63b73bc5d8993a1946924f08954f748",
    "eod17.zip": "82b4b93c6ff47356711d59bdb60e4db34ff470b40385a95f65d59e91125fd374",
    "nextgen-1203.zip": "115599cf4398544a077392b6423e74b93b763fa1107885430bce49b918036e37"
  },
  "tests": {
    "latest_60_only": {
      "sessions": 60,
      "continuous": 0,
      "excluded": {
        "CONTINUOUS_VALID_HISTORY_LT_65": 2771
      },
      "by_market": {},
      "matching_price_suffix": true
    },
    "existing_archive_65": {
      "sessions": 65,
      "continuous": 2499,
      "excluded": {
        "CONTINUOUS_VALID_HISTORY_LT_65": 272
      },
      "by_market": {
        "KOSPI": 869,
        "KOSDAQ": 1630
      },
      "matching_price_suffix": true
    }
  }
}
```

## 재현
임의 작업 폴더 아래 `futures/dec18-native/`에 위 해시의 raw16.zip, eod17.zip,
main_analysis.py 및 engine_history.py(위 고정 SHA의 소스 두 파일), 다음 스크립트를 두고
`futures/nextgen-1203.zip`에는 기존 12/3 원본(위 원본 해시로 식별)을 둔다. `python futures/dec18-native/compare_history.py`를 실행한다.

```python
import csv,gzip,hashlib,io,json,math,os
from collections import defaultdict,deque,Counter
from pathlib import Path
from zipfile import ZipFile
r=Path(__file__).resolve().parent
root=r.parent.parent
H=lambda b:hashlib.sha256(b).hexdigest()
inputs=[
(r/'raw16.zip','8d434cb5aacc4dbc786b7dde86552e3fd63b73bc5d8993a1946924f08954f748'),
(r/'eod17.zip','82b4b93c6ff47356711d59bdb60e4db34ff470b40385a95f65d59e91125fd374'),
(root/'futures/nextgen-1203.zip','115599cf4398544a077392b6423e74b93b763fa1107885430bce49b918036e37')]
for p,h in inputs: assert H(p.read_bytes())==h,p
z,e,b=[ZipFile(p) for p,_ in inputs]
m=json.loads(z.read('krx_source_manifest.json'))
hs={q['file']:q['sha256'] for q in m['files']}
ds=sorted(m['session_dates'])
assert len(set(ds))==60 and ds[-1]=='20261216'
early=['20260914','20260915','20260916','20260917']
iso=lambda d:d[:4]+'-'+d[4:6]+'-'+d[6:]
F=('open','high','low','close','volume','turnover_krw')
R=('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')
boards={'KOSPI':'stk_bydd_trd','KOSDAQ':'ksq_bydd_trd'}
day='2026-12-17'
prices={}
for board in boards:
 rows=list(csv.DictReader(io.StringIO(e.read(f'{day}/{board}_official.csv').decode('utf-8-sig'))))
 assert len(rows)==len({v['ticker'] for v in rows})=={'KOSPI':934,'KOSDAQ':1837}[board]
 for v in rows:
  assert v['asof']==day and v['market']==board and v['ticker'] not in prices
  prices[v['ticker']]=v
P=[]; previous_board={}
for d in early+ds:
 for board,ep in boards.items():
  f=f'{ep}_{d}.json'
  raw=(b if d in early else z).read('krx_source/'+f)
  if d not in early: assert H(raw)==hs[f]
  seen=set()
  for v in json.loads(raw)['OutBlock_1']:
   t=v['ISU_CD'];assert t not in seen;(seen.add(t))
   if t not in prices or prices[t]['market']!=board:continue
   vals={k:(str(v.get(a,'')).replace(',','').strip() or 'nan') for k,a in zip(F,R)}
   P.append(dict(vals,ticker=t,name=v['ISU_NM'],date=iso(d)))
def extract(file,fn):
 import ast
 s=(r/file).read_text()
 n=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==fn)
 return ast.get_source_segment(s,n)
env=dict(globals(),digest=lambda p:H(Path(p).read_bytes()))
for file,fn in [('main_analysis.py','extended_history'),('engine_history.py','histories')]:
 exec(extract(file,fn),env)
def run(label,dates,rows):
 panel=r/(label+'.csv.gz')
 with gzip.open(panel,'wt') as f:
  w=csv.DictWriter(f,fieldnames=('date','ticker','name')+F);w.writeheader();w.writerows(rows)
 audit=dict(reference_rebase_candidates=[],panel_sha256=H(panel.read_bytes()))
 ap=r/(label+'-audit.json');ap.write_text(json.dumps(audit))
 h,out=env['histories'](panel,ap,prices,{},dates,day)
 ext,bars=env['extended_history'](panel,audit,prices,{},dates,day)
 assert h.keys()==ext.keys()
 for t in h:
  assert [{k:v for k,v in row.items() if k not in ('segment','tradable','action_boundary')} for row in h[t]]==[{k:v for k,v in row.items() if k not in ('segment','tradable','action_boundary')} for row in ext[t][-90:]],t
 return dict(sessions=len(dates),continuous=len(h),excluded=dict(Counter(out.values())),by_market=dict(Counter(prices[t]['market'] for t in h)),matching_price_suffix=True)
dates=list(map(iso,early+ds))+[day]
result=dict(asof=day,market_rows=len(prices),action_events_verified=False,regular_session_certified=False,run_scope='history functions only; no classification or trading',archive_hashes={p.name:h for p,h in inputs},tests={})
result['tests']['latest_60_only']=run('latest60',dates[-60:],[row for row in P if row['date'] in dates[-60:]])
result['tests']['existing_archive_65']=run('archive65',dates,P)
assert result['tests']['latest_60_only']['continuous']==0
assert result['tests']['existing_archive_65']['continuous']>0
(r/'history_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
```
