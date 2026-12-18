# 2026-12-17 신규 원본: Chat·DOTS NEXTGEN 어댑터 대조

2026-12-18 KST. 신규 재수집·GitHub 실행 요청·실전 변경 없음.

## 실행 재현
- 채팅 커밋 `82fd7324368935395ccbaeeeb74f6cf6fc811d67`의 `research/premarket/chat_incremental_technical.py`, SHA-256 `865dccf190975f5a77e07e6db1a0a8cb0c79d9aefb9e0b2db04bf72dbe6adbf8`.
- NEXTGEN `d61f0912dba95361e2ab8a04149a0114b6c8c1d9` 모듈, `exchange_calendars==4.13.2` 로컬 캐시 사용. 처음에는 모듈 검색 경로에 의존성이 없어 실행을 시작하지 못했으나, 코드 수정이나 설치 없이 기존 캐시를 연결한 뒤 원본 그대로 CLI가 종료 코드 0을 반환. XKRX로 계산한 60거래일이 원본 매니페스트와 일치.
- 입력: [Actions 50237214168 / Artifact 17200497416](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50237214168/artifacts/17200497416), SHA-256 `cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68`.
- 명령: `PYTHONPATH=<pinned-nextgen-scripts>:<deps> python chat_incremental_technical.py <artifact.zip> <sha256> 20261217 2026-12-18T15:30:00+09:00 <new-output-directory>`. 이 채팅 커밋의 Actions 실행 이력은 조회 시 비어 있으므로 별도 GitHub 실행으로 집계하지 않음.
- 출력 해시: `qualified_chart_pool.json` = `8aad30ecf3e388003d43a74364adda2f16cf5486f6868c4143eda88c96f9a180`; `summary.json` = `a1998c436b9dabf9b6564a987fca3b88535c1dd505209e7cc0d1f723afb0f79f`.

## 동일 입력 비교
- 전체 2,771, 분석 2,528, ENTRY_READY 0 / NEAR_ENTRY 2 / WATCH 10. 차트 12행을 DOTS 결과와 순서대로 대조. code/name/market/close/entry_status/entry_low/entry_high/stop_ref/r1_ref/r2_ref/risk_pct/bars/rs20pp/score/geometry_validated/entry_valid_until 일치 192/192. 가격 구조 3건 모두 12/17 종가가 상단 초과. 원본의 60일 연속 유효 종목 중 기준일 시장 목록 밖 종목은 0.
- JSON 전체가 동일한 것은 아니다. source_id 및 그에 연동된 plan_id와 원래 계획 식별자는 두 경로가 다름. 생명주기 키를 임의 통합하지 말 것.
- 중요한 통합 경계: 채팅 summary에는 HOLD와 발송·매매 미승인 플래그가 있으나, 채팅 pool 전체에 연구 전용 표시가 없고 행 12개는 엔진 기본값 `shadow_only=false`(매매 승인은 모두 false). 실제 승인 우회가 관측된 것은 아님. 차트나 분류 서비스에 전달할 때 summary의 HOLD를 pool에도 명시하고, 연구 전용 경로에서만 소비하며 운영 원장·발송 입력으로 재사용하지 않을 것. 기한은 CLI 인수이므로 공식 다음 거래일 15:30인지 확인하며 만료 연장 금지.
- 성장주 [기존 JSON](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/9b1ca5a89d17fab25debe39ed48ca0a25e0b75a4/research/premarket/dots_growth_overlay_20261217.json) 유지. 정규장·기업행위 인증, 기준일 공식 업종 및 20일 실운영 중복 자료는 별도. 이번 입력으로 후속 5·10·20일 실제 성과를 측정하지 않았음. 배점·위험 규칙·운영 브랜치는 그대로.
