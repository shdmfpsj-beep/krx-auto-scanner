# DOTS: 11월 초 별도 표본과 KRX 증분 무발송 사전 점검

## 실증 결과
- 11/2–13 중 사례 날짜 11/6을 제외한 9거래일을 결과 보기 전에 고정. 기존 복기 4종목을 제외하고 [직전 표본 규약](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/52997478ae3066433efb058094136bdce3741ab4/research/premarket/DOTS_PIT_ENTRY_HOLDOUT_20261218.md)과 같은 NEXTGEN, 60일 입력, 상단 구조 위험 5%, 다음 시가만 가격 추정, 초기 신호 중복 제거 적용. 시점 이후 자료는 후보 선정에 쓰지 않았다. 독립 **날짜** 표본이며 전후 연구 표본과 종목까지 독립인 것은 아니다.
- 신호 직전 60거래일로 일별 2,462–2,482종목을 스캔. 기존 기준선 5건 중 다음 날 시가 구간 안 1건·상단 초과 4건. 상단 초과에서 장중 구간에 닿은 경우도 추격 금지 상태를 유지했고 가격 가정은 만들지 않았다. 동일 후보의 일봉 회복 표시 하위 집합(당일 저점이 전일 저점 이상, 종가가 당일 범위 상반부)은 2건 중 1건 시가 접근. **비율은 20%→50%지만, 잡아낸 건수는 같은 1건이고 개선 입증이 아니다.**
- 시가 접점 1건 KSS해운: 11/3 시가 11,730원, 회복 표시 양성, 직전 두 완료 주의 저점 비교는 음성. 5번째 거래일 종가 손절 신호로 그 시점에는 다음 시가 청산 가격을 사용할 수 없음. 다음 시가 11,110원 청산 가정 시 10·20거래일 모두 비용 전 **-5.2856%**, 동일 가상 거래 한 건. 계획 위험 3.54%(밴드 상단 기준)와 가상 실현 손실은 다르다. 실제 주문·체결 결과가 아니다.
- 직전 주 저점 유지 여부는 설명용으로만 평가했고 새 탈락 규칙은 아니다. 해당 검증에서 주봉 조건을 결합하는 방식의 타당성은 표본 부족으로 입증하지 못했다. 원장 20거래일 차단 전체·권리변동 전수·당시 공시 성장성과 공식 업종 구성·실전 적합성은 재현하지 않았다. 기존 배점과 투자 기준을 유지한다.

## 증분 수집: 3단계 checkout 중 2단계 실패
- [첫 채팅 실행 50232660249](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50232660249): 첫 checkout에서 `File name too long`.
- [후속 실행 50236118138](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50236118138) (채팅 `4181d59a4da671a3ed605e8508299786f0190577`): 첫 sparse checkout 성공. 두 번째 고정 WORK 전체 checkout이 같은 오류로 실패(128). 세 번째 NEXTGEN checkout·KRX 호출·증빙 생성까지 도달하지 않았고 아티팩트 0개.
- 원 저장소를 변경하지 않고 동일 고정 소스를 파일 단위로 읽어 오프라인 검산. Python 3.12, exchange_calendars 4.13.2, 네트워크 연결 차단. 실제 모듈 import와 기존 12/16 아티팩트 17061928885 SHA·120슬롯 검사 통과. 공식 달력에서 증분 요청 슬롯은 기존 재사용 118 + 목표일 양 시장 2개. 이는 요청 구성 검증이지 12/17 정규장 인증/수집 완료가 아니다. [별도 공식 일별 CSV](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50211661890/artifacts/17189381058)는 정규장 범위 미인증. 운영 HOLD.

