# 최신 운영 연결 보완

현재 변경의 적용 경계·복구는 [ACTIVATION_AND_ROLLBACK_KO.md](ACTIVATION_AND_ROLLBACK_KO.md), 실제 문제 분석은 [FINAL_INTEGRATION_KO.md](FINAL_INTEGRATION_KO.md)를 따른다. 아래 내용은 최초 SHADOW 개발 기록이다.

# 강현AI PRO NEXT GENERATION · SHADOW 1.0

검증된 같은 거래일 KRX 원본을 입력하면 현재 전체시장 계산을 다시 실행하고, 신규 구조·패턴·지지·손절·진입·저항 계산을 독립적으로 비교한다. 이 릴리스는 SHADOW다. 현재 운영 workflow·선정·원장·이미지·Telegram은 그대로다.

비교 기준 main: `26ff0777c0069e71f4a7734f4b260e265c53d406`. NG-DESIGN-1.0과 같다. 전체 연구·영상 수집을 다시 하지 않았다. 원형 미확보 수식은 복원한 원형이라고 주장하지 않는다.

## 실제 모듈

| 파일 | 실제 역할 |
| --- | --- |
| c3_nextgen_logic.py | 3/3·2/2 피봇, 보호구조, 눌림목 상태, 거래량, 압축, 호가·위험 교집합 |
| c3_nextgen_structure.py | 발생·확정·인지·사용 시점, 지지·저항 구역, P1~P5 사건의 시간순 연결 |
| c3_nextgen_engine.py | 전체 유효 종목 분석, 기존 필터 감사, 패턴별 고정 가설과 가격 계획 |
| c3_nextgen_adapter.py | 기존 재무 분류·정렬·WATCH/참고·PNG 연결, 최초 계획 보존, 전송 객체 DRY_RUN |
| c3_nextgen_shadow.py | 원본 SHA256·60세션 검증, 기존 계산 재실행, 공식 재무 응답 재평가, 전체 CSV·JSON·PNG |
| c3_nextgen_design_regression.py | 설계의 70개 사례를 실제 c3_nextgen_logic에 연결한 실행기 |
| test_c3_nextgen.py | 미래 참조·승인·원장·이미지·실패 중단 단위/통합 검사 |

연구용 logical_model.py를 런타임에서 읽거나 import하지 않는다. 70개 검토에서 발전시킨 실제 계산 함수가 전체시장 엔진에서도 호출된다.

## 실행

기존 무료 Actions 런타임과 같은 Python 3.12, Pillow, pandas 2.2.3, exchange-calendars 4.13.2, Nanum Gothic을 사용한다. 과거 수익·매매·승률·파라미터 탐색은 계산하지 않는다.

```bash
PYTHONPATH=scripts python scripts/c3_nextgen_design_regression.py --out output/ng_logic70
PYTHONPATH=scripts python -m unittest -v test_c3_nextgen

# GH_TOKEN은 기존 GitHub 읽기 권한만 사용한다. Telegram·KRX·DART 키가 필요 없다.
gh api repos/shdmfpsj-beep/krx-auto-scanner/actions/artifacts/15289633852/zip > source.zip
PYTHONPATH=scripts python scripts/c3_nextgen_shadow.py \
  --archive source.zip \
  --sha256 0a26237a2553c96920705a2f30e20c7d8772c393ae39e782107e560e84869b51 \
  --asof 20261127 --artifact-id 15289633852 --run-id 46210899970 \
  --out output/ng_full_market
```

출력 폴더는 새 경로여야 한다. 원본 폴더·기존 운영 출력·receipts·reports 아래를 덮어쓸 수 없다. 사용자 지정 글꼴은 `--font-dir`에서 NanumGothic.ttf와 NanumGothicBold.ttf를 제공한다. 별도 유료 서비스가 없다.

## 실제 원본 근거

원본 실행: https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/46210899970

Artifact 15289633852, SHA256 위 명령과 동일. 2026-11-27 기준, 2026-09-01~11-27 정확60세션, KOSPI935·KOSDAQ1836, 최신 종목2771, 유효60봉2503, 기존 기술후보10을 재현했다. 원본 응답120개·165952행을 사용한다. 기존 결과 CSV나 선정 JSON을 신규 선정으로 복사하지 않는다.

