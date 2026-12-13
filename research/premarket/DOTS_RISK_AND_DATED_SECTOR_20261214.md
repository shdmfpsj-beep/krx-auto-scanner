# DOTS 12/14 독립 감사: 12/11 위험 차단과 40거래일 섹터

WORK 기준 [cf8ed6c](https://github.com/shdmfpsj-beep/krx-auto-scanner/commit/cf8ed6c8eda995ce1dd5728386acd980d8c8cb02), 구현 [e2dc6c9](https://github.com/shdmfpsj-beep/krx-auto-scanner/commit/e2dc6c98384b1bba928dd0556dfcb6ea1f261d4c), [실행과 결과 ZIP](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49147511672/artifacts/16690515518). 원본은 비공개 위치에 유지한다.

## 위험과 전달 검증
- 실제 계약 12/11: 패널·정규장·20거래일 중복 범위 true, 공통 권리변동 false. `preview`가 `MARKET_SCOPE`에서 멈췄다. TOP 0·REVIEW 26·WATCH 2·제외 3, Telegram 0. 신호일 12/11만 인증, 60일 OHLC/거래량·대금 범위는 미인증.
- **신규 P1, fail-closed 경계:** `work_krx_preview_gate.py:preview`의 price_scope 검증은 키가 있을 때만 실행된다. 실제 무발송 계약을 재사용한 방어 회귀에서 잘못된 검증일은 SESSION_SCOPE로 차단, price_scope 누락은 SESSION_SCOPE가 아니라 뒤쪽 MARKET_SCOPE에서 차단. 세 케이스 모두 발송 승인·기업별 증빙 검증 전에 실패했다. 실제 우회·잘못된 승인이나 발송은 없었다. 예상: 가격 범위 계약 누락 또는 날짜 불일치는 두 경우 모두 SESSION_SCOPE. 최소 수정: 호출 계약의 필수 필드로 선언하고 날짜·시장·원본 해시를 같이 대조. 검토용 구계약이 필요하면 발송과 완전히 분리.
- `work_krx_sessions.run`/ `work_krx_dated.reviewed`는 기준일 가격 증빙만 전달하고, 권리나 기업 위험을 상속하지 않는 구조다. `work_krx_classify.classify`는 공통 미확인과 종목별 미확인을 별도 사유로 저장한다. `work_krx_preview_gate.market_state`의 halt/management/delisting/rights 네 필드와 `core_pass`, `duplicate_clear_20d`는 명시 승인·가격계획·PNG 일치 확인과 별개다. 12/11 거래정지 N은 그날만 적용되고, 현시점 KIND 화면 미등재에서 유효기간 전체를 추론하지 않는다. 효과 범위·정정 사슬이 같은 공식 공통 자료를 묶어 한 번 로드·해시 검증하고 여러 항목이 참조할 수 있으나, 동일 증빙이 두 항목을 실질적으로 모두 만족하지 않으면 병합하지 않는다. 공통 해당 없음과 조회 실패를 구분하고 완전한 공통 범위에서 일부 기업만 모호한 경우 해당 기업 REVIEW로 격리한다.
- 실제 네 후보는 기업별 거래제한·핵심 위험 미확인도 남아 있다. 따라서 공통 권리 조건 하나의 완성만으로 TOP이나 발송이 승인되지 않는다.

## 실제 40일 검산
Library의 KRX 12025 CSV 80개, 공식 Open API 보존 패널, WORK 결과 ZIP 세 개의 바이트를 고정했다. 날짜·종목·시장·종가 110,748행을 연결했다. 거래대금 0인 4,498행은 상승비율 및 중앙값에서 제외된다. 연속 관측일에 업종명이 바뀐 종목은 0개여서 실제 변경 이벤트 처리의 정확성까지 입증하지는 않는다. 일별 분류를 사용했고 signal-day 분류 역소급은 없다.
- 같은 시장에서 대상 종목을 비교 업종과 시장 기준 모두에서 제외. 5/10/20 거래일 각각 동일 길이 직전 구간 대비 일별 점유율 변화, 피어 등락률 중앙값과 시장 중앙값의 차, 상승률, 일평균 대금을 독립 구현해 5후보×3창의 수치·True/False를 산출물과 일치시켰다. 코드상 전 시장 시장간 혼용 없음. 시장 명부와 31개 집계는 보고값을 읽되 개인별 점수 독립 재계산은 다섯 사례에 한함.
- KTcs 058850 5일 점유율 +2.3135%p·상대 중앙값 +0.562%p·상승비율 60.62%, 10일 +1.0455%p·+0.1085%p·56.14%이며 두 기간 평균대금 증가. 20일 상승비율 54.53%라 그 창 미충족. 규칙은 20일 지표의 완전성은 요구하지만 리드 통과는 5·10일만 요구한다. 연구 15점, 매수구간 없음, 순위 입력 없음.
- 노머스 5·10일 모두 점유율과 상대강도 하락. 대한조선·현대위아 10일 통과, 5일 평균 거래대금이 직전 5일보다 감소해 0점. 하나투어 5일 상승확산 52.35% 및 평균대금 감소, 10일 점유율 감소와 상대강도 음수. 네 종목 모두 연구 0점, 5/10/20 완결. 31개 집계 15점 1, 0점 23, 미산출 7.
- 늦게 관측한 KIND 사업 매칭은 `sector_reference_only`로 표시돼 연구 출력에만 있고 다섯 사례의 순위 입력이 비어 있었다. 실제 순위가 없으므로 이 표본에선 거래대금/개별 RS와의 순위상 중복 가산도 없다. 장래 사용은 사업 매칭·시장 집계 근거가 해당 판단 시점에 유효할 때만 검증하고 후보 자체 대금/RS를 섹터에 재사용하지 말 것. 다중 업종 변경/정지 이력이 새로 확보되면 그 날짜만 추가 표본으로 사용한다.
- KRX 회원제 공지는 무로그인 **조회** 예고다. CSV 가능 범위·정의·자동화 허용·08시 제공은 12/25 이후 실제로 확인하기 전 신규 공급 대안으로 채택하지 않는다. 네 후보의 12/14 장중 주문 또는 수익을 확인한 바 없음. 12/15 08 KST 이후 공식 자료로 가격 도달을 확인하고 실제 체결 및 순서는 별도로 남긴다.

재현: `python audit_dated_sector_20261211.py sector-history.zip official-panel.zip work-dated-no-send.zip`; `python audit_price_scope_preflight.py /path/to/pinned/work_krx_preview_gate.py work-dated-no-send.zip`. 원본 데이터·운영 코드·예약·발송을 변경하지 않았다.