## 검토용 인계
채팅 담당자는 세 checkout 모두 필요한 정상 파일만 non-cone sparse로 제한한 뒤 무발송 preflight를 확인한다. 이번 직접 import 및 원본 슬롯 검사에서 확인한 경로는 다음과 같으며, GitHub 실제 재실행은 아니다.
- Chat: `research/premarket/chat_krx_incremental.py`, `research/premarket/chat_krx_request.json`.
- WORK `8a7415c`: `research/premarket/` 내 `recover_official_panel.py`, `nextgen_resume_source.py`, `official_raw_resume.py`, `restore_krx_checkpoints.py`, `work_krx_capture_clock.py`.
- NEXTGEN `d61f091`: `scripts/c3_source_archive.py`. 이 실험에서 사용하지 않은 별도 복구 경로용 지연 import는 실행 검증 밖이다.
- DOTS: 독립 날짜의 OHLC·공식 기업행위 및 공식 업종과 당시 공시가 확보되면 현재 기준선과 동일한 조건으로 반복한다. 새 후보 선정 규칙과 배점 변경은 하지 않는다. main·WORK·채팅 수정, 실전 발송·주문·예약 변경 없음.

## 실행 출력
```json
{
  "source_days": [
    "20260710",
    "20261217"
  ],
  "predeclared_signal_days": [
    "20261102",
    "20261103",
    "20261104",
    "20261105",
    "20261109",
    "20261110",
    "20261111",
    "20261112",
    "20261113"
  ],
  "scans": {
    "20261102": {
      "valid_data_symbols": 2464,
      "states": {
        "ENTRY_READY": 1,
        "NEAR_ENTRY": 2,
        "WATCH": 26
      }
    },
    "20261103": {
      "valid_data_symbols": 2462,
      "states": {
        "ENTRY_READY": 1,
        "NEAR_ENTRY": 1,
        "WATCH": 20
      }
    },
    "20261104": {
      "valid_data_symbols": 2465,
      "states": {
        "ENTRY_READY": 1,
        "NEAR_ENTRY": 1,
        "WATCH": 15
      }
    },
    "20261105": {
      "valid_data_symbols": 2465,
      "states": {
        "ENTRY_READY": 1,
        "WATCH": 16
      }
    },
    "20261109": {
      "valid_data_symbols": 2466,
      "states": {
        "ENTRY_READY": 1,
        "WATCH": 11
      }
    },
    "20261110": {
      "valid_data_symbols": 2469,
      "states": {
        "NEAR_ENTRY": 1,
        "WATCH": 13
      }
    },
    "20261111": {
      "valid_data_symbols": 2470,
      "states": {
        "WATCH": 13
      }
    },
    "20261112": {
      "valid_data_symbols": 2478,
      "states": {
        "ENTRY_READY": 1,
        "WATCH": 10
      }
    },
    "20261113": {
      "valid_data_symbols": 2482,
      "states": {
        "NEAR_ENTRY": 1,
        "WATCH": 10
      }
    }
  },
  "signals": [
    {
      "code": "044450",
      "name": "KSS해운",
      "market": "KOSPI",
      "day": "20261102",
      "entry_date": "20261103",
      "input": "ENTRY_READY",
      "plan": [
        11640,
        11880,
        11460
      ],
      "recovery": true,
      "prior_week_higher_low": false,
      "access": "OPEN_INSIDE_PROXY",
      "next_bar": [
        11730,
        11910,
        11720,
        11800,
        "KSS해운"
      ],
      "results": {
        "5": [
          null,
          "STOP_EXECUTION_PENDING_AT_HORIZON"
        ],
        "10": [
          -5.2856,
          "STOP_NEXT_OPEN"
        ],
        "20": [
          -5.2856,
          "STOP_NEXT_OPEN"
        ]
      }
    },
    {
      "code": "021240",
      "name": "코웨이",
      "market": "KOSPI",
      "day": "20261102",
      "entry_date": "20261103",
      "input": "NEAR_ENTRY",
      "plan": [
        102100,
        103300,
        98200
      ],
      "recovery": true,
      "prior_week_higher_low": false,
      "access": "NO_CHASE_OPEN_ABOVE",
      "next_bar": [
        105000,
        107200,
        103000,
        103900,
        "코웨이"
      ],
      "results": {}
    },
    {
      "code": "065530",
      "name": "와이어블",
      "market": "KOSDAQ",
      "day": "20261102",
      "entry_date": "20261103",
      "input": "NEAR_ENTRY",
      "plan": [
        1245,
        1266,
        1203
      ],
      "recovery": false,
      "prior_week_higher_low": false,
      "access": "NO_CHASE_OPEN_ABOVE",
      "next_bar": [
        1278,
        1278,
        1218,
        1218,
        "와이어블"
      ],
      "results": {}
    },
    {
      "code": "009470",
      "name": "삼화전기",
      "market": "KOSPI",
      "day": "20261109",
      "entry_date": "20261110",
      "input": "ENTRY_READY",
      "plan": [
        28550,
        28850,
        27450
      ],
      "recovery": false,
      "prior_week_higher_low": false,
      "access": "NO_CHASE_OPEN_ABOVE",
      "next_bar": [
        29550,
        30150,
        28850,
        29000,
        "삼화전기"
      ],
      "results": {}
    },
    {
      "code": "293490",
      "name": "카카오게임즈",
      "market": "KOSDAQ",
      "day": "20261113",
      "entry_date": "20261116",
      "input": "NEAR_ENTRY",
      "plan": [
        11100,
        11270,
        10710
      ],
      "recovery": false,
      "prior_week_higher_low": true,
      "access": "NO_CHASE_OPEN_ABOVE",
      "next_bar": [
        11650,
        11900,
        11510,
        11740,
        "카카오게임즈"
      ],
      "results": {}
    }
  ],
  "official_corporate_actions_checked": false,
  "operating_eligibility_tested": false,
  "actual_fills": null,
  "comparison": {
    "baseline": {
      "5": {
        "outcomes": 0,
        "mean_pct": null
      },
      "10": {
        "outcomes": 1,
        "mean_pct": -5.2856
      },
      "20": {
        "outcomes": 1,
        "mean_pct": -5.2856
      },
      "signals": 5,
      "access": {
        "OPEN_INSIDE_PROXY": 1,
        "NO_CHASE_OPEN_ABOVE": 4
      }
    },
    "recovery_only": {
      "5": {
        "outcomes": 0,
        "mean_pct": null
      },
      "10": {
        "outcomes": 1,
        "mean_pct": -5.2856
      },
      "20": {
        "outcomes": 1,
        "mean_pct": -5.2856
      },
      "signals": 2,
      "access": {
        "OPEN_INSIDE_PROXY": 1,
        "NO_CHASE_OPEN_ABOVE": 1
      }
    },
    "no_recovery": {
      "5": {
        "outcomes": 0,
        "mean_pct": null
      },
      "10": {
        "outcomes": 0,
        "mean_pct": null
      },
      "20": {
        "outcomes": 0,
        "mean_pct": null
      },
      "signals": 3,
      "access": {
        "NO_CHASE_OPEN_ABOVE": 3
      }
    }
  }
}
```