재무는 같은 Artifact에 보관된 공식 API 응답과 SHA 검증된 문서를 현행 balanced 기준으로 재평가한다. 최신 API를 다시 호출했다고 표시하지 않는다. 재무 판단의 기준일 이전 공시 제한과 독립 승인 기준을 그대로 사용한다. 정규장 가격·기업행위 인증 플래그는 false이며 공식 인증으로 승격하지 않는다.

## 현재 관측 결과와 의미

실제 검증 원본에서 기존 기술후보10과 기술점수는 일치했다. 신규 구조와 패턴을 전체2503개에 계산했으나 현재 가격·위험·저항까지 통과하는 신규 정식 후보는0개다. 재무 PASS0·위험탈락1·REVIEW_REQUIRED9·ERROR0이며 기존/신규 TOP5와 WATCH5는0개다. 기존 재무 미확인 참고 후보 에스원은 신규 회복 조건에서는 보류된다.

이 사실은 수익 우월성이나 더 정밀한 알고리즘의 증거가 아니다. 3/3 주 구조·회복·가까운 저항과 기존 MA·RVOL 조건의 교집합이 엄격하다. 실제 전환을 서두르지 않고 원본별 사유를 검토할 근거로 삼는다. 수를 늘리기 위한 임의 완화나 특정 성공 종목에 맞춘 조정은 하지 않았다.

## 출력과 해석

- full_market_selection_comparison.csv: 최신 전체시장2771개, 유효/무효 원본 및 기존·신규 판단.
- entry_stop_target_comparison.csv: 기존10개와 신규 최근 패턴 종목의 실제 계산·시도 경계·탈락 이유. 무효 경계는 실행 매수가가 아니다.
- full_market_analysis.jsonl: 모든 유효 종목의 구조·필터·사유. 기존 후보와 신규 유효 후보에는 상세 사건도 보존한다.
- source_verification.json: 거래일·시장·120원본·SHA 및 기존 인증 한계.
- financial_pool_gate.json: 보관 응답을 재평가한 현행 재무 결과.
- legacy_channel_selection.json / shadow_selection.json: 기존/신규 TOP5·WATCH·참고 비교. 신규 순위 대안은 별도 승인 항목.
- images/: 종목당1장. 선정이 없으면 선정 PNG는0개다. 실제 진단 PNG는 DIAGNOSTIC_NO_VALID_PLAN으로 구분하고 매수범위·손절·목표를 미확정으로 표시한다.
- telegram_dry_run.json: 고유 종목·채널·이미지 SHA를 검증한 발송 준비 객체. HTTP·실제 발송·예약·운영 영수증 생성은0이다.
- operating_protection.json: 기존 원장·영수증의 실행 전후 동일성을 검증한다.

정상적인 필수 계산과 심사 완료 뒤 무선정만 CASH다. 공통 오류·필수 심사 미완료는 ERROR/HOLD이며 이미지·발송 경로로 진행하지 않는다. 원본 오류는 SOURCE_DATA_ERROR와 최초 원인을 남긴다.

## CI

새 PR 전용 `c3_nextgen_shadow_validation.yml`에서 70개 설계 사례, 신규 경계 검사, 기존349개 회귀, 고정 실제 Artifact 전체시장 실행과 PNG/DRY_RUN을 검증한다. 기본 운영 workflow나 cron을 실행하지 않는다. 산출 Artifact는 `c3-nextgen-shadow-verified`다.

소스 저장소에 과거 코드 본문이 파일명에 들어간 지나치게 긴 경로가 있어 일반 Linux 전체 checkout이 실패할 수 있다. 검증 workflow는 그 비실행 경로만 sparse checkout에서 제외한다. 해당 blob을 삭제하거나 운영 코드를 변경하지 않는다.

실전 적용·복구의 승인 경계는 ACTIVATION_AND_ROLLBACK_KO.md에 기록했다.
