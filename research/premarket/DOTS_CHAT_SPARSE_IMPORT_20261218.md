# 채팅 무발송 NEXTGEN 실행: sparse checkout 의존성 재현

2026-12-18 KST. 원본은 12월 17일 공식 KRX Artifact 17200497416(재수집 없음). 채팅·main·WORK 브랜치 변경 없음.

| Actions | Job | 결과 |
|---|---:|---|
| 50249765966 | 154982024193 | 두 번째 checkout에서 긴 경로를 생성하지 못해 Git exit 128; 분석 미실행 |
| 50249821649 | 154982209387 | sparse checkout과 원본 SHA 검증은 통과, 분석 import 단계에서 dart_financial_screen 누락. 출력 업로드 미실행 |
| 50251026997 | 154986149561 | 채팅 커밋 767ad000에 두 모듈 포함; 로컬 재현과는 별도 GitHub 실행 |

분석 엔진 사용만 의도했지만 `c3_nextgen_shadow -> c3_balanced_validation -> c3_balanced_financials -> dart_financial_screen -> dart_interim_periods`를 모듈 로딩 때 가져온다. 따라서 재무 분석이나 DART 요청 없이도 두 파일이 필요하다.

로컬 재현: 고정 NEXTGEN `d61f0912dba95361e2ab8a04149a0114b6c8c1d9`의 c3_*.py만 있는 임시 디렉터리에서 같은 채팅 스크립트가 `dart_financial_screen` 누락. 첫 모듈만 넣으면 `dart_interim_periods` 누락. GitHub 고정 SHA와 두 파일의 바이트를 대조하고 함께 넣은 뒤 원본의 SHA-256(`cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68`)과 날짜·시장 검증을 거쳐 CLI 완주(exit 0). 기존 비교와 동일한 바이트를 확인했다.

- 결과: 2,771종목, 유효 2,528, ENTRY_READY 0 / NEAR_ENTRY 2 / WATCH 10, HOLD.
- 후보 JSON SHA-256: `8aad30ecf3e388003d43a74364adda2f16cf5486f6868c4143eda88c96f9a180`
- 요약 SHA-256: `a1998c436b9dabf9b6564a987fca3b88535c1dd505209e7cc0d1f723afb0f79f`

[앞선 192항목 대조](DOTS_CHAT_ADAPTER_PARITY_20261217.md)와 [성장주 JSON](dots_growth_overlay_20261217.json)은 그대로 사용한다. 로컬 완주만으로 Actions 성공이나 정규장·공식 주도 섹터 인증이 되지 않는다. 이번 장애는 원본이나 매수 기준이 아니라 코드 의존성 누락이다.

## GitHub 실행 결과 확인
50251026997 성공. [Artifact 17206736553](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50251026997/artifacts/17206736553)의 ZIP SHA-256 `74e5b760517d91ef526684adb7d72c279f974808d00bbc1aa235f4012f1099d3`을 검증했고, 두 JSON 각각의 바이트 해시가 위 로컬 출력과 일치했다. GitHub 요약: 2,528종목, NEAR_ENTRY 2 / WATCH 10, HOLD, 발송·실전 승인 false. 운영 중복 범위 미확인.
