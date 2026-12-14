# DOTS 성장주 중심 배점 재현 (12/11 동결 자료, 연구 전용)
2026-12-14. 기록된 수치 기준 상대강도 25건, 거래대금 12건, 중복 제거 28/31건에서 새 목표 상한을 초과했다. 이것은 기존 모델이 새 배점을 사용하지 않은 흔적이지 새 배점의 산술 오류가 아니다.

기존 구성 (차트/성장/섹터/거래대금/상대강도) 35/5/15/25/20. 사용자 연구 배점 35/25/20/15/5. 동일 항목 원점수를 '구점수 ÷ 기존 상한 × 새 상한'으로 환산해 같은 신호를 중복 가산하지 않았다. 기존 점수를 새 상한으로 단순히 잘라 구분력을 잃지 않는다. 실제 승인값, 종목 대응, 기준일, 매수구간·손절·유효기간, 20일 중복 제한은 동결했다. 새 필수 재무·VCP 조건을 추가하지 않았다.

기록된 31건에서 순위 입력으로 사용 가능한 업종 근거 0건. 연구용 업종 0점과 검증된 0점은 다르다. 업종은 0을 넣지 않고 미확인으로 둔다. 성장 참고값도 순위 입력으로 승격하지 않는다. 비교는 확인된 항목 구성이 같은 그룹 안에서만 한다. 네 항목이 모두 확인된 4개 종목은 기존 분모 85, 새 분모 80이다. 전체 100점 또는 전체 시장 순위가 아니다. 같은 방식의 비교는 기타 3개 (차트·거래대금·상대강도), 24개 (거래대금·상대강도) 그룹에만 적용. 참고용 숫자를 넣은 별도 민감도는 판정에 쓰지 않았다.

| 4개 동일 근거 그룹 | 기존 순위·점수 | 새 순위·점수 | 변하지 않는 상태 |
| --- | ---: | ---: | --- |
| 대한조선 | 2위 55.391/85 | 1위 58.496/80 | NEAR_ENTRY, REVIEW |
| 현대위아 | 3위 53.115/85 | 2위 54.852/80 | NEAR_ENTRY, REVIEW |
| 노머스 | 1위 59.775/85 | 3위 45.679/80 | ENTRY_READY, REVIEW |
| 하나투어 | 4위 38.458/85 | 4위 35.778/80 | NEAR_ENTRY, REVIEW |

기술상 진입·근접은 5개 그대로이며, 그중 아모레퍼시픽홀딩스 002790은 20일 중복 제외를 유지한다. 실전 승인 0→0, 신규 발굴 0, 발송 0, HOLD. KTcs의 업종 참고점 15→20 같은 산술적 변화는 공식 순위·매수후보 변화가 아니다. 직전 2일 전체시장 우선 발굴 연구에서 분기자료 미확인 180/181건이었던 문제도 가중치 변경으로 해결되지 않는다. 신규 원본에서 동일 시각에 고정한 순위와 진입·근접 후보를 먼저 비교한 뒤 후속 도달만 독립 검증해야 한다. 수익성 판단은 보류한다.

실행: chat replay 49239957102, Artifact 16728334657 및 기준 16652973229의 ZIP 해시를 확인. 원본 미변경 및 배점 상한·미확인/0점 구분·중복/위험경계·31건 대조 테스트 5개 통과. 아래는 이번 배점 실험의 별도 결과물이며 기존 Actions Artifact를 재작성한 것이 아니다. 12/15 08:00 이후 12/14 WORK 정규장 원본 확보 시 고정계획 4개와 현대글로비스 참고구간을 변경 없이 관측.

<details><summary>배점 비교 자료·재현 코드</summary>

