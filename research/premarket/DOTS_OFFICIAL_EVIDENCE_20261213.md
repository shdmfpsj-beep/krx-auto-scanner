# DOTS 공식 증빙 독립 검증 | 2026-12-13 KST

범위: WORK 머리 001ec5274f84848ca259810e86f77873a5289d20, 구현/실행 SHA be944be7f444dbfb60d1e8fca900081eb7089d9f. 연구 검증 및 인계 전용. 원본 재수집, 403 재시도, 기존 무발송 전체 재생, 운영 상태 변경 없음.

## 실제 보관본
[WORK 49060389236](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49060389236) 성공. 최종 ZIP 16652973229 SHA-256 `ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee`. 정기공시 ZIP 16653395832 `dd1302a6750d80b52648a8681b90835783019a77eada58e8316583c4d29dddcd`, 주요사항·거래소공시 ZIP 16653092613 `b0a3c48e10cbfdee95e5537dc79246e8b5c7a1d1b575cf91453483e4c64f8f6b`; 두 공시 ZIP 해시는 WORK 실행에 고정한 값과 일치했다.
- 12/11 기준 원본 120개 재사용, 요청 0, 2,770종목, PNG 28장, TOP A/B 0, REVIEW 26, WATCH 2, EXCLUDED 3, HOLD, 발송 0. 기존 확인 시험을 재실행하지 않았다. 결과에 002790은 `DUPLICATE_WITHIN_20_SESSIONS`로 제외되고 중복 범위가 확인됨. 이는 12/11 결과이지 12/10 별도 재생 결과가 아니다.
- 실제 HOLD의 남은 공통 차단은 정규장과 권리변동 증빙 부재(`NO_INDEPENDENT_EXPORT`), 네 기술 후보 각각에는 거래 제한 및 핵심 기업위험 증빙도 미확인. 공시 제목/목록은 검토 단서만 가능하다. 대한조선 12/08 기준일 공시, 현대위아 10/19 거래정지·해제 제목 등은 제목만으로 대상일의 활성 상태를 확정하지 않는다. OpenDART B 또는 I 검색에서 전건/0건 모두 위험 해제 근거가 아니다.

