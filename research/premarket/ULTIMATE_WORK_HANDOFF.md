# 강현AI PRO ULTIMATE | WORK 통합 인계 규격

기준 연구 커밋: `c6bbc85d8e62b0a8e92a309fda88844a6b6c3f85`.
이번 인계는 새 전략 개발이 아니라 기존 전략을 연결한 **연구 동결판**이다.
코드나 자료를 받아도 main 병합, Telegram 발송, 운영 원장 또는 예약 변경 권한이 생기지 않는다.

## 적용 순서

1. 위 기준 또는 최종 연구 커밋을 연구 체크아웃한다. 최종 SHA에서 바로 검증하거나,
   기준 SHA에 동봉 패치를 `git apply --check` 후 연구 브랜치에서만 적용한다.
2. 기존 `research/premarket`과 `scripts`를 Python 모듈 경로에 둔다.
   일봉/차트 의존성은 기존 WORK 환경만 사용한다. Noto Sans CJK 및 Pillow는 PNG 렌더링에 사용한다.
3. 회귀:
   ```sh
   PYTHONPATH=research/premarket:scripts python -m unittest discover -s research/premarket -p 'test_ultimate_frozen_cohort.py'
   PYTHONPATH=research/premarket:scripts python -m unittest discover -s research/premarket -p 'test_full_independent_handoff.py'
   ```
   동결 검증은 첫 눌림, 기존 구조, 전체 후보 전달, 재무 보조, 유효기간 및 모바일 검증까지 42건 실행했다.

## 처리 및 출력 계약

- 기존 결합 엔진은 원본 일봉, 시장·종목 일치, 60거래일, 원본 해시 및 동일 거래일
  NEXTGEN 증빙을 먼저 검증한다. 기존 거래대금 선행·상대강도·상승 초기·압축·돌파 후 지지
  조건은 그대로 쓴다. 이미 구현된 첫 눌림 경로를 같은 심사 목록에 연결한다.
- `research_full_cohort`: 심사 전에 잘리지 않은 독립 기술 후보 전체. 기존 유효한 가격 계획은
  덮어쓰지 않는다. 여러 전략에 해당해도 종목코드당 한 행, `also_observed_routes`는 설명만.
  `rows`: 모바일 미리보기용 최대 5개 독립행과 기존 결과. 최종 심사 입력으로 사용하지 않는다.
- `ultimate_reality.py`는 전체 후보를 받아 중복·제약/바이오·과열·정확한 시세·5% 고정 손절·
  타점 접근을 다시 확인한다. TOP A는 닿을 수 있는 범위 안, TOP B는 가격이 접근한 조건부;
  현 범위 미도달 PASS, 추격/분할 금지. WATCH는 관찰, REVIEW는 필수 위험 증빙 확인 대기.
- `independent_issuer_queue`는 내부 확인용이며 외부 요청·승인이 아니다. 날짜·종목코드·원본 SHA·
  고정 매수범위 SHA가 연결된다. 현재 WORK 자료에 독립 후보의 공식 위험 전항목을 승인하는
  증빙이 없으므로 독립 후보 자동 TOP 승격은 비활성이다. 종가·일봉 접촉은 체결이 아니다.
- 재무 보조는 5점, 기존 최소 위험 통과 조건과 분리. 자료 부족·일반 부채비율·적자만으로
  자동 탈락하지 않는다. 거래 제한·권리변동·핵심 위험이 미확인이면 REVIEW, 정상 CASH 아님.
- 출력 `top/watch/review`, 종목별 `band/stop/risk_pct/r1/r2/entry_valid_until/reasons`,
  전체 후보 판정 및 첫 탈락 사유. 미확인 가격·R2는 null. 유효기간은 KST가 포함된 ISO-8601.
  추후 날짜의 원본으로 과거 계획을 재활성화하지 않는다.

## 12월 10일 동결판의 무발송 재현

이 검증기는 12월 10일 **고정된 아카이브 전용**이다. 이후 날짜의 WORK ZIP을 위장해 넣지 않는다.
다른 날짜는 진짜 동일 날짜 native 증빙을 WORK에서 정상 생성·검증한 뒤 기존
`ultimate_reality.py --native ZIP SHA --asof YYYYMMDD --completed-at ISO ...` 경로만 이용한다.
WORK 비교용 ZIP 자체를 실전 native 증빙으로 간주하지 않는다.

| CLI 인자 | 원본 |
|---|---|
| raw | [공식 원본](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48733916118/artifacts/16496083532) |
| prior | [과거 NEXTGEN 검증](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48733916118/artifacts/16496059751) |
| accounts | [주요 재무계정](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48914704783/artifacts/16590569444) |
| risk | [최소 위험 근거](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48916913035/artifacts/16590997871) |
| residual | [잔여 공식 근거 검증](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48923222276/artifacts/16594533388) |
| policy | 동봉한 `strict-comparison.json` (기존 최소위험 정책 체크포인트, SHA 검증) |

```sh
PYTHONPATH=research/premarket:scripts python research/premarket/ultimate_final_work_replay.py \
  --raw raw.zip --prior prior.zip --accounts accounts.zip --risk risk.zip \
  --residual residual.zip --policy strict-comparison.json --out result
python research/premarket/render_ultimate_frozen_mobile.py result/ultimate_final.json result/mobile
```

12월 18일 전환 판단에는 날짜가 맞는 공식 전체시장 원본, 거래 제한·권리변동 및 독립 핵심 위험
증빙, 실제 같은 자료의 무발송 검증, 사용자 명시 승인 필요. 이 인계는 그것을 대체하지 않는다.