```json
{
  "result": {
    "excess": {
      "any": 28,
      "relative_strength": 25,
      "turnover": 12
    },
    "partitions": [
      {
        "mask": [
          "structure",
          "growth",
          "turnover",
          "relative_strength"
        ],
        "n": 4,
        "old": [
          {
            "code": "473980",
            "name": "노머스",
            "old": "59.775",
            "new": "45.679",
            "old_cap": 85,
            "new_cap": 80,
            "price": "ENTRY_READY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "5"
          },
          {
            "code": "439260",
            "name": "대한조선",
            "old": "55.391",
            "new": "58.4958",
            "old_cap": 85,
            "new_cap": 80,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "25"
          },
          {
            "code": "011210",
            "name": "현대위아",
            "old": "53.115",
            "new": "54.852",
            "old_cap": 85,
            "new_cap": 80,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "20"
          },
          {
            "code": "039130",
            "name": "하나투어",
            "old": "38.458",
            "new": "35.7778",
            "old_cap": 85,
            "new_cap": 80,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "5"
          }
        ],
        "new": [
          {
            "code": "439260",
            "name": "대한조선",
            "old": "55.391",
            "new": "58.4958",
            "old_cap": 85,
            "new_cap": 80,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "25"
          },
          {
            "code": "011210",
            "name": "현대위아",
            "old": "53.115",
            "new": "54.852",
            "old_cap": 85,
            "new_cap": 80,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "20"
          },
          {
            "code": "473980",
            "name": "노머스",
            "old": "59.775",
            "new": "45.679",
            "old_cap": 85,
            "new_cap": 80,
            "price": "ENTRY_READY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "5"
          },
          {
            "code": "039130",
            "name": "하나투어",
            "old": "38.458",
            "new": "35.7778",
            "old_cap": 85,
            "new_cap": 80,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": "5"
          }
        ],
        "reordered": 3
      },
      {
        "mask": [
          "structure",
          "turnover",
          "relative_strength"
        ],
        "n": 3,
        "old": [
          {
            "code": "002790",
            "name": "아모레퍼시픽홀딩스",
            "old": "61.223",
            "new": "37.9938",
            "old_cap": 80,
            "new_cap": 55,
            "price": "NEAR_ENTRY",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "090430",
            "name": "아모레퍼시픽",
            "old": "45.534",
            "new": "25.2008",
            "old_cap": 80,
            "new_cap": 55,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "005300",
            "name": "롯데칠성",
            "old": "39.005",
            "new": "28.0032",
            "old_cap": 80,
            "new_cap": 55,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "new": [
          {
            "code": "002790",
            "name": "아모레퍼시픽홀딩스",
            "old": "61.223",
            "new": "37.9938",
            "old_cap": 80,
            "new_cap": 55,
            "price": "NEAR_ENTRY",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "005300",
            "name": "롯데칠성",
            "old": "39.005",
            "new": "28.0032",
            "old_cap": 80,
            "new_cap": 55,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "090430",
            "name": "아모레퍼시픽",
            "old": "45.534",
            "new": "25.2008",
            "old_cap": 80,
            "new_cap": 55,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "reordered": 2
      },
      {
        "mask": [
          "turnover",
          "relative_strength"
        ],
        "n": 24,
        "old": [
          {
            "code": "001430",
            "name": "세아베스틸지주",
            "old": "45.0",
            "new": "20.0",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "010170",
            "name": "대한광통신",
            "old": "45.0",
            "new": "20.0",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "071050",
            "name": "한국금융지주",
            "old": "43.768",
            "new": "19.2608",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "039490",
            "name": "키움증권",
            "old": "37.958",
            "new": "15.7748",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "079160",
            "name": "CJ CGV",
            "old": "37.701",
            "new": "18.0902",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "025320",
            "name": "시노펙스",
            "old": "35.856",
            "new": "17.714",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "468530",
            "name": "프로티나",
            "old": "33.657",
            "new": "13.1942",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "011200",
            "name": "HMM",
            "old": "33.333",
            "new": "12.9998",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "012200",
            "name": "계양전기",
            "old": "33.333",
            "new": "12.9998",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "086280",
            "name": "현대글로비스",
            "old": "32.48",
            "new": "16.87",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "004100",
            "name": "태양금속",
            "old": "30.642",
            "new": "11.3852",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "058850",
            "name": "KTcs",
            "old": "30.521",
            "new": "12.2968",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "298050",
            "name": "HS효성첨단소재",
            "old": "29.879",
            "new": "12.0768",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "012750",
            "name": "에스원",
            "old": "28.908",
            "new": "15.977",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "097950",
            "name": "CJ제일제당",
            "old": "28.061",
            "new": "11.6818",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "0126Z0",
            "name": "삼성에피스홀딩스",
            "old": "25.345",
            "new": "11.0028",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "013580",
            "name": "계룡건설",
            "old": "25.045",
            "new": "10.9278",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "215200",
            "name": "메가스터디교육",
            "old": "23.868",
            "new": "13.086",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "005380",
            "name": "현대차",
            "old": "21.082",
            "new": "12.421",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "138040",
            "name": "메리츠금융지주",
            "old": "20.589",
            "new": "9.8138",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "000080",
            "name": "하이트진로",
            "old": "18.903",
            "new": "8.693",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "038500",
            "name": "삼표시멘트",
            "old": "18.017",
            "new": "9.1708",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "009450",
            "name": "경동나비엔",
            "old": "16.43",
            "new": "7.604",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "086670",
            "name": "비엠티",
            "old": "11.731",
            "new": "6.0852",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "new": [
          {
            "code": "001430",
            "name": "세아베스틸지주",
            "old": "45.0",
            "new": "20.0",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "010170",
            "name": "대한광통신",
            "old": "45.0",
            "new": "20.0",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "071050",
            "name": "한국금융지주",
            "old": "43.768",
            "new": "19.2608",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "079160",
            "name": "CJ CGV",
            "old": "37.701",
            "new": "18.0902",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "025320",
            "name": "시노펙스",
            "old": "35.856",
            "new": "17.714",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "086280",
            "name": "현대글로비스",
            "old": "32.48",
            "new": "16.87",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "012750",
            "name": "에스원",
            "old": "28.908",
            "new": "15.977",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "039490",
            "name": "키움증권",
            "old": "37.958",
            "new": "15.7748",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "468530",
            "name": "프로티나",
            "old": "33.657",
            "new": "13.1942",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "215200",
            "name": "메가스터디교육",
            "old": "23.868",
            "new": "13.086",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "011200",
            "name": "HMM",
            "old": "33.333",
            "new": "12.9998",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "012200",
            "name": "계양전기",
            "old": "33.333",
            "new": "12.9998",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "005380",
            "name": "현대차",
            "old": "21.082",
            "new": "12.421",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "058850",
            "name": "KTcs",
            "old": "30.521",
            "new": "12.2968",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "298050",
            "name": "HS효성첨단소재",
            "old": "29.879",
            "new": "12.0768",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "097950",
            "name": "CJ제일제당",
            "old": "28.061",
            "new": "11.6818",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "004100",
            "name": "태양금속",
            "old": "30.642",
            "new": "11.3852",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "0126Z0",
            "name": "삼성에피스홀딩스",
            "old": "25.345",
            "new": "11.0028",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "013580",
            "name": "계룡건설",
            "old": "25.045",
            "new": "10.9278",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "138040",
            "name": "메리츠금융지주",
            "old": "20.589",
            "new": "9.8138",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "038500",
            "name": "삼표시멘트",
            "old": "18.017",
            "new": "9.1708",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "000080",
            "name": "하이트진로",
            "old": "18.903",
            "new": "8.693",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "009450",
            "name": "경동나비엔",
            "old": "16.43",
            "new": "7.604",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": null,
            "growth": null
          },
          {
            "code": "086670",
            "name": "비엠티",
            "old": "11.731",
            "new": "6.0852",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "reordered": 18
      }
    ],
    "research_reference_partitions": [
      {
        "mask": [
          "growth",
          "sector",
          "turnover",
          "relative_strength"
        ],
        "n": 17,
        "old": [
          {
            "code": "001430",
            "name": "세아베스틸지주",
            "old": "49.0",
            "new": "40.0",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "010170",
            "name": "대한광통신",
            "old": "49.0",
            "new": "40.0",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "058850",
            "name": "KTcs",
            "old": "48.521",
            "new": "47.2968",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "20.0",
            "growth": "15"
          },
          {
            "code": "071050",
            "name": "한국금융지주",
            "old": "44.768",
            "new": "24.2608",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          },
          {
            "code": "079160",
            "name": "CJ CGV",
            "old": "42.701",
            "new": "43.0902",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "039490",
            "name": "키움증권",
            "old": "38.958",
            "new": "20.7748",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          },
          {
            "code": "011200",
            "name": "HMM",
            "old": "38.333",
            "new": "37.9998",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "086280",
            "name": "현대글로비스",
            "old": "37.48",
            "new": "41.87",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "298050",
            "name": "HS효성첨단소재",
            "old": "34.879",
            "new": "37.0768",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "004100",
            "name": "태양금속",
            "old": "34.642",
            "new": "31.3852",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "012750",
            "name": "에스원",
            "old": "32.908",
            "new": "35.977",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "097950",
            "name": "CJ제일제당",
            "old": "31.061",
            "new": "26.6818",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "15"
          },
          {
            "code": "013580",
            "name": "계룡건설",
            "old": "30.045",
            "new": "35.9278",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "005380",
            "name": "현대차",
            "old": "24.082",
            "new": "27.421",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "15"
          },
          {
            "code": "000080",
            "name": "하이트진로",
            "old": "20.903",
            "new": "18.693",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "10"
          },
          {
            "code": "038500",
            "name": "삼표시멘트",
            "old": "20.017",
            "new": "19.1708",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "10"
          },
          {
            "code": "086670",
            "name": "비엠티",
            "old": "16.731",
            "new": "31.0852",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          }
        ],
        "new": [
          {
            "code": "058850",
            "name": "KTcs",
            "old": "48.521",
            "new": "47.2968",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "20.0",
            "growth": "15"
          },
          {
            "code": "079160",
            "name": "CJ CGV",
            "old": "42.701",
            "new": "43.0902",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "086280",
            "name": "현대글로비스",
            "old": "37.48",
            "new": "41.87",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "001430",
            "name": "세아베스틸지주",
            "old": "49.0",
            "new": "40.0",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "010170",
            "name": "대한광통신",
            "old": "49.0",
            "new": "40.0",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "011200",
            "name": "HMM",
            "old": "38.333",
            "new": "37.9998",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "298050",
            "name": "HS효성첨단소재",
            "old": "34.879",
            "new": "37.0768",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "012750",
            "name": "에스원",
            "old": "32.908",
            "new": "35.977",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "013580",
            "name": "계룡건설",
            "old": "30.045",
            "new": "35.9278",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "004100",
            "name": "태양금속",
            "old": "34.642",
            "new": "31.3852",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "086670",
            "name": "비엠티",
            "old": "16.731",
            "new": "31.0852",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "005380",
            "name": "현대차",
            "old": "24.082",
            "new": "27.421",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "15"
          },
          {
            "code": "097950",
            "name": "CJ제일제당",
            "old": "31.061",
            "new": "26.6818",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "15"
          },
          {
            "code": "071050",
            "name": "한국금융지주",
            "old": "44.768",
            "new": "24.2608",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          },
          {
            "code": "039490",
            "name": "키움증권",
            "old": "38.958",
            "new": "20.7748",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          },
          {
            "code": "038500",
            "name": "삼표시멘트",
            "old": "20.017",
            "new": "19.1708",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "10"
          },
          {
            "code": "000080",
            "name": "하이트진로",
            "old": "20.903",
            "new": "18.693",
            "old_cap": 65,
            "new_cap": 65,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "10"
          }
        ],
        "reordered": 15
      },
      {
        "mask": [
          "growth",
          "turnover",
          "relative_strength"
        ],
        "n": 1,
        "old": [
          {
            "code": "468530",
            "name": "프로티나",
            "old": "33.657",
            "new": "13.1942",
            "old_cap": 50,
            "new_cap": 45,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": "0"
          }
        ],
        "new": [
          {
            "code": "468530",
            "name": "프로티나",
            "old": "33.657",
            "new": "13.1942",
            "old_cap": 50,
            "new_cap": 45,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": "0"
          }
        ],
        "reordered": 0
      },
      {
        "mask": [
          "sector",
          "turnover",
          "relative_strength"
        ],
        "n": 5,
        "old": [
          {
            "code": "025320",
            "name": "시노펙스",
            "old": "35.856",
            "new": "17.714",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "012200",
            "name": "계양전기",
            "old": "33.333",
            "new": "12.9998",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "215200",
            "name": "메가스터디교육",
            "old": "23.868",
            "new": "13.086",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "138040",
            "name": "메리츠금융지주",
            "old": "20.589",
            "new": "9.8138",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "009450",
            "name": "경동나비엔",
            "old": "16.43",
            "new": "7.604",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          }
        ],
        "new": [
          {
            "code": "025320",
            "name": "시노펙스",
            "old": "35.856",
            "new": "17.714",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "215200",
            "name": "메가스터디교육",
            "old": "23.868",
            "new": "13.086",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "012200",
            "name": "계양전기",
            "old": "33.333",
            "new": "12.9998",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "138040",
            "name": "메리츠금융지주",
            "old": "20.589",
            "new": "9.8138",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          },
          {
            "code": "009450",
            "name": "경동나비엔",
            "old": "16.43",
            "new": "7.604",
            "old_cap": 60,
            "new_cap": 40,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": null
          }
        ],
        "reordered": 2
      },
      {
        "mask": [
          "structure",
          "growth",
          "sector",
          "turnover",
          "relative_strength"
        ],
        "n": 5,
        "old": [
          {
            "code": "473980",
            "name": "노머스",
            "old": "59.775",
            "new": "45.679",
            "old_cap": 100,
            "new_cap": 100,
            "price": "ENTRY_READY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          },
          {
            "code": "439260",
            "name": "대한조선",
            "old": "55.391",
            "new": "58.4958",
            "old_cap": 100,
            "new_cap": 100,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "011210",
            "name": "현대위아",
            "old": "53.115",
            "new": "54.852",
            "old_cap": 100,
            "new_cap": 100,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "005300",
            "name": "롯데칠성",
            "old": "41.005",
            "new": "38.0032",
            "old_cap": 100,
            "new_cap": 100,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "10"
          },
          {
            "code": "039130",
            "name": "하나투어",
            "old": "38.458",
            "new": "35.7778",
            "old_cap": 100,
            "new_cap": 100,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          }
        ],
        "new": [
          {
            "code": "439260",
            "name": "대한조선",
            "old": "55.391",
            "new": "58.4958",
            "old_cap": 100,
            "new_cap": 100,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "25"
          },
          {
            "code": "011210",
            "name": "현대위아",
            "old": "53.115",
            "new": "54.852",
            "old_cap": 100,
            "new_cap": 100,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "20"
          },
          {
            "code": "473980",
            "name": "노머스",
            "old": "59.775",
            "new": "45.679",
            "old_cap": 100,
            "new_cap": 100,
            "price": "ENTRY_READY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          },
          {
            "code": "005300",
            "name": "롯데칠성",
            "old": "41.005",
            "new": "38.0032",
            "old_cap": 100,
            "new_cap": 100,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "WATCH",
            "approved": false,
            "sector": "0.0",
            "growth": "10"
          },
          {
            "code": "039130",
            "name": "하나투어",
            "old": "38.458",
            "new": "35.7778",
            "old_cap": 100,
            "new_cap": 100,
            "price": "NEAR_ENTRY",
            "status": "REVIEW",
            "approved": false,
            "sector": "0.0",
            "growth": "5"
          }
        ],
        "reordered": 3
      },
      {
        "mask": [
          "structure",
          "sector",
          "turnover",
          "relative_strength"
        ],
        "n": 1,
        "old": [
          {
            "code": "090430",
            "name": "아모레퍼시픽",
            "old": "45.534",
            "new": "25.2008",
            "old_cap": 95,
            "new_cap": 75,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": "0.0",
            "growth": null
          }
        ],
        "new": [
          {
            "code": "090430",
            "name": "아모레퍼시픽",
            "old": "45.534",
            "new": "25.2008",
            "old_cap": 95,
            "new_cap": 75,
            "price": "TOO_FAR_ABOVE_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": "0.0",
            "growth": null
          }
        ],
        "reordered": 0
      },
      {
        "mask": [
          "structure",
          "turnover",
          "relative_strength"
        ],
        "n": 1,
        "old": [
          {
            "code": "002790",
            "name": "아모레퍼시픽홀딩스",
            "old": "61.223",
            "new": "37.9938",
            "old_cap": 80,
            "new_cap": 55,
            "price": "NEAR_ENTRY",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "new": [
          {
            "code": "002790",
            "name": "아모레퍼시픽홀딩스",
            "old": "61.223",
            "new": "37.9938",
            "old_cap": 80,
            "new_cap": 55,
            "price": "NEAR_ENTRY",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "reordered": 0
      },
      {
        "mask": [
          "turnover",
          "relative_strength"
        ],
        "n": 1,
        "old": [
          {
            "code": "0126Z0",
            "name": "삼성에피스홀딩스",
            "old": "25.345",
            "new": "11.0028",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "new": [
          {
            "code": "0126Z0",
            "name": "삼성에피스홀딩스",
            "old": "25.345",
            "new": "11.0028",
            "old_cap": 45,
            "new_cap": 20,
            "price": "NO_CONFIRMED_ENTRY_BAND",
            "status": "EXCLUDED",
            "approved": false,
            "sector": null,
            "growth": null
          }
        ],
        "reordered": 0
      }
    ],
    "technical_count": 5,
    "approved_before": 0,
    "approved_after": 0,
    "duplicate_removed": [
      "002790"
    ],
    "price_watch": [
      {
        "code": "473980",
        "name": "노머스",
        "old": "59.775",
        "new": "45.679",
        "old_cap": 85,
        "new_cap": 80,
        "price": "ENTRY_READY",
        "status": "REVIEW",
        "approved": false,
        "sector": null,
        "growth": "5"
      },
      {
        "code": "002790",
        "name": "아모레퍼시픽홀딩스",
        "old": "61.223",
        "new": "37.9938",
        "old_cap": 80,
        "new_cap": 55,
        "price": "NEAR_ENTRY",
        "status": "EXCLUDED",
        "approved": false,
        "sector": null,
        "growth": null
      },
      {
        "code": "439260",
        "name": "대한조선",
        "old": "55.391",
        "new": "58.4958",
        "old_cap": 85,
        "new_cap": 80,
        "price": "NEAR_ENTRY",
        "status": "REVIEW",
        "approved": false,
        "sector": null,
        "growth": "25"
      },
      {
        "code": "011210",
        "name": "현대위아",
        "old": "53.115",
        "new": "54.852",
        "old_cap": 85,
        "new_cap": 80,
        "price": "NEAR_ENTRY",
        "status": "REVIEW",
        "approved": false,
        "sector": null,
        "growth": "20"
      },
      {
        "code": "039130",
        "name": "하나투어",
        "old": "38.458",
        "new": "35.7778",
        "old_cap": 85,
        "new_cap": 80,
        "price": "NEAR_ENTRY",
        "status": "REVIEW",
        "approved": false,
        "sector": null,
        "growth": "5"
      }
    ],
    "source_runs": {
      "chat": 49239957102,
      "baseline": 49060389236
    }
  },
  "replay": {
    "audit.py": "\"\"\"Read-only, frozen 20261211 candidate ranking sensitivity. Never promotes candidates.\"\"\"\nfrom collections import Counter, defaultdict\nfrom decimal import Decimal as D\nimport hashlib,json,zipfile,sys\nfrom pathlib import Path\nOLD=dict(structure=35,growth=5,sector=15,turnover=25,relative_strength=20)\nNEW=dict(structure=35,growth=25,sector=20,turnover=15,relative_strength=5)\nTECH_STATES={'ENTRY_READY','NEAR_ENTRY'}\nARCHIVES=(\n ('../actual-1648/verified-chat.zip','dcaa1b8d3b4f42c1b3fadea9770f7b5377427993b447692f763bb18aa1081bfb','new.json'),\n ('../hanatour-1407/16652973229.zip','ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee','20261211/daily_decision.json'))\ndef read(spec):\n p,h,n=spec\n with open(p,'rb') as f:\n  if hashlib.file_digest(f,'sha256').hexdigest()!=h: raise ValueError('SOURCE_SHA256_MISMATCH')\n with zipfile.ZipFile(p) as z:return json.loads(z.read(n))\ndef project(values,weights):\n if set(values)!=set(OLD) or set(weights)!=set(OLD) or sum(weights.values())!=100: raise ValueError('SCHEMA_MISMATCH')\n out={}\n for k,cap in OLD.items():\n  v=values[k]\n  if v is None:out[k]=None;continue\n  if type(v) not in (float,int) or not D(str(v)).is_finite() or not 0<=D(str(v))<=cap:raise ValueError('INVALID_COMPONENT_'+k)\n  out[k]=D(str(v))*D(weights[k])/D(cap)\n keys=tuple(k for k in OLD if out[k] is not None)\n return keys, sum((out[k] for k in keys),D(0)),sum(weights[k] for k in keys),out\ndef canon(x):\n return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()\ndef guard(row,orig,contract):\n # Existing historical result and immutable price geometry; no fresh eligibility is invented.\n b=orig['band']; stop=orig['stop']; technical=row['price_state'] in TECH_STATES and orig['price_state'] in TECH_STATES\n in_bounds=bool(b and len(b)==2 and type(stop) is int and all(type(z) is int for z in b)\n                and 0<stop<b[0]<=b[1] and 20*(b[1]-stop)<=b[1])\n risk_guard=bool(contract['trade_approved'] and contract['delivery_authorized'] and row['core_pass'] is True and row['duplicate_clear_20d'] is True and row['after'] not in ('EXCLUDED','REVIEW'))\n return technical and in_bounds,technical and in_bounds and risk_guard\ndef winners(rows,key):\n return sorted(rows,key=lambda r:(-r[key],r['code']))\ndef audit(A,B):\n assert A['contract']['asof']==B['asof']=='20261211'\n rows={r['code']:r for r in A['rows']}; ori={r['code']:r for r in B['candidate_disposition']}\n assert len(rows)==len(A['rows'])==len(ori)==len(B['candidate_disposition'])==31 and rows.keys()==ori.keys()\n assert A['contract']['decision']=='HOLD' and A['contract']['trade_approved'] is False and A['contract']['delivery_authorized'] is False\n before=(canon(A),canon(B))\n excess=Counter(); effective=defaultdict(list); illustrative=defaultdict(list); price=[]\n for c,r in rows.items():\n  prior=ori[c]; base=r['components']\n  too=[k for k,v in base.items() if v is not None and v>NEW[k]]\n  if too:excess['any']+=1;excess.update(too)\n  allowed={}\n  for k in OLD:\n   v=prior['score_input'][k]['ranking']\n   if k=='sector':v=r['sector_rank_input']['ranking']\n   if k=='growth' and r['finance_basis']!='RECONSTRUCTED_FILING':v=None\n   if v is not None:assert v==base[k],(c,k,v,base[k])\n   allowed[k]=v\n  eligible,approved=guard(r,prior,A['contract'])\n  for values, groups in ((base,illustrative),(allowed,effective)):\n   mask,s1,cap1,_=project(values,OLD); new_mask,s2,cap2,detail=project(values,NEW);assert mask==new_mask\n   rec=dict(code=c,name=r['name'],old=s1,new=s2,old_cap=cap1,new_cap=cap2,price=r['price_state'],status=r['after'],approved=approved,sector=detail['sector'],growth=detail['growth'])\n   groups[mask].append(rec)\n   if values is allowed and eligible:price.append(rec)\n result=dict(excess=dict(excess),partitions=[],research_reference_partitions=[],technical_count=len(price),\n   approved_before=sum(x['approved'] for x in price),approved_after=sum(x['approved'] for x in price),\n   duplicate_removed=[x['code'] for x in price if rows[x['code']]['duplicate_clear_20d'] is False],\n   price_watch=price,source_runs={'chat':49239957102,'baseline':49060389236})\n for key,slices in (('partitions',effective),('research_reference_partitions',illustrative)):\n  for mask,group in sorted(slices.items()):\n   a,b=winners(group,'old'),winners(group,'new')\n   result[key].append(dict(mask=mask,n=len(group),old=a,new=b,reordered=sum(x['code']!=y['code'] for x,y in zip(a,b))))\n assert (canon(A),canon(B))==before\n return result\nif __name__=='__main__':\n r=audit(*(read(s) for s in ARCHIVES))\n out=json.dumps(r,ensure_ascii=False,indent=2,default=str)+'\\n'\n Path('result.json').write_text(out)\n print(r['excess'],r['technical_count'],r['duplicate_removed'],r['approved_before'],r['approved_after'])\n for k in ('partitions','research_reference_partitions'):\n  for g in r[k]:\n   print(k,g['mask'],g['n'],g['reordered'],[a['name'] for a in g['old'][:5]],'->',[b['name'] for b in g['new'][:5]])\n print(r['price_watch'])\n",
    "test_audit.py": "import unittest\nfrom audit import *\nclass Audit(unittest.TestCase):\n def test_caps(self):\n  keys,total,m,detail=project(OLD,NEW)\n  self.assertEqual((total,m,detail),(100,100,NEW))\n def test_missing_not_zero(self):\n  x=OLD|{'growth':None,'sector':0}\n  keys,total,m,detail=project(x,NEW)\n  self.assertNotIn('growth',keys);self.assertIn('sector',keys)\n  self.assertIsNone(detail['growth']);self.assertEqual(detail['sector'],0);self.assertEqual(m,75)\n def test_bad_values(self):\n  for n in (-1,5.01,float('nan'),True):\n   with self.assertRaises(ValueError):project(OLD|{'growth':n},NEW)\n def test_guard(self):\n  r={'price_state':'NEAR_ENTRY','after':'WATCH','core_pass':True,'duplicate_clear_20d':True}\n  p={'price_state':'NEAR_ENTRY','band':[98,100],'stop':95}\n  c={'trade_approved':True,'delivery_authorized':True}\n  self.assertEqual(guard(r,p,c),(True,True))\n  self.assertEqual(guard(r,p|{'stop':94},c),(False,False))\n  self.assertEqual(guard(r,p,c|{'delivery_authorized':False}),(True,False))\n  self.assertEqual(guard(r|{'duplicate_clear_20d':False},p,c),(True,False))\n def test_frozen(self):\n  result=audit(*(read(s) for s in ARCHIVES))\n  self.assertEqual(result['excess'],{'relative_strength':25,'turnover':12,'any':28})\n  self.assertEqual(result['technical_count'],5)\n  self.assertEqual(result['approved_before'],result['approved_after'])\n  self.assertEqual(result['approved_after'],0)\nif __name__=='__main__':unittest.main()\n"
  }
}
```
</details>
