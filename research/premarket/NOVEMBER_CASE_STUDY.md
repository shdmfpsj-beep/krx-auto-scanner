# 11월 단기 상승 사례 대조 연구 (선정·운영 미연결)

오프라인 도구 `november_case_study.py`는 해시가 고정된 KRX 가격 보관본으로
11월 거래일을 조사한다. 이것은 단기 상승 전 특징을 찾는 사례-대조 연구다.
가상 주문이나 체결·수익률을 계산하지 않는다.

- 기준일 이후 5세션 종가가 기준 종가보다 한 번이라도 10% 이상 오른 경우를
  사례로 정의한다. 대조군은 같은 관측 기간 최고 종가가 +3% 이하다.
- 같은 날·시장, 기준일까지의 거래대금 중앙값과 시가총액이 각각 1.5배 이내인
  가까운 종목을 대조군으로 사용한다. 시기 안에서 같은 사례 종목은 한 번만 넣는다.
- 11월 2~12일과 20일 이후를 분리하고, 13~19일은 결과 관측창이 두 구간에
  겹치지 않도록 완충한다. 누락·기업행위로 비교 불가능한 봉 및 5세션을
  확인할 수 없는 기준일은 사례 판정에서 제외한다.
- 가격·거래대금 특징과 독립 매수범위는 기준일까지의 봉으로만 계산한다.
  사후 종가는 사례와 대조군의 라벨에만 쓰인다.
- 기준 종가 시점의 독립 가격 구조는 정해진 바닥과 과거 호가를 사용하고, 5%
  위험 한도를 맞추기 위해 손절가를 옮기지 않는다. 유효한 가격 모양도 NEXTGEN
  당일 판정 또는 독립 기업 심사 없이는 구매 후보나 연구 선정이 아니다.

재현: `python research/premarket/november_case_study.py --archive FILE.zip SHA256`.
공개 출력은 집계만 포함한다. 종목 식별자·원자료·실전 승인·발송은 포함하지 않는다.

첫 연구에서는 거래대금 선행만으로 급등군을 가르지 못했다.
고점이 눌린 상태에서 저점이 세 번 높아지는 모양은 드물게 발견됐으나,
발견 당시에는 확인된 비추격 진입범위가 없었다. 관찰 가설이며 실전 채택이나
미래 성과의 증거가 아니다. 같은 사례의 임계값을 사후에 다시 맞추지 않는다.

### Separate October comparison (unchanged signal)

Repeat the identical detector, entry prices, outcome definitions, matching rule
and per-window case de-duplication with `--october-holdout`. This chooses all
October as-of dates with 25 closes available at cutoff and five subsequent
closes strictly before November: October 15–23 (7 sessions) in the pinned 60-day
archive. No November rows are used in the October features or labels.

| Fixed rule | Rapid moves (138) | Matched controls (138) |
| --- | ---: | ---: |
| Three rising lows below a capped high | 4 | 2 |
| Turnover lead alone | 49 | 36 |
| Quiet accepted rotation | 3 | 2 |
| Standalone non-chase price band with stop at most 5% at its upper end | 0 | 0 |

The rising-lows pattern also appears without a rapid move. It still belongs in
WATCH only, not a promotion rule or a score override. Four rapid-move
observations lacked a qualifying positive, unextended cutoff close. In the
controls one likewise lacked that close and the other opened beyond the
previous quote rather than crossing it from below. Turnover alone changed
direction between the October and November cohorts. None of these comparisons
establish live selection, trade eligibility, or returns. This is a separate
time-window robustness check, not prospective validation: no threshold or
entry retuning was performed and no standalone selection route was enabled.
