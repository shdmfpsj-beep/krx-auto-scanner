# 신규 거래일 판정 (연구·무발송)

고정 12/10 재현기 `ultimate_final_work_replay.py`와 별개다. 날짜나 고정 종목 집합을
코드에 추가할 필요가 없다. 기존 전체시장 발견/구조 계산을 그대로 실행하며 이름, 종목코드,
기존/독립 출처, 계획가격, 유효시간, 접근성, 거래제한·핵심 위험 증빙, 순위 비교를 한 판정에 담는다.

```sh
PYTHONPATH=research/premarket:scripts python -m ultimate_daily_work \
  --native path/to/exact-date-native.zip EXPECTED_SHA256 --asof YYYYMMDD \
  --completed-at YYYY-MM-DDTHH:MM:SS+09:00 --decision-at YYYY-MM-DDTHH:MM:SS+09:00 \
  --listing path/to/listing.json EXPECTED_LISTING_SHA256 \
  --risk path/to/issuer.json EXPECTED_ISSUER_SHA256 \
  --out result.json --mobile mobile.html
```

- `--native`는 WORK가 승인된 기존 생성 경로에서 제공한 **동일 날짜 native 규격의 증빙 ZIP**이다.
  WORK 복원 원본/체크포인트 ZIP을 이름만 바꿔 전달하지 않는다. 실제 원본 매니페스트, 수집 시각,
  60거래일 양 시장, 중복/기존 분석 재현 증빙, 전체시장 스캔 행 수, 공식 가격 일치 검사를 통과해야 한다.
  HTTP 요청이나 운영 파일 변경은 없다. 자동 매수·발송 코드는 없다.
- `--listing`은 기존 `KRX_LISTING_STATUS_RESEARCH_V2`; 코드별 정확한 거래일 거래정지·관리종목·중대한
  거래 제한의 공식 관측 필요. 단순 거래량 양수는 통과 근거가 아니다. 정규장 및 권리변동의 시장 범위
  검증은 native 매니페스트에 별도로 필요하다.
- `--risk`는 **신뢰하는 WORK 실행 산출물과 그 실행에서 별도로 확인한 SHA**를 사용한다.
  파일 자체가 서명이나 사실 확인을 대신하지 않는다. 이 엔진은 WORK 발행자가 원문·위험 판정·
  정정 시점·근거 SHA를 직접 검증했다고 가정한다. 미확인 근거에 가짜 CLEAR를 채우지 않는다.
  일단 `--risk` 미입력으로 무발송 실행해 `candidate_disposition[].geometry_sha256`을 받아,
  해당 날짜·종목·선택 당시 원본과 동일하게 묶어 후속 재실행한다.
- 보조 점수는 기존 35·25·20·15·5, 실적/성장 3 · ROE/ROIC 1 · 동종 PER/PBR 1. 이번 입력에서
  원문·동종동시점 증빙이 없으면 해당 점수는 확인 전이다. 위험 필터와는 별개다.
  여러 신호가 동시에 맞아도 기존 1종목/1계획을 유지한다. 서로 근거 범위가 다른 부분 점수를
  총점처럼 직접 비교하지 않는다.

## WORK 핵심위험 인계

JSON 루트: `schema: WORK_DAILY_CORE_RISK_EVIDENCE_V1`, `asof`, `native_archive_sha256`,
`trade_approved: false`, `live_delivery: false`, `rows`, `duplicate_scope`.
`rows` 원소: `code`, `asof`, `geometry_sha256`, `core`.
`core` 키는 `capital_impairment`, `audit_opinion`, `going_concern`, `insolvency`, `delisting_risk`.
미확인은 해당 키 생략. 확인된 각 항목은 `code`, `asof`, `state: CLEAR | RISK`, `official_url`(회계 4개는 DART 공식, 상장폐지 위험은 KRX/KIND 공식),
`source_sha256`, `document_id`, `published_at`, `observed_at`,
`vintage: POINT_IN_TIME_LATEST_APPLICABLE_WITH_AMENDMENTS`를 제공한다. 공개 KST 날짜가
거래일 이후이거나 증빙 수집 시각이 아카이브 완료 이후라면 결정을 보류한다.
선택적 `finance_aux`에는 같은 증거 형식의 `receipt`, 기존 `ultimate_finance_aux.finance_points`
규격의 `inputs`, 필요 시 `VERIFIED_STANDALONE_QUARTER_YOY`의 `quarter`를 제공한다.
보조 재무의 공시·수집 시간 범위를 확인할 수 없으면 점수에 사용하지 않는다.
`duplicate_scope`: `policy: READ_ONLY_EXISTING_RESERVATIONS_AND_LEDGER`, `asof`,
기준일 직전 20개 실제 거래일 `calendar_sessions`, 알파벳 순 `blocked_codes`,
`receipt_history_sha256`, `ledger_snapshot_sha256`. 기존 원장을 읽기만 한다.
전일 장 종료 기준 만료 시간 및 원본의 종목별 거래시장·종가 일치가 필수다.

## 결과 계약

`market_disposition`은 최종 판정을 덮어 쓴 전 시장 관측 추적과 사유(`prior_research_bucket`은 비교용), `candidate_disposition`은 발굴 후보 전체의 최종 판정과
독립 `price_state/technical_reasons/core_risk_reasons/veto_reasons`. 복수 신호는 점수를 중복 가산하지 않는다.
`top_a`·`top_b`는 다 계산한 후 최종 5개 한도에 든 수이며 고정값이 아니다. `band/stop/r1/r2` 중
객관적 근거가 없으면 null, 범위 미도달 PASS, 5%는 상단 기준 계획상 손절 위험이지 체결·실손실 상한 아님.
`CASH`는 필요한 증빙이 확인된 뒤 후보가 없을 때만. 원본 오입력/손상, 신규 데이터 부재,
필수 증빙 확인 대기, 만료는 `HOLD`다. 무발송 역사 검증만으로 다음 거래일 후보나 실전 승인을 뜻하지 않는다.
