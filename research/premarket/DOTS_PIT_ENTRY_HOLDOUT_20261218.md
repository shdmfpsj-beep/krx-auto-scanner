# DOTS: 별도 거래일 매수 타점 재현, 2026-12-18

## 결과
사례 복기에 사용한 롯데웰푸드·삼성E&A·계룡건설·원익홀딩스를 빼고, 결과를 보기 전에 고정한 11/17–20 네 거래일에 기존 NEXTGEN 기술 엔진을 재실행했다. 각 신호일은 해당일 포함 과거 60개 세션만 사용했다. 4일 분석 범위는 각각 2,480·2,484·2,484·2,489종목. ENTRY_READY/NEAR_ENTRY와 원래 확인된 구조, 구간 상단 기준 위험 ≤5%, 첫 신호 코드 중복 제거를 적용했더니 **두 건**이 남았다. 운영의 전체 20거래일 원장을 재현한 것은 아니다.

| 신호 | 다음 날 가격 관측 | 실체결 아닌 연구 결과 |
|---|---|---|
| 카카오게임즈(293490), 11/17 NEAR_ENTRY | 상단 11,310원, 다음 시가 11,440원·저가 11,330원 | 구간 완전 미도달, 추격 금지. 수익 산정 제외 |
| GS리테일(007070), 11/20 ENTRY_READY | 구간 21,800–22,200원, 다음 시가 21,800원, 종가 20,650원 | 시가 하단 관측, 종가가 손절 21,150원 하회. 다음 시가 20,700원 청산 가정, 5·10일 모두 비용 전 -5.0459%. 20일 미성숙 |

GS리테일의 상단 기준 계획 위험은 약 4.73%였지만 종가 확인 후 다음 시가 청산 가정은 5%를 넘었다. 구조손절 5%는 매수 계획의 위험 한도이지 실제 손실을 보장하는 값이 아니다. 5일과 10일의 같은 숫자는 동일 가상 청산 한 건이며 별개의 거래가 아니다.

대조용 관찰 표시로 '당일 저점 ≥ 전일 저점 및 종가가 당일 범위 상반부'를 동일 후보에 붙였으며, 두 건 모두 해당하지 않았다. 회복 표본 0건이어서 더 나은 타점이나 정상 눌림목 구별을 입증하지 못했다. 새로운 탈락 규칙·점수·동일 조건의 전략 개선을 제안하지 않는다. 시가 경계 관측은 실제 체결이 아니며, 기록 없는 장중 체결은 만들지 않았다. 보관 자료의 날짜에 따른 재현으로 당시 발송·실전 승인 재현이 아니다. 정규장 범위, 기업행위 전체, 성장성·이익률·공식 업종의 시점 일치가 확인되지 않아 점수 재산정·실전 추천은 하지 않았다. 20일 기간 미성숙 상태 숫자를 확정 성과로 채우지 않았다.

입력 보완 과정: 처음 확인한 적응형 보관본은 거래량 필드가 없었다. 원래 고정한 표본은 거래량을 포함한 기존 공식 패널 CSV로 보완했으며 대체 값은 넣지 않았다. 입력 문제를 격리하며 별도로 실행한 11/24–27은 탐색으로만 보관: 1건(에스원) 시가·저가 모두 상단 초과, 관측 진입 0. 주 표본과 합산하지 않았다. KRX 신규 호출 없음.

## 별도 운영 확인
[채팅 증분 수집 실행 50232660249](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50232660249)는 채팅 커밋 `cdb323f5afae5d56b17fc8e73363df3738244c20`의 **첫 checkout**에서 `File name too long`으로 실패했다. 줄바꿈·코드 본문을 포함한 과도하게 긴 경로가 로그에 보인다. KRX 수집과 캐시 검사에 도달하지 않았고 유효 아티팩트는 없다. 기존 KRX timeout의 재발로 분류하지 않는다. 같은 종류의 긴 경로를 넣은 임시 Git 트리에서 전체 checkout은 동일 오류, 정상 파일 2개의 비콘 sparse checkout은 성공했다. 이 테스트는 실제 Actions 재실행이 아니다.

