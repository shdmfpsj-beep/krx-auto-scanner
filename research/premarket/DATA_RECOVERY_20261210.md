# 2026-12-10 원본 수집 장애 복구 (연구 전용)

[실패 실행](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48427670963/job/148745811099)에서 12/9 양 시장 2,770행은 확보됐지만, 11/13 코스닥 요청이 45초 제한에 네 번 걸렸다. 38개 요청 대상 중 37개 파일이 확보됐고 분석과 발송은 시작되지 않았다. 기존 60일 전체 재요청 후 동일 기준일의 완성본만 검색하는 방식은 전날 원본을 재사용할 수 없었다.

[전날 정상 실행](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48184276951/job/147895311461)의 11/13 코스닥 1,834행을 복구했다. 두 ZIP의 SHA-256과 원본 응답의 출처·시각·시장·날짜·해시·행 수를 확인했다. 중복된 35개 원본은 바이트가 모두 같았다. 최신 60거래일(9/11~12/9)·양 시장 120개 = 실패 아카이브 원본 37개 + 정상 이전 원본 83개. 12/9 신규 원본은 두 시장 모두 실패 실행의 원본에서 확보했다.

복구 앱은 원본을 보정하거나 덮어쓰지 않는다. 서로 다른 기존 응답이 겹치면 사람이 원본을 확인하기 전까지 멈춘다. 정규장 가격 및 권리변동 완전성은 독립 확인되지 않았다. 상장주식수 변화 11건은 권리변동의 증거가 아니라 확인 대상으로 기록했다. 연구 ZIP은 실전 원본으로 사용하거나 같은 이름으로 업로드하지 않는다.

## 재현 (연구 브랜치에서, 발송 없음)

Python 3.11 이상, 기존 운영 의존성 exchange-calendars 4.13.2. 저장소 루트에서:

```bash
PYTHONPATH=scripts:research/premarket python research/premarket/recover_official_panel.py \
  --failed failed.zip 992fc0ff149e85a6086d18721bf65dd32da0c3c335ba87aaa72da2d185afd383 \
  --previous previous.zip b4410f191297e8130b14cf5ddc2b39f2d9802d5c0db21696b28daed9f69a3be4 20261208 \
  --asof 20261209 --out research-recovered.zip --cache private-raw-cache
PYTHONPATH=scripts:research/premarket python -m unittest -q \
  test_official_raw_resume test_recover_official_panel test_c3_source_archive
```

원본 ZIP은 각각 [16346718648](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48427670963/artifacts/16346718648), [16229652843](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48184276951/artifacts/16229652843). 복구 코드에는 API 인증키, Telegram 연결, 운영 원장, 워크플로 변경이 없다.

`collect_incremental`은 날짜·시장별로 아직 없는 원본만 요청하고 각 응답을 원자적으로 저장한다. 같은 날 한 시장이 실패하면 이전에 성공한 다른 시장을 다시 요청하지 않는다. 다음 거래일에는 캐시가 모두 정상인 경우 두 시장의 새 원본만 필요하다. 실전 연결 전에는 기존 수집기에 적용하되, 새 기록에 조회 시각과 원본 증거를 보존하고 처음 보는 변경된 가격이나 조회 범위 변경을 검토해야 한다. 무료 Actions 간 지속 저장, 운영 읽기 전용 검증, 전체 재무 심사와 기존 중복 방지 확인은 별도 실전 승인 전 단계다. 실전 변경은 하지 않았다.