## 재현 변경분
[이전 검산 스크립트](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/52997478ae3066433efb058094136bdce3741ab4/research/premarket/DOTS_PIT_ENTRY_HOLDOUT_20261218.md)를 기반으로 아래 변경 적용. 실행 스크립트 SHA-256 `af37128b937320a64ead1560f6741231a6160c17908417dbbd74275cd5c0d288`.
```diff
--- futures/dec18-native/holdout_first.py	2026-12-18 14:31:52.023149792 +0900
+++ futures/dec18-native/holdout_early.py	2026-12-18 14:57:21.372065638 +0900
@@ -1,4 +1,5 @@
 import io,csv,hashlib,json,sys,statistics,collections
+from datetime import date
 from pathlib import Path
 from zipfile import ZipFile
 root=Path.cwd()
@@ -25,7 +26,7 @@
 early=collections.defaultdict(list)
 with ZipFile(extra) as ez, ez.open('official_120_sessions.csv.gz') as gz:
  for x in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=gz),encoding='utf-8')):
-  if '20260801'<=x['session']<'20260907':early[x['session'],eps[x['market']]].append(x)
+  if '20260710'<=x['session']<'20260907':early[x['session'],eps[x['market']]].append(x)
 P={}; I={}
 for d in sorted(set(days)|set(om['session_dates'])|{k[0] for k in early}):
  for market,ep in eps.items():
@@ -44,7 +45,7 @@
   assert len(rr)==len({x['ticker'] for x in rr})=={'KOSPI':934,'KOSDAQ':1837}[market]
   assert all(x['asof']=='2026-12-17' and x['market']==market for x in rr)
   I['20261217',market]={x['ticker']:dict(zip(fields,(x['open'],x['high'],x['low'],x['close'])),ISU_NM=x['name'],ACC_TRDVOL=x['volume']) for x in rr if x['valid_daily_bar']=='True'}
-grid=sorted({d for d,ep in P})+['20261217']; signal_days=['20261117','20261118','20261119','20261120']
+grid=sorted({d for d,ep in P})+['20261217']; signal_days=['20261102','20261103','20261104','20261105','20261109','20261110','20261111','20261112','20261113']
 def bar(t,m,d):
  x=I.get((d,m),{}).get(t,{})
  try:
@@ -53,6 +54,17 @@
   v=float(str(x['ACC_TRDVOL']).replace(',','')); assert v>0
   return o,h,l,c,x['ISU_NM']
  except (KeyError,TypeError,ValueError,AssertionError):return None
+def weekkey(d):
+ y,w,_=date.fromisoformat(d).isocalendar()
+ return y,w
+def weekly_flag(t,m,past):
+ weeks=collections.defaultdict(list)
+ for d in past:
+  if weekkey(d)!=weekkey(past[-1]):
+   weeks[weekkey(d)].append(bar(t,m,d))
+ a,b=[weeks[k] for k in sorted(weeks)[-2:]]
+ if not all(a+b):return None
+ return min(x[2] for x in b)>=min(x[2] for x in a)
 def sim(fwd,stop,h,prev):
  if len(fwd)<h:return None,'NOT_MATURE'
  for i,b in enumerate(fwd[:h]):
@@ -96,8 +108,15 @@
    elif any(lo<=x<=hi for x in (h,l,c)):state='OTHER_OHLC_TOUCH_UNPRICED'
    elif l<=hi and h>=lo:state='RANGE_OVERLAP_UNPRICED'
    else:state='NO_TOUCH'
-  all_signals.append(dict(code=t,name=a['name'],market=m,day=d,entry_date=entry_date,input=a['entry_status'],plan=[lo,hi,stop],recovery=tag,
+  all_signals.append(dict(code=t,name=a['name'],market=m,day=d,entry_date=entry_date,input=a['entry_status'],plan=[lo,hi,stop],recovery=tag,prior_week_higher_low=weekly_flag(t,m,past),
    access=state,next_bar=b,results={h:sim(fwd,stop,h,s) for h in [5,10,20]} if state=='OPEN_INSIDE_PROXY' else {}))
 out={'source_days':[grid[0],grid[-1]],'predeclared_signal_days':signal_days,'scans':totals,'signals':all_signals,'official_corporate_actions_checked':False,'operating_eligibility_tested':False,'actual_fills':None}
-p=root/'futures/dec18-native/holdout_first_result.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(p.read_text())
+def group_stats(rows):
+ r={"signals":len(rows),"access":dict(collections.Counter(x["access"] for x in rows))}
+ for h in (5,10,20):
+  vals=[x['results'][h][0] for x in rows if h in x['results'] and x['results'][h][0] is not None]
+  r[str(h)]={"outcomes":len(vals),"mean_pct":round(statistics.mean(vals),4) if vals else None}
+ return r
+out["comparison"]={"baseline":group_stats(all_signals),"recovery_only":group_stats([x for x in all_signals if x['recovery']]),"no_recovery":group_stats([x for x in all_signals if not x['recovery']])}
+p=root/'futures/dec18-native/holdout_early_result.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(p.read_text())
```
