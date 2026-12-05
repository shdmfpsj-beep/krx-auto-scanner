# 강현AI PRO · ULTIMATE v0.1 연구용 체험판

이 버전은 기존 NEXTGEN을 바꾸지 않는 오프라인 통합 실행 도구다. 한 번의 실행으로 거래대금 비중과 가격 강도를 함께 확인하고, 추가 발견 신호가 기존 필수 조건을 통과할 때만 고정 지지선·매수 구간·저항선을 계산한다. 정식 진입으로 승격하거나 주문·발송하지 않는다.

- 보관된 NEXTGEN TOP5는 그대로 둔다. 새 신호는 기존 후보의 필수 조건이 아니다.
- 신규 연구 후보에는 진입대 전체의 계획상 구조 손절 위험 5% 상한, 추격 금지, 미도달 PASS를 적용한다. 종가 손절은 실제 손실의 상한을 보장하지 않는다.
- 독립 재무심사가 끝나지 않은 신규 연구 후보는 정식 TOP5가 아니다. 재무심사 요청은 로컬 식별자만 남고 전송되지 않는다.
- 원본과 운영 자료의 거래일이 맞지 않으면 후보를 만들지 않는다. 공식 운영 결과가 없다면 공식 결과에 대한 비교 수치는 비워 둔다.
- 거래대금 비중은 순매수 수급이나 주가 상승 확률이 아니다.

## 실행

Python 3.11 이상, pandas 필요. 아래 명령은 이 디렉터리에서 직접 실행한다. ZIP은 기존에 받은 읽기 권한이 있는 보관 자료를 사용한다. 원자료는 체험 코드에 포함되어 있지 않다.

```sh
python ultimate_trial.py --asof YYYYMMDD \
  --archive /path/to/verified-krx.zip <SHA256> \
  --native /path/to/matching-nextgen.zip <SHA256> \
  --out ./trial.json
```

결과에서 `comparison`은 기존 TOP5 수, 발굴 신호 수, 구조 검증을 거친 추가 기술 후보 수, 재무 승인된 신규 후보 수를 구분한다. `research_entry_plans`에는 승인 전 연구 계획만 들어간다. 장기 수익률 검증이나 자동 매매 기능은 포함하지 않는다.

## 하락 뒤 압축 전환 탐색

연구 브랜치에만 새 탐색 경로가 있다. 이전 가격 하락, 최근 4거래일의
변동폭 축소와 저점 개선, 압축 상단의 종가 돌파를 찾는다. 돌파일의
실제 거래대금과 시장 내 비중이 모두 압축 구간보다 늘고, 동일 시장
종목 대비 최근 상대 수익률이 양수여야 한다. 기존 20일 상대강도
탈락만으로 추가 연구 관찰을 막지 않되, 기존 TOP5는 변경하지 않는다.

진입 검토 시 압축 상단에서 돌파일 종가까지를 매수 구간으로 하고
압축 저점을 고정 손절로 쓴다. 돌파 전 이미 확인된 별도 저항선이
없거나, 구간 상단 위험이 5%를 넘거나, 기존 구조의 무효화 기록이
있으면 보류한다. 구간을 통과하는 경우에도 독립 재무심사 이후에만
정식 대상 여부를 검토할 수 있다. 연구에서 가격 신호를 포착했다는
사실만으로 1~5거래일 내 상승이나 매수 적합성을 예측하지 않는다.

## 조기 관찰: 가격 구조만 먼저 확인된 경우

새 연구 경로는 더 높아진 두 저점과 관찰 가능한 지지선 반응을
재구성한다. 종가가 검증된 반응 구간에 있고 구조 위험이 5% 이하더라도
거래대금과 상대강도가 함께 확인되지 않으면 `research_watch_only`로만
기록한다. 공개 출력은 매수범위를 제시하지 않으며, 정식 목록이나
재무심사 요청에는 들어가지 않는다. 기존 운영 WATCH5와도 별개다.

실제 11월 27일 자료에서는 이 조건에 맞는 사례 1건을 관찰했다.
11월 30일 거래대금 확인 시점에는 종가가 원래 구간보다 4.16% 높아
추격 기준을 충족하지 못했고, 기존 NEXTGEN은 12월 1일에 이 종목을
검토 목록에 넣었다(재무 미확인). 이것은 조기 관찰 사례이며
신규 매수 후보나 수익 성과가 아니다.

## Read-only follow-up of a prior WATCH

Use `watch_followup.py` to replay up to five consecutive observed exchange
sessions after a pinned WATCH report. Supply the origin ZIP containing the
official raw market rows and its completed NEXTGEN receipt, then one separate
same-format ZIP and hash for each subsequent session in chronological order:

```sh
python watch_followup.py --anchor ORIGIN.zip ORIGIN_SHA256 \
  --follow NEXT_SESSION.zip NEXT_SHA256 \
  --out watch_followup.json
```

This regenerates the origin WATCH rather than trusting manually supplied
levels. The follow-up rejects a skipped session, mismatched receipt or symbol,
revised overlapping price bar, or invalid native receipt. Turnover and share
observations are independent of the technical entry and are not inferred net
flows. After a close above the original WATCH range, only a separately dated
higher low and confirmed rebound can create a new research plan. The
original range remains unchanged. New plans are next-session only, must
respect the whole-band 5% cap and native safety gates, and still require
independent issuer review. Missing later archives are not trade outcomes.
This is a separate offline command; it does not update TOP5, approve trades,
send notifications, or write the production ledger.

Pass repeatable `--follow ZIP SHA256` options to `ultimate_trial.py` itself
if one file should contain both the original date's selection and a separate
later WATCH study. This requires `--native` for the exact origin. Later
closes and follow-up prices never feed into the origin selection; the
optional section contains research milestones only. Use the separate
`watch_followup.py` command for the dated research detail.