## 발견 1 | 정규장 종가 일치와 전체 OHLC 검증이 같은 플래그
WORK `work_krx_sessions.py`의 raw 값은 시장·종가뿐이며 `work_krx_evidence.market_documents`는 날짜·시장·코드·종가를 대조하고 `session=True`를 반환한다. 합성 입력에서 O/H/L이 없어도 True, 종가 불일치는 정상적으로 False. 현재 보관본에서는 False였으므로 실제 오승인 사례가 아니다.
- [KRX 전종목 시세 MDCSTAT015](https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015): 과거 날짜 OHLC는 09:00~15:30, 당일 종가는 시간외 표시 가능, 거래대금·거래량은 전체 거래의 합계.
- WORK 원본은 별도 [KOSPI OpenAPI](https://openapi.krx.co.kr/contents/OPP/USES/service/OPPUSES002_S2.cmd?BO_ID=JvJFzlAENzZlPBDNGAWC) / [KOSDAQ OpenAPI](https://openapi.krx.co.kr/contents/OPP/USES/service/OPPUSES002_S2.cmd?BO_ID=hZjGpkllgCBCWqeTsYFj) `stk_bydd_trd`, `ksq_bydd_trd`다. 공개 규격에서 두 OpenAPI의 세션 동일성을 명시적으로 확인하지 못했다. 늦게 수집한 것만으로 범위가 증명되지는 않는다.
- 최소 수정: 종가 증명과 OHLC 증명 분리. 해당 OpenAPI 명세가 과거 OHLC 범위를 직접 보증할 경우 원래 수신 경로·거래일·시장·코드·바이트 해시를 재사용한다. 아니면 승인된 정확한 거래일의 양 시장 OHLC를 1회 대조하고 증빙을 고정한다. 같은 원본에 이름만 달리한 검증 금지. 증빙은 없는 상태를 그대로 유지한다.

## 발견 2 | 권리변동 보증 범위가 진입 유효기간에 연결되지 않음
`market_documents`는 시장과 NO_EVENT 상태만 있는 행을 완전 자료로 받아들인다. 합성 입력에서 효력 시작일·종료일·공시 원본/정정 연결이 없어도 rights=True였다. 권리증빙의 관측 시각과 실제 효력 범위를 독립 검증한다. 미래에 새로 나오는 공시를 과거 판단에 소급하지 않는다. 가격 비교에 쓰이는 관측일 범위와, 판단 시점에 이미 공개되어 진입 만료일 안에 발효되는 이벤트 범위를 구별한다.
- [KRX 거래정지](https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT213), [관리종목](https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT215), KIND 상태/원문 및 OpenDART 공식 본문·정정 체인이 우선. 상장주식수 변경/기준가격 불연속은 검토 우선순위 힌트일 뿐이다. 주식수가 같거나 공시 검색 결과가 없다는 것만으로 승인하지 않는다.
- 양 시장 공통 범위가 불완전하면 HOLD. 공통 범위가 확인된 뒤 개별 증빙 부족은 해당 종목 REVIEW, 확인된 중대한 개별 위험은 EXCLUDED. 확인 실패와 위험 확인을 구분한다.

## 발견 3 | 업종은 미산출, 사업관계 증빙은 원본 연결 필요
- [대한조선 KIND 공모자료](https://kind.krx.co.kr/listinvstg/pubofrprogcomdetail.do?bzProcsNo=20250109000190&method=searchProgComDetailMain)는 선박 및 보트 건조업을 명시한다. 자동차부품의 근거가 아니다. [현대로템](https://kind.krx.co.kr/external/2026/04/28/000595/20260428001681/68058.htm)과 [두산](https://kind.krx.co.kr/external/2026/04/28/000814/20260428002229/68058.htm)은 4월 28일 공시, 5월 4일 적용이 다른 시점 검증용 사례다. 현재 업종 목록 또는 개별 증빙은 거래일별 전체 업종 원본을 대신하지 못한다. 검증된 과거 전체 스냅샷 또는 검증된 기준 스냅샷+완전한 공식 변경 내역 없이는 15점 미산출.
- 기존 후보 제외 로직은 후보를 업종과 시장 집계에서 빼고, 개인 상대강도를 별도 진단한다. 자기 거래대금이 섹터를 스스로 끌어올리는 중복은 줄였으나 업종 집계가 개인 신호와 통계적으로 완전히 독립이라는 뜻은 아니며 공식 데이터에 대한 실제 15점 검증은 못 했다. 합성 40거래일에서 대상 종목 수익률·거래대금을 1,000배로 바꿔도 후보 제외 업종 값은 같았고, 별도 점수 검산에서는 업종만 켜면 해당 15점 외에 거래대금·상대강도 점수가 변하지 않았다.
- `business_match`는 공식 URL처럼 보이는 문자열과 해시 형식을 검사하되 원본 자체를 비교하지 않는다. 합성 입력에서 바이트가 없어도 True. 공식 업종 원본·회사 문서 해시와 근거 위치, 시장/코드/유효기간을 연결한다. 비어 있지 않은 업종 입력을 사용해 실제 Actions와 동일한 DOTS 고정 모듈 경로에서 회귀한다(일반 로컬 실행과 import 순서가 다름).

## 네 후보 관측 준비
기존 `ultimate_reality --follow`의 정규장·연속성·만료 검사를 변경하지 않고 이미 고정된 R1/R2를 관측일 고가와 대조하는 항목을 추가했다. 매수구간 관측·추격 금지·장중/종가 손절·저항 관측·체결/장중 순서는 독립 상태다. 일봉 고가가 수준 이상이라고 그 가격 체결 또는 매수 이후 도달을 뜻하지 않는다. 네 후보(노머스, 대한조선, 현대위아, 하나투어)의 12/14 공식 정규장 원본이 아직 없으므로 실측 및 수익률은 미확인.

재현: `python research/premarket/audit_work_document_scope.py <pinned WORK work_krx_evidence.py>` (합성 증빙만 사용, 쓰기/발송 없음). 추적 테스트 16건 통과, 공식 자료 3개 ZIP은 읽기 전용 대조. 실전 전환 판단: HOLD 유지.
