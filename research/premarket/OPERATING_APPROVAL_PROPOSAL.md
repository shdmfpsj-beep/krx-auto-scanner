# 운영 승인 정책 차이와 별도 수정안 · 미적용

## 현재 설정 (main d51abac)

- [본 실행](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/d51abac8ede081ef06844791af1484b5db7b3dc2/.github/workflows/c3_top5_daily_telegram.yml#L3-L35): 평일 오전 8시 KST 자동 cron이 있고 수동 `live_delivery` 기본값이 true다. 직접 체크 해제한 실행만 기본 출력의 미리보기 경로로 들어간다.
- [복구 실행](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/d51abac8ede081ef06844791af1484b5db7b3dc2/.github/workflows/c3_operating_recovery.yml#L1-L7): 평일 오전 8시 27분·57분 KST. [가드](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/d51abac8ede081ef06844791af1484b5db7b3dc2/scripts/c3_schedule_guard.py#L282-L315)를 통과하면 예약을 만들고 `live_delivery=true`로 요청할 수 있다. [과거 승인 기반 push 복구 경로](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/d51abac8ede081ef06844791af1484b5db7b3dc2/.github/workflows/c3_operating_recovery.yml#L160-L185)도 별도로 존재한다.
- [12/7 본 예약](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/47746826119/job/146390422978)과 [12/7 복구](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/47762521365/job/146440085515)는 선행 예약 때문에 건너뛰었다. 이는 예약이 꺼졌다는 뜻이 아니다. [12/8 수동 08:20 실행](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/47943311374/job/147062177134)은 실전 경로를 승인받았고 최종 후보가 없어 발송 0이었다.
- 따라서 현재 설정은 '사용자가 직접 실행을 승인한 경우에만 실전 발송' 원칙과 일치하지 않는다.

## 승인받은 경우에만 적용할 수정안

1. 08:00 본 실행과 08:27·08:57 복구의 실전 자동 cron을 제거하고, 과거 승인 문구를 이용한 push 복구의 실전 재활성·요청 경로도 막는다. 공식 데이터 수집이나 연구 예약은 변경 대상이 아니다.
2. 수동 `live_delivery` 기본값을 false로 둔다. 사용자가 명시적으로 실전을 체크했을 때만 기존 소유자·현재 거래일·만료·중복·재시도 승인 검사를 유지한다.
3. 기존 로직상 미리보기에서는 원본 보관이 제공되지 않을 수 있다. 필요할 때만 무발송·읽기 전용 원본 보관을 별도 검토하며 지금 적용하지 않는다.
4. 적용 전 승인 테스트: 기본 수동 실행에서 Telegram/원장 미변경, 명시적인 소유자 실전 실행만 허용, 타 사용자·임의 거래일·만료·중복 예약·재실행은 차단. 자동 작업에서 실전 진입 경로가 없어야 한다.

이 문서는 제안서이며 main, 실행 일정, 원장, Telegram에 변경을 가하지 않았다.
