# 강현AI PRO 운영 전환 검토 · 2026-12-12

**HOLD · 병합 및 실전 발송 보류**

기준 main `82f3a6f77f69b578c283af40dcac469de06cce06`의 두 워크플로 파일을 대조했다. WORK_ultimate_manual_candidate.patch는 별도 검토용이다. 원본 운영 브랜치와 예약은 변경하지 않았다. 운영에서는 수동 실행의 live_delivery 기본값과 기존 예약이 여전히 활성 상태일 수 있다.

## 검증 기록

- [12월 11일 증분 수집](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48936691265)에서 원본 118개 복원 후 두 시장 각각 1회 요청. 45.162초, 45.209초 시간 초과. 수집 단계 106.899초. [체크포인트](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48936691265/artifacts/16600766416)의 118개 원본을 이전 압축본과 바이트 단위로 대조했다. 자료 미제공으로 단정할 수 없다.
- [12월 10일 재현](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48937039294)에서 120개 원본, 재무자료 32건, 기존 75회 확인 결과를 재사용했다. 원본 및 재무 API 추가 요청 0회. 별도 공개 페이지 조회 5회. 작업 112초. 테스트 59+18+26+8건 통과.
- 전체 2,770개, 충분한 이력 2,521개. NEXTGEN 기술 후보 19개, 중복 2개, 재무 위험 제외 1개, 확인 보류 16개. ULTIMATE 과거 고정판은 REVIEW 17개, WATCH 1개, 중복 2개. TOP A/B 0개는 과거 재현 전용이다.
- 기존 후보 PNG 19장 검증. [통합 결과](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48937039294/artifacts/16600618626)의 integration/cards 아래에는 과거 REVIEW 차트 3장만 있으며 해시 일치. 실제 발송 0건.
- KIND 3개 경로는 시간 초과. 하나투어 소각 규모와 상장주식수 감소량 824,753주는 일치하나 효력일 확인이 남았다. CJ CGV 11주 증가 원인은 미확인이다.
- [메가스터디교육](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260326000491) 3월 26일 첨부 목록에 내부회계관리제도운영보고서 정정이 보인다. [메리츠금융지주](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260406004144) 4월 6일 페이지에서 3월 31일 정정 본문 이력을 확인했다. 원문 차이와 위험 영향은 모두 미확정이다. 첨부정정만으로 재무 탈락 판정을 내리지 않는다.

## 운영 후보 검증과 제한

패치에 수동 전용, 미리보기 기본, 복구 예약 제거 및 승인된 차트만 sendPhoto 입력으로 만드는 변경을 포함했다. 적용 복사본에서 YAML과 전달 스크립트를 파싱하고 17건을 검사했다. 별도 합성 입력으로 예약 전 사진 구성 및 보고서 교체 차단을 검증했다. 실전 예약과 네트워크 발송 코드는 실행하지 않았다. 차트 비교는 동일 실행 환경의 렌더러 및 폰트를 사용한다.

실제 전환 전에는 아래 조건이 모두 필요하다.

1. DOTS가 동일 실행의 검증 원본으로 output/c3_top5/ultimate_delivery.json을 생성한다. 고정 재현 파일은 사용할 수 없다. 최상위에는 asof, decision=TOP, trade_approved, verified_panel, regular_session_certified, top이 필요하다. 각 top 행에는 code, name, class, asof_close, entry_low, entry_high, stop_ref, risk_pct, r1_ref, r2_ref, entry_valid_until, core_pass, duplicate_clear_20d, evidence가 필요하다. 현 후보는 기존 승인 목록과 순서까지 일치한 경우만 허용한다. 독립 후보의 별도 실전 승격은 아직 지원하지 않는다.
2. WORK가 기준일 정규장 및 거래 제한·권리변동 근거를 검증한다. scripts/c3_verified_market_pins.json은 기본 빈 객체이며, 독립 검증자가 검토한 날짜/종목코드/항목별 근거의 해시가 있어야 한다. 누락 시 사진 예약 전에 중단한다. 동적 공식 근거 공급 경로는 미완성이다.
3. 2개 신규 거래일에 증분 수집, 일반 판정, 미리보기 생성과 전달 직전 검사를 완료한다. 현재 0/2회다. 소스 실패 및 과거 재현은 횟수에서 제외한다.
4. 운영 변경 승인 전에는 패치를 적용하지 않는다. 실전 전송을 허용할 경우에도 기존 승인 및 일일 예약 검사를 유지한다.

## 다음 WORK 지시

보존된 118개를 우선 사용하고 외부 응답 회복 확인 후 누락 시장만 복구하라. 기준일이 바뀌면 60거래일 창을 검증하고 누락된 과거일은 순서대로 복원하라. KIND 상태와 변경상장일, 공시 정정 전후 핵심 항목만 확인하라. 최신 동일 원본으로 전체 실행 및 차트 전용 전달 직전 검사를 무발송으로 수행하라. 신규 2회 기록이 확보되기 전에는 실전 보류를 유지하라.

## 다음 DOTS 지시

고정 재현과 일반 판정을 분리하라. 동일 원본에서 TOP A/B 및 WATCH·REVIEW·HOLD·CASH를 동적으로 계산하라. 위 입력 규격으로 최종 판정과 종목별 사유를 전달하고 기존 승인 목록과 다른 종목을 별도 기록하라. 미확인 위험은 개별 보류하며 보조지표 부족으로 탈락시키지 마라. 운영 변경과 실제 발송은 금지한다.