12/17 [공식 일별 자료](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50211661890/artifacts/17189381058)는 여전히 정규장 미인증. [기존 65일 이력 검산](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/b9bdf20d479bcff81bf81d0aaca1e96e87c6027c/research/premarket/DOTS_20261217_HISTORY_ROUTE_AUDIT.md)의 2,499종목은 연구 이력 통과 수일 뿐이다. 운영 HOLD 유지. main·WORK·채팅 보호 브랜치, 운영 예약, 실전 발송·주문 변경 없음.

## 인계
- WORK·채팅 담당: 운영 승인 전에는 연구용에서 첫 checkout을 필요한 정상 파일만 지정하는 `sparse-checkout-cone-mode: false`로 검증. 고정 WORK/NEXTGEN checkout도 실제 의존 경로를 열거하고, 원본 SHA/날짜/시장·무발송·정규장과 권리변동 증빙을 동일하게 유지. 기존 12/17 자료를 우선 사용하고 동일 수집 재시도 금지.
- DOTS: 기존 사례를 제외한 별도 블록에서 지지 회복 표시의 양·음 양측을 더 확보한다. 현 증거로 배점 35·25·20·15·5 또는 탈락 규칙을 바꾸지 않는다. 신규 정규장·공식 업종 자료 확보 후에만 성장주 평가를 연결한다.

## 주 표본 실행 출력
```json
{
  "source_days": [
    "20260803",
    "20261217"
  ],
  "predeclared_signal_days": [
    "20261117",
    "20261118",
    "20261119",
    "20261120"
  ],
  "scans": {
    "20261117": {
      "valid_data_symbols": 2480,
      "states": {
        "NEAR_ENTRY": 1,
        "WATCH": 11
      }
    },
    "20261118": {
      "valid_data_symbols": 2484,
      "states": {
        "WATCH": 10
      }
    },
    "20261119": {
      "valid_data_symbols": 2484,
      "states": {
        "WATCH": 10
      }
    },
    "20261120": {
      "valid_data_symbols": 2489,
      "states": {
        "ENTRY_READY": 1,
        "WATCH": 14
      }
    }
  },
  "signals": [
    {
      "code": "293490",
      "name": "카카오게임즈",
      "market": "KOSDAQ",
      "day": "20261117",
      "entry_date": "20261118",
      "input": "NEAR_ENTRY",
      "plan": [
        11100.0,
        11310.0,
        10750.0
      ],
      "recovery": false,
      "access": "NO_CHASE_OPEN_ABOVE",
      "next_bar": [
        11440.0,
        11810.0,
        11330.0,
        11800.0,
        "카카오게임즈"
      ],
      "results": {}
    },
    {
      "code": "007070",
      "name": "GS리테일",
      "market": "KOSPI",
      "day": "20261120",
      "entry_date": "20261123",
      "input": "ENTRY_READY",
      "plan": [
        21800.0,
        22200.0,
        21150.0
      ],
      "recovery": false,
      "access": "OPEN_INSIDE_PROXY",
      "next_bar": [
        21800.0,
        21900.0,
        20600.0,
        20650.0,
        "GS리테일"
      ],
      "results": {
        "5": [
          -5.0459,
          "STOP_NEXT_OPEN"
        ],
        "10": [
          -5.0459,
          "STOP_NEXT_OPEN"
        ],
        "20": [
          null,
          "NOT_MATURE"
        ]
      }
    }
  ],
  "official_corporate_actions_checked": false,
  "operating_eligibility_tested": false,
  "actual_fills": null
}
```

## 재현
저장된 원본 4개는 스크립트의 SHA-256에 고정했다. `raw16.zip`은 17061928885, `eod17.zip`은 17189381058. 두 기존 보관 파일은 스크립트의 파일명과 해시로 식별한다. [12/17 무발송 검산](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/e50fb1c8d2238deeb428c58140503971d94c6a48/research/premarket/DOTS_20261217_NATIVE_REPLAY.md)에 사용한 모듈을 그대로 사용했다. 진입점 `c3_nextgen_operating.py`의 SHA-256은 dc16f27dca578d130281a70e88a843f93530d227339a037d0fa2490c72185b4f, 정규화 `c3_nextgen_shadow.py`는 a15cd65c1d9bf4e3bdc7ffed3baee66cfd4ee4c0684311b2859ecb91cf4e9430. 스크립트를 프로젝트 루트에서 실행.

