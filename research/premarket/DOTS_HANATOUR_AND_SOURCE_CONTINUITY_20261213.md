# 하나투어 가격 판정 재현과 공식 자료 경로 | 2026-12-13 KST

## 1. 실제 보관본 및 코드로 재현
NEXTGEN `d61f0912dba95361e2ab8a04149a0114b6c8c1d9`의 [entry_class](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/d61f0912dba95361e2ab8a04149a0114b6c8c1d9/scripts/c3_nextgen_logic.py#L255-L261), WORK 실행에서 고정한 DOTS `0b855f6a2be37afc592ad6e98bf314843e150fbe`의 [proximity](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/0b855f6a2be37afc592ad6e98bf314843e150fbe/research/premarket/practical_top5.py#L16-L40)를 실제 호출했다. [NEXTGEN](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48969931306/artifacts/16614474159), [공식 원본](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48969931306/artifacts/16614986547), [ULTIMATE](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49060389236/artifacts/16652973229) ZIP 해시를 대조하고, NEXTGEN 보관본 매니페스트와 원본 매니페스트 일치, OHLCV 원본 120개로 ULTIMATE 원본 집합 해시 재계산, 각 종목 해당 시장 종가와 양쪽의 동일 계획을 검증했다. 전체시장 재실행은 하지 않았다.

하나투어: 종가 30,800원, 매수범위 29,200~30,100원, 손절 28,600원, R1/R2 32,000/33,250원, ATR14 1,164.2857원, 상단 초과 700원.
- **NEXTGEN WATCH**: `(종가-상단)/종가` = 2.2727%로 NEAR 상한 2% 초과, WATCH 상한 5% 이내.
- **ULTIMATE NEAR_ENTRY**: `(종가-상단)/상단` = 2.3256%로 3% 이내이고 700원이 0.6012 ATR로 2/3 ATR 이내. 실제 허용 거리 min(903,776.19)=776.19원. 더 낮은 ATR이면 같은 가격 차를 거절한다. 상단 가격 자체에서는 양쪽 모두 ENTRY_READY; R1에 이미 도달한 시나리오는 ULTIMATE에서 차단. 손절 위험 4.9834%와 기존 매수범위는 그대로다.
- 차이는 **재무·업종·위험에 앞선 기술적 가격 접근성 분류**에서 발생. 엔진은 새 계획을 발굴한 것이 아니라 NEXTGEN 계획을 그대로 받아 다시 분류했다. 기준일 종가는 범위 밖, 검증 결과는 두 곳 모두 실전 부적격/미승인(ULTIMATE 최종 REVIEW, 전체 HOLD). 들어갈 수 있는 가격이나 체결, 수익성이 개선됐다고 볼 수 없다. 최종 UI는 원래 가격분류/재분류/실전 판정 및 사유를 따로 표시하고, 기준 조정은 별도의 신규 거래일 검증 전에는 하지 않는다.

| 종목 | NEXTGEN | ULTIMATE 가격 | ULTIMATE 최종 | 기준일 확정 주봉 저항 | R2 |
|---|---|---|---|---:|---:|
| 노머스 | ENTRY_READY | ENTRY_READY | REVIEW | 12,960 | 미산출 |
| 대한조선 | NEAR_ENTRY | NEAR_ENTRY | REVIEW | 48,350 | 41,850 |
| 현대위아 | NEAR_ENTRY | NEAR_ENTRY | REVIEW | 미확인 | 53,900 |
| 하나투어 | WATCH | NEAR_ENTRY | REVIEW | 미확인 | 33,250 |

네 종목 모두 12/14 15:30 KST까지였던 연구계획으로 추적한다. 주봉 수치는 기준일까지 확정된 저장 값만 사용한다. 주봉 저항은 별도로 관측일 고가와의 잔여 거리 또는 고가 이상 관측을 표기하고, 미확인은 대체하지 않는다. 12/14 공식 정규장 원본이 없으므로 매수구간 관측·시초 추격 조건·장중/종가 손절·R1/R2·주봉저항 결과 모두 대기. 공식 원본이 들어오면 12/11 기준과 양 시장/코드/가격 연속성을 대조하고, 실제 체결이나 장중 순서를 추정하지 않는다.

재현: `python research/premarket/audit_hanatour_price_policy.py <16614474159.zip> <16652973229.zip> <16614986547.zip> <pinned c3_nextgen_logic.py> <pinned practical_top5.py>`. 네 후보 실제 판정 대조, 합성 경계 네 건. 두 판정 함수 AST만 로드하여 운영 실행/발송 없이 수행.

## 2. WORK 증빙과 공식 경로
- WORK 최신 `9fe61e37a9c05214df37fff77d58aa961cc5d0b1`, 최근 [오프라인 검증](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49063343230)에 새 구현 없음. 직전 독립 확인 `4b30907044fc820c3f336fcebbf695e381c2f05e` 재실행하지 않았다. 공식 원문과 정규화된 판정을 직접 연결하는 검토는 여전히 필요하다.
- [KRX 과거 전종목 시세](https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015)와 [KRX 기준가격 설명](https://global.krx.co.kr/contents/GLB/06/0602/0602010201/GLB0602010201T6.jsp)은 정규장 가격 정의를 설명하지만 실제 `stk_bydd_trd`/ `ksq_bydd_trd` 필드 전체를 직접 인증하지 않는다. 정확한 개발 명세나 공식 데이터부 답변에서 TDD_OPNPRC·TDD_HGPRC·TDD_LWPRC·TDD_CLSPRC, 적용일·정정·시간외/대체거래 범위를 확인한다. 승인된 과거 화면 내보내기 OHLC 대조는 그 날짜만 인증한다. 차단 요청을 반복하거나 외부에 문의를 발송하지 않았다.
- **운영 연속성**: [KRX 공식 공지](https://openapi.krx.co.kr/contents/OPP/MAIN/main/index.cmd)는 2026-12-25부터 신규 키/연장 중단, 2027-01-29까지 현행 서비스 이용 가능이라고 명시한다. [공공데이터포털 금융위 주식시세](https://www.data.go.kr/data/15094808/openapi.do) 상세 안내는 다음 영업일 13:00 이후 갱신이므로 오전 8시 입력을 대체하지 못한다. 해당 자료는 권한/범위 확인 후 사후 비교 후보만 된다. 서비스 변경 또는 외부 연락 없이, 오전 8시까지 실제 제공되는 허용 경로의 존재와 정확한 규격을 우선 확인해야 한다.
- [KIND 상세검색](https://kind.krx.co.kr/disclosure/details.do?method=searchDetailsMain) 시장조치의 업종변경·상장/변경/폐지 원문은 차이 복원에 사용할 수 있다. 공식 기준일 스냅샷을 시작점으로 두고, 두 시장의 해당 기간 전체 페이지와 상장·이전·폐지·정기/수시 업종변경을 포괄한 뒤 공시일과 적용일을 구분해 시장·ISIN·버전별 유효구간을 만든다. 양 시장 기준일 원본과 정확한 종목 집합이 대조될 때만 사용한다. 전체 과거 원본 확보는 확인되지 않아 업종 점수 미산출.

## 인계
가격 분류와 승인 상태를 분리 표시하고, 시가가 상단을 넘으면 가격 관측과 별개로 추격 금지를 유지한다. 오전 입력은 KRX 종료 대비 계획을 별도로 점검하되 승인 없이 전환하지 않는다. main/WORK/발송/주문/원장/예약 무변경.