```python
import io,csv,hashlib,json,sys,statistics,collections
from pathlib import Path
from zipfile import ZipFile
root=Path.cwd()
sys.path.insert(0,str(root/'futures/dec16-incident'))
from c3_nextgen_operating import build
from c3_nextgen_shadow import normalize_payloads
src=root/'futures/dec18-native/raw16.zip'
assert hashlib.sha256(src.read_bytes()).hexdigest()=='8d434cb5aacc4dbc786b7dde86552e3fd63b73bc5d8993a1946924f08954f748'
z=ZipFile(src)
m=json.loads(z.read('krx_source_manifest.json'));days=sorted(m['session_dates'])
ref={q['file']:q['sha256'] for q in m['files']}
eps={'KOSPI':'stk_bydd_trd','KOSDAQ':'ksq_bydd_trd'}
fields=('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC')
excluded={'280360','028050','013580','030530'}
# Separate runs: the historical NEXTGEN engine also needs 60 sessions before each cutoff.
old=root/'futures/nextgen-1203.zip'
assert hashlib.sha256(old.read_bytes()).hexdigest()=='115599cf4398544a077392b6423e74b93b763fa1107885430bce49b918036e37'
oz=ZipFile(old)
om=json.loads(oz.read('krx_source_manifest.json'))
orefs={q['file']:q['sha256'] for q in om['files']}
extra=root/'C3-research-KRX-official-120-through-2026-11-16.zip'
assert hashlib.sha256(extra.read_bytes()).hexdigest()=='47bb77b8bcfbd806d0e1c637318a0c2c0b61973fe3bb585a94b316d55ee0295a'
import gzip
early=collections.defaultdict(list)
with ZipFile(extra) as ez, ez.open('official_120_sessions.csv.gz') as gz:
 for x in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=gz),encoding='utf-8')):
  if '20260801'<=x['session']<'20260907':early[x['session'],eps[x['market']]].append(x)
P={}; I={}
for d in sorted(set(days)|set(om['session_dates'])|{k[0] for k in early}):
 for market,ep in eps.items():
  f=f'{ep}_{d}.json'
  if (d,ep) in early: P[d,ep]=early[d,ep]
  else:
   stored=z if f in ref else oz; hs=ref if f in ref else orefs
   raw=stored.read('krx_source/'+f);assert hashlib.sha256(raw).hexdigest()==hs[f],f
   P[d,ep]=json.loads(raw)['OutBlock_1']
  I[d,market]={str(x['ISU_CD']).zfill(6):x for x in P[d,ep]}
newp=root/'futures/dec18-native/eod17.zip'
assert hashlib.sha256(newp.read_bytes()).hexdigest()=='82b4b93c6ff47356711d59bdb60e4db34ff470b40385a95f65d59e91125fd374'
with ZipFile(newp) as newz:
 for market in eps:
  rr=list(csv.DictReader(io.StringIO(newz.read(f'2026-12-17/{market}_official.csv').decode('utf-8-sig'))))
  assert len(rr)==len({x['ticker'] for x in rr})=={'KOSPI':934,'KOSDAQ':1837}[market]
  assert all(x['asof']=='2026-12-17' and x['market']==market for x in rr)
  I['20261217',market]={x['ticker']:dict(zip(fields,(x['open'],x['high'],x['low'],x['close'])),ISU_NM=x['name'],ACC_TRDVOL=x['volume']) for x in rr if x['valid_daily_bar']=='True'}
grid=sorted({d for d,ep in P})+['20261217']; signal_days=['20261117','20261118','20261119','20261120']
def bar(t,m,d):
 x=I.get((d,m),{}).get(t,{})
 try:
  o,h,l,c=(float(str(x[k]).replace(',','')) for k in fields)
  assert 0<l<=min(o,c)<=max(o,c)<=h
  v=float(str(x['ACC_TRDVOL']).replace(',','')); assert v>0
  return o,h,l,c,x['ISU_NM']
 except (KeyError,TypeError,ValueError,AssertionError):return None
def sim(fwd,stop,h,prev):
 if len(fwd)<h:return None,'NOT_MATURE'
 for i,b in enumerate(fwd[:h]):
  if not b:return None,'MISSING_BAR'
  if b[4]!=prev[4] or abs(b[3]/prev[3]-1)>.35:return None,'BOUNDARY_UNVERIFIED'
  if b[3]<=stop:
   if i+1>=h:return None,'STOP_EXECUTION_PENDING_AT_HORIZON'
   nxt=fwd[i+1]
   if not nxt:return None,'MISSING_EXIT_BAR'
   if nxt[4]!=b[4] or abs(nxt[0]/b[3]-1)>.35 or abs(nxt[3]/b[3]-1)>.35:return None,'EXIT_BOUNDARY_UNVERIFIED'
   return round(100*(nxt[0]/fwd[0][0]-1),4),'STOP_NEXT_OPEN'
  prev=b
 return round(100*(fwd[h-1][3]/fwd[0][0]-1),4),'HORIZON_CLOSE'
all_signals=[]; seen=set(); totals={}
for d in signal_days:
 j=grid.index(d); past=grid[j-59:j+1];assert len(past)==60,(d,len(past))
 ss,_,last,_=normalize_payloads(P,past)
 ids={(m,c) for m,c,_ in last}
 ss=[x for x in ss if (x['market'],x['code']) in ids]
 entry_date=grid[j+1]
 expiry=f'{entry_date[:4]}-{entry_date[4:6]}-{entry_date[6:]}T15:30:00+09:00'
 pack,_,info=build(ss,'PIT_'+d,expiry)
 totals[d]={k:info[k] for k in ('valid_data_symbols','states')}
 for a in pack['candidates']:
  t=str(a['code']).zfill(6);m=a['market']
  if t in excluded or t in seen or a['entry_status'] not in ('ENTRY_READY','NEAR_ENTRY') or not a['geometry_validated']:continue
  lo,hi,stop=map(float,[a['entry_low'],a['entry_high'],a['stop_ref']])
  risk=(hi-stop)/hi
  if not 0<stop<lo<=hi or not 0<risk<=.05:continue
  seen.add(t)
  s,p=bar(t,m,d),bar(t,m,grid[j-1]);assert s and p
  tag=s[2]>=p[2] and s[1]>s[2] and s[3]>=(s[1]+s[2])/2
  fwd=[bar(t,m,date) for date in grid[j+1:j+21]]
  b=fwd[0]
  state='MISSING'
  if b:
   o,h,l,c,_=b
   if b[4]!=s[4] or abs(c/s[3]-1)>.35 or abs(o/s[3]-1)>.35:state='BOUNDARY_UNVERIFIED'
   elif o>hi:state='NO_CHASE_OPEN_ABOVE'
   elif lo<=o<=hi:state='OPEN_INSIDE_PROXY'
   elif any(lo<=x<=hi for x in (h,l,c)):state='OTHER_OHLC_TOUCH_UNPRICED'
   elif l<=hi and h>=lo:state='RANGE_OVERLAP_UNPRICED'
   else:state='NO_TOUCH'
  all_signals.append(dict(code=t,name=a['name'],market=m,day=d,entry_date=entry_date,input=a['entry_status'],plan=[lo,hi,stop],recovery=tag,
   access=state,next_bar=b,results={h:sim(fwd,stop,h,s) for h in [5,10,20]} if state=='OPEN_INSIDE_PROXY' else {}))
out={'source_days':[grid[0],grid[-1]],'predeclared_signal_days':signal_days,'scans':totals,'signals':all_signals,'official_corporate_actions_checked':False,'operating_eligibility_tested':False,'actual_fills':None}
p=root/'futures/dec18-native/holdout_first_result.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(p.read_text())
```
