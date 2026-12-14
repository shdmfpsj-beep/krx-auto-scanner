# DOTS 우량 성장주·주도 섹터 우선 발굴 (연구 전용)
2026-12-14. 기존 EARLY SIGNAL의 기술 조건을 추가하지 않고 발굴 순서만 비교했다.

| 기준일 | 전체시장 | 주도 업종 + 5일 상대강도 개선 | 분기 재무 수치 있음 | 실적 성장 요건 충족 | 고정 기술 엔진 ENTRY_READY/NEAR_ENTRY |
| --- | ---: | ---: | ---: | ---: | ---: |
| 12/07 | 2,772 | 124 | 0 | 0 확인 | 0 |
| 12/11 | 2,770 | 57 | 1 (참고만) | 0 확인 | 0 |

동일 시장의 날짜별 공식 업종과 종목 제외 동종군으로 거래대금·비중 상승, 양의 상대수익 및 55% 상승 폭이 5·10일 모두 유지되는지 평가했다. 개별 5일 시장 중위 대비 상대강도는 양수이면서 직전 비중첩 5일보다 높은 경우만 관찰했다. 기존 차트 검증의 기술 기준(20일 거래대금, 과열, 상대강도 및 입구 판정)은 그대로 재사용했다. 성장 교집합은 공식 분기 매출/영업이익 YoY 증가, 흑자·영업이익률 개선의 공통 범위. 기초 분기 수치가 없으면 미확인, 적자축소를 양의 증가율로 처리하지 않으며 업종 분류를 기업 사업 수혜 증명으로 쓰지 않는다. EPS는 대조용, 재무 계정 또는 시즌별 추가 필수 심사로 쓰지 않는다. CAN SLIM의 성장·리더십과 SEPA의 추세/진입을 분리했으며, VCP 신규 조건은 적용하지 않았다.

12/07 chart-first 기존 공시 결합 21건 모두 WATCH. 12/11 ULTIMATE chart-first 원본 가격상 진입/근접 5건 (NEXTGEN 동일 상태 4건), 거래 승인 0. 대한조선은 재구성 공시 기준 성장 요건 통과 및 기존 근접대 [37300,38100], 위험 4.9869%, 다만 업종 5일·10일 교집합 미달. KTcs는 IT서비스 주도 및 개별 RS 개선, 참고 공시상 매출 -6.9163%, 영업이익 +35.5149%, 이익률 +1.5562%p로 동시 성장 미달, 실제 매수범위도 없음. 다우기술·시프트업은 업종/RS를 충족하지만 해당 날짜 상승 구조·신규 패턴이 미확정이고 분기 자료는 검증하지 못했다. 성장 자료가 없는 180 후보일을 실패나 0점으로 처리하지 않았다. 두 날짜에서 기술 범위/패널/타점 차단을 각각 구분했다. 12/07 103 기술 범위 미달, 21 패널 미확인; 12/11 46 기술 범위 미달, 8 패널 미확인, 3 타점 미확정. 확인된 대안 매수범위가 없어 선행일수·가격 도달률은 계산 불가이지 0%가 아님. 테스트는 기존 차트의 전 종목 성과 비교가 아니라 날짜별 전체시장 업종 선별 후 세부 독립 재검사다.

결론: 현재 자료는 차트 후보 위주라 전체시장 성장 우선 방식의 우위를 입증할 수 없다. 다음 날짜에는 업종·RS 통과 종목 중 패널·유동성 정상인 종목의 공시를 우선 결합한 뒤 기존 기술 판정·구조손절 최대 5%를 그대로 적용한다. 12/15 08:00 KST 이후 WORK 12/14 공식 정규장 자료 확보 시 기존 고정 4종목과 현대글로비스 참고구간을 변경하지 않고 관측한다. 표본 부족이나 가격 도달을 실체결로 간주하지 않는다.

입력: 기존 정규장 원본 16614986547, 업종 아카이브 SHA 86cc8eddde07dd425836b204598ff8741246afac1266dec596f67b59e42320ae, 12/07 native 16117170232와 성장 대조 JSON, 12/11 16614474159·16652973229·16724199953. SHA는 코드에서 대조. 업종 매핑·기존 엔진 런타임은 직전 연구 24d0163의 압축본 경로 구조를 재사용. 기존 전체 replay: https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49239957102/artifacts/16728334657.

<details><summary>결과 자료와 재현 스크립트</summary>

```json
{
  "artifact": {
    "result": {
      "20261207": {
        "count": {
          "universe": 2772,
          "not_leading": 2136,
          "outside_positive_price_or_name_scope": 365,
          "sector_unknown": 51,
          "leading": 220,
          "leading_and_rs_improving": 124,
          "no_growth_data": 124
        },
        "baseline": [],
        "financial_coverage": [
          {
            "code": "097950",
            "name": "CJ제일제당",
            "sector": "음식료·담배",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261116000720",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 7.014160380768231,
                "op_yoy_pct": -7.4412902293614085,
                "operating_profit_krw": 309020544000,
                "margin_pct": 4.178662883481991,
                "margin_yoy_pp": -0.6526069246021109,
                "margin_vs_previous_quarters_pp": 0.7536719756434017,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": 2.431323125223317,
            "rs0": -0.37850178522385036,
            "native": "WATCH"
          },
          {
            "code": "439260",
            "name": "대한조선",
            "sector": "운송장비·부품",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261116000490",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 19.60150112066419,
                "op_yoy_pct": 24.45111454608526,
                "operating_profit_krw": 82745865948,
                "margin_pct": 25.252331736054202,
                "margin_yoy_pp": 0.9840333488134873,
                "margin_vs_previous_quarters_pp": -1.590287116664446,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -3.035836783610024,
            "rs0": 4.069283845693028,
            "native": "WATCH"
          },
          {
            "code": "004830",
            "name": "덕성",
            "sector": "화학",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261116001315",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": -30.31020242231264,
                "op_yoy_pct": -94.67674222674007,
                "operating_profit_krw": 128252396,
                "margin_pct": 0.438207883984533,
                "margin_yoy_pp": -5.2986209589154,
                "margin_vs_previous_quarters_pp": -2.1228528689819384,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -6.365770144143134,
            "rs0": 9.157108880705977,
            "native": "WATCH"
          },
          {
            "code": "145720",
            "name": "덴티움",
            "sector": "의료·정밀기기",
            "leading": null,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261116001423",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 0.07674104847839036,
                "op_yoy_pct": 27.60333129732766,
                "operating_profit_krw": 15913962963,
                "margin_pct": 20.32984750478215,
                "margin_yoy_pp": 4.385554643411169,
                "margin_vs_previous_quarters_pp": 1.329464326445315,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -5.3955291210246,
            "rs0": 2.839262593254821,
            "native": "WATCH"
          },
          {
            "code": "020150",
            "name": "롯데에너지머티리얼즈",
            "sector": "전기·전자",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "NONPROFITABLE_QUARTER",
                "receipt": "20261116001294",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 101.58644419254483,
                "op_yoy_pct": null,
                "operating_profit_krw": -21251804395,
                "margin_pct": -7.3360066595975075,
                "margin_yoy_pp": 16.520536212184282,
                "margin_vs_previous_quarters_pp": -1.1569367590633095,
                "positive_vs_prior_quarters_aggregate": false,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -3.8972119990635656,
            "rs0": 15.954758098936317,
            "native": "WATCH"
          },
          {
            "code": "039130",
            "name": "하나투어",
            "sector": "일반서비스",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261116000897",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": -9.399842657310343,
                "op_yoy_pct": -38.02488386230709,
                "operating_profit_krw": 5131966005,
                "margin_pct": 4.594506997404935,
                "margin_yoy_pp": -2.122109006220542,
                "margin_vs_previous_quarters_pp": -3.0548983645739076,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -4.78482613008675,
            "rs0": -3.856074950783017,
            "native": "WATCH"
          },
          {
            "code": "000080",
            "name": "하이트진로",
            "sector": "음식료·담배",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261113000784",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": -5.545076391299708,
                "op_yoy_pct": 6.163833809035757,
                "operating_profit_krw": 57746588691,
                "margin_pct": 9.131245935788991,
                "margin_yoy_pp": 1.0070937987379986,
                "margin_vs_previous_quarters_pp": -0.8631313852453137,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": 4.705716984894415,
            "rs0": -4.8263843106680415,
            "native": "WATCH"
          },
          {
            "code": "005430",
            "name": "한국공항",
            "sector": "운송·창고",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261116001151",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 9.954105522117418,
                "op_yoy_pct": 3.801315416305262,
                "operating_profit_krw": 15017873541,
                "margin_pct": 8.180026057411148,
                "margin_yoy_pp": -0.4848684545997489,
                "margin_vs_previous_quarters_pp": -1.088224114005111,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -3.122559377500511,
            "rs0": -0.7513539812438408,
            "native": "WATCH"
          },
          {
            "code": "403870",
            "name": "HPSP",
            "sector": "기계·장비",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261116001497",
                "period": "11014",
                "division": "OFS",
                "sales_yoy_pct": 61.03270634931488,
                "op_yoy_pct": 84.31871849776546,
                "operating_profit_krw": 27845466483,
                "margin_pct": 53.95804669618166,
                "margin_yoy_pp": 6.816821108102388,
                "margin_vs_previous_quarters_pp": -2.9834627474845,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -4.460093896713612,
            "rs0": 5.9895722802911555,
            "native": "WATCH"
          },
          {
            "code": "473980",
            "name": "노머스",
            "sector": "오락·문화",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261116001035",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": -20.554872024812365,
                "op_yoy_pct": -7.786397934528011,
                "operating_profit_krw": 5007888929,
                "margin_pct": 22.802192099309263,
                "margin_yoy_pp": 3.157334628518255,
                "margin_vs_previous_quarters_pp": 1.068161440254728,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -4.530744336569581,
            "rs0": -4.922197992536903,
            "native": "WATCH"
          },
          {
            "code": "093520",
            "name": "매커스",
            "sector": "유통",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261113000604",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 37.20748319587648,
                "op_yoy_pct": 139.39418880192846,
                "operating_profit_krw": 9223719526,
                "margin_pct": 13.62853937231931,
                "margin_yoy_pp": 5.817415818025334,
                "margin_vs_previous_quarters_pp": -4.488040156635129,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -3.9279869067103124,
            "rs0": -1.894794099261854,
            "native": "WATCH"
          },
          {
            "code": "086670",
            "name": "비엠티",
            "sector": "기계·장비",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261113000198",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 34.005665820414734,
                "op_yoy_pct": 53.61470580708876,
                "operating_profit_krw": 8928984836,
                "margin_pct": 17.78564085329599,
                "margin_yoy_pp": 2.270351271699733,
                "margin_vs_previous_quarters_pp": 8.206216243979812,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": 3.3950617283950546,
            "rs0": 1.1552306549389657,
            "native": "WATCH"
          },
          {
            "code": "038500",
            "name": "삼표시멘트",
            "sector": "비금속",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "PROFITABLE_MIXED",
                "receipt": "20261116001644",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": -1.2366140751557064,
                "op_yoy_pct": -39.00171360815381,
                "operating_profit_krw": 7849877189,
                "margin_pct": 5.084519823623293,
                "margin_yoy_pp": -3.1479146148981507,
                "margin_vs_previous_quarters_pp": -1.1308391418012473,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -1.3722126929674117,
            "rs0": 4.8975677616517554,
            "native": "WATCH"
          },
          {
            "code": "122640",
            "name": "예스티",
            "sector": "기계·장비",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261111000039",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 134.1560023680436,
                "op_yoy_pct": 887.3873452817886,
                "operating_profit_krw": 11004299752,
                "margin_pct": 25.12139276577964,
                "margin_yoy_pp": 19.163928421051068,
                "margin_vs_previous_quarters_pp": 14.137249512151495,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -4.633204633204635,
            "rs0": 8.668013383779694,
            "native": "WATCH"
          },
          {
            "code": "030530",
            "name": "원익홀딩스",
            "sector": "화학",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": false,
              "metric": {
                "state": "TURNAROUND_REPORTED",
                "receipt": "20261116001785",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 41.7469365452398,
                "op_yoy_pct": null,
                "operating_profit_krw": 25265886433,
                "margin_pct": 12.430348141102849,
                "margin_yoy_pp": 18.05646457210105,
                "margin_vs_previous_quarters_pp": 8.866681056771593,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -13.61573373676248,
            "rs0": -5.406431946974721,
            "native": "WATCH"
          },
          {
            "code": "251970",
            "name": "펌텍코리아",
            "sector": "화학",
            "leading": false,
            "growth": {
              "basis": "ARCHIVED_DATED_QUARTER",
              "positive": true,
              "metric": {
                "state": "PROFITABLE_GROWTH_REPORTED",
                "receipt": "20261116001860",
                "period": "11014",
                "division": "CFS",
                "sales_yoy_pct": 26.74998180119772,
                "op_yoy_pct": 64.0077443767656,
                "operating_profit_krw": 25133417244,
                "margin_pct": 20.30184125586653,
                "margin_yoy_pp": 4.611984539097779,
                "margin_vs_previous_quarters_pp": 3.7082670581424866,
                "positive_vs_prior_quarters_aggregate": true,
                "recurrence": "ONE_OFFS_NOT_VERIFIED"
              }
            },
            "rs": -4.8267326732673315,
            "rs0": -2.7673944483020074,
            "native": "WATCH"
          }
        ],
        "topdown": [],
        "priority_codes": [
          "010280",
          "020180",
          "023770",
          "030520",
          "032680",
          "035600",
          "036120",
          "038540",
          "038680",
          "041020",
          "041460",
          "042000",
          "042420",
          "042500",
          "045340",
          "046440",
          "047560",
          "049480",
          "050960",
          "052400",
          "052790",
          "053300",
          "053580",
          "053980",
          "054920",
          "057680",
          "058630",
          "060850",
          "064480",
          "065370",
          "065440",
          "067000",
          "067010",
          "067920",
          "069410",
          "070590",
          "072770",
          "075130",
          "079940",
          "085810",
          "088340",
          "089230",
          "089850",
          "090850",
          "093320",
          "094480",
          "094860",
          "096250",
          "099390",
          "100030",
          "115500",
          "123420",
          "127710",
          "131090",
          "131370",
          "134580",
          "136540",
          "139670",
          "140430",
          "143240",
          "148780",
          "150900",
          "153460",
          "173130",
          "184230",
          "189690",
          "192250",
          "197140",
          "199480",
          "207760",
          "208350",
          "208860",
          "214270",
          "215000",
          "219420",
          "220180",
          "232830",
          "239340",
          "250060",
          "258790",
          "262840",
          "263860",
          "274400",
          "275630",
          "279600",
          "290090",
          "290270",
          "290560",
          "294570",
          "303530",
          "307870",
          "328380",
          "331740",
          "333050",
          "336060",
          "337930",
          "340810",
          "351330",
          "356680",
          "356890",
          "367000",
          "372800",
          "376980",
          "377450",
          "384470",
          "389680",
          "402030",
          "411080",
          "413640",
          "417860",
          "420610",
          "424760",
          "430690",
          "431190",
          "434480",
          "440320",
          "443670",
          "444530",
          "461300",
          "462980",
          "465480",
          "466410",
          "475460",
          "950190"
        ]
      },
      "20261211": {
        "count": {
          "universe": 2770,
          "not_leading": 2247,
          "outside_positive_price_or_name_scope": 379,
          "leading": 99,
          "sector_unknown": 45,
          "leading_and_rs_improving": 57,
          "growth_not_positive": 1,
          "no_growth_data": 56
        },
        "baseline": [
          {
            "code": "439260",
            "name": "대한조선",
            "status": "NEAR_ENTRY",
            "band": [
              37300,
              38100
            ],
            "risk": 4.986876640419948,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": true,
              "metric": {
                "receipt": "20261116000490",
                "division": "CFS",
                "sales_yoy_pct": 19.60150112066419,
                "op_yoy_pct": 24.45111454608526,
                "operating_profit_krw": 82745865948,
                "margin_yoy_pp": 0.9840333488134873,
                "eps": [
                  969,
                  2026
                ]
              }
            }
          },
          {
            "code": "002790",
            "name": "아모레퍼시픽홀딩스",
            "status": "NEAR_ENTRY",
            "band": [
              28050,
              28550
            ],
            "risk": 3.677758318739054,
            "growth": {
              "basis": "MISSING",
              "positive": null
            }
          },
          {
            "code": "039130",
            "name": "하나투어",
            "status": "NEAR_ENTRY",
            "band": [
              29200,
              30100
            ],
            "risk": 4.983388704318937,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": false,
              "metric": {
                "receipt": "20261116000897",
                "division": "CFS",
                "sales_yoy_pct": -9.399842657310343,
                "op_yoy_pct": -38.02488386230709,
                "operating_profit_krw": 5131966005,
                "margin_yoy_pp": -2.122109006220542,
                "eps": [
                  468,
                  497
                ]
              }
            }
          },
          {
            "code": "011210",
            "name": "현대위아",
            "status": "NEAR_ENTRY",
            "band": [
              48950,
              50600
            ],
            "risk": 4.940711462450593,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": false,
              "metric": {
                "receipt": "20261113000731",
                "division": "CFS",
                "sales_yoy_pct": 14.27229741504501,
                "op_yoy_pct": 5.518052769634307,
                "operating_profit_krw": 54709000000,
                "margin_yoy_pp": -0.1845834201405102,
                "eps": null
              }
            }
          },
          {
            "code": "473980",
            "name": "노머스",
            "status": "ENTRY_READY",
            "band": [
              11520,
              11730
            ],
            "risk": 4.94458653026428,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": false,
              "metric": {
                "receipt": "20261116001035",
                "division": "CFS",
                "sales_yoy_pct": -20.554872024812365,
                "op_yoy_pct": -7.786397934528011,
                "operating_profit_krw": 5007888929,
                "margin_yoy_pp": 3.157334628518255,
                "eps": [
                  -96,
                  539
                ]
              }
            }
          }
        ],
        "financial_coverage": [
          {
            "code": "079160",
            "name": "CJ CGV",
            "sector": "오락·문화",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261116001326",
                "division": "CFS",
                "sales_yoy_pct": 18.014036188321093,
                "op_yoy_pct": 215.2368434226506,
                "operating_profit_krw": 73589172385,
                "margin_yoy_pp": 6.690716986514286,
                "eps": null
              }
            },
            "rs": -1.0867864864697707,
            "rs0": 0.5297791104264649,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "097950",
            "name": "CJ제일제당",
            "sector": "음식료·담배",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116000720",
                "division": "CFS",
                "sales_yoy_pct": 7.014160380768231,
                "op_yoy_pct": -7.4412902293614085,
                "operating_profit_krw": 309020544000,
                "margin_yoy_pp": -0.6526069246021109,
                "eps": [
                  1195,
                  4550
                ]
              }
            },
            "rs": -1.3243387293662146,
            "rs0": -0.6490294438088906,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "011200",
            "name": "HMM",
            "sector": "운송·창고",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261112000381",
                "division": "CFS",
                "sales_yoy_pct": 52.49439105643232,
                "op_yoy_pct": 369.8384624454663,
                "operating_profit_krw": 1394645000000,
                "margin_yoy_pp": 22.82448177380994,
                "eps": [
                  1628,
                  298
                ]
              }
            },
            "rs": 0.6559065293254673,
            "rs0": 3.27272319817391,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "298050",
            "name": "HS효성첨단소재",
            "sector": "화학",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261113001399",
                "division": "CFS",
                "sales_yoy_pct": 12.333222762409912,
                "op_yoy_pct": 167.17835677544812,
                "operating_profit_krw": 51608404580,
                "margin_yoy_pp": 3.3241266255426165,
                "eps": [
                  3691,
                  -3054
                ]
              }
            },
            "rs": 1.4920968153166014,
            "rs0": 3.8596541836037,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "058850",
            "name": "KTcs",
            "sector": "IT 서비스",
            "leading": true,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116000673",
                "division": "CFS",
                "sales_yoy_pct": -6.916338922135945,
                "op_yoy_pct": 35.514879781815424,
                "operating_profit_krw": 12442257637,
                "margin_yoy_pp": 1.556206632806091,
                "eps": [
                  231,
                  186
                ]
              }
            },
            "rs": 5.85614147412733,
            "rs0": -3.08251313526009,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "009450",
            "name": "경동나비엔",
            "sector": "전기·전자",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261116002042",
                "division": "CFS",
                "sales_yoy_pct": 24.94874784833756,
                "op_yoy_pct": 372.9757373542775,
                "operating_profit_krw": 37803147637,
                "margin_yoy_pp": 7.274645830175752,
                "eps": [
                  -176,
                  966
                ]
              }
            },
            "rs": -3.149222603788704,
            "rs0": 1.4354979234486365,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "013580",
            "name": "계룡건설",
            "sector": "건설",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261116000690",
                "division": "CFS",
                "sales_yoy_pct": 20.68641616500848,
                "op_yoy_pct": 30.469262867435965,
                "operating_profit_krw": 50457777960,
                "margin_yoy_pp": 0.4737461196968745,
                "eps": [
                  659,
                  2775
                ]
              }
            },
            "rs": -0.9228562757391034,
            "rs0": 9.628954274419455,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "439260",
            "name": "대한조선",
            "sector": "운송장비·부품",
            "leading": false,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": true,
              "metric": {
                "receipt": "20261116000490",
                "division": "CFS",
                "sales_yoy_pct": 19.60150112066419,
                "op_yoy_pct": 24.45111454608526,
                "operating_profit_krw": 82745865948,
                "margin_yoy_pp": 0.9840333488134873,
                "eps": [
                  969,
                  2026
                ]
              }
            },
            "rs": 1.5249833063280094,
            "rs0": -3.4358806979299716,
            "native": "NEAR_ENTRY"
          },
          {
            "code": "005300",
            "name": "롯데칠성",
            "sector": "음식료·담배",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261112000693",
                "division": "CFS",
                "sales_yoy_pct": -2.693369061939954,
                "op_yoy_pct": -37.91977973426482,
                "operating_profit_krw": 56993822239,
                "margin_yoy_pp": -3.0797161113645206,
                "eps": [
                  3988,
                  5904
                ]
              }
            },
            "rs": -0.8928588139858751,
            "rs0": -0.4930630592948404,
            "native": "TOO_FAR_ABOVE_BAND"
          },
          {
            "code": "001430",
            "name": "세아베스틸지주",
            "sector": "금속",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116001409",
                "division": "CFS",
                "sales_yoy_pct": 14.085997072122215,
                "op_yoy_pct": -46.43329900640014,
                "operating_profit_krw": 14439763805,
                "margin_yoy_pp": -1.5443944777587986,
                "eps": [
                  -365,
                  939
                ]
              }
            },
            "rs": 2.8074739751221878,
            "rs0": -2.4918939367686965,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "012750",
            "name": "에스원",
            "sector": "일반서비스",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261116001584",
                "division": "CFS",
                "sales_yoy_pct": 2.571909357294877,
                "op_yoy_pct": 5.261144194778766,
                "operating_profit_krw": 65393937355,
                "margin_yoy_pp": 0.2331064649954459,
                "eps": [
                  1465,
                  1428
                ]
              }
            },
            "rs": -3.5354392748844554,
            "rs0": 2.749851378213064,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "004100",
            "name": "태양금속",
            "sector": "운송장비·부품",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261116001930",
                "division": "CFS",
                "sales_yoy_pct": 0.21047079406490976,
                "op_yoy_pct": 172.8116079558695,
                "operating_profit_krw": 6823638012,
                "margin_yoy_pp": 2.802016623092168,
                "eps": [
                  -147,
                  12
                ]
              }
            },
            "rs": -0.39409534903208643,
            "rs0": 4.100776193565614,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "039130",
            "name": "하나투어",
            "sector": "일반서비스",
            "leading": false,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": false,
              "metric": {
                "receipt": "20261116000897",
                "division": "CFS",
                "sales_yoy_pct": -9.399842657310343,
                "op_yoy_pct": -38.02488386230709,
                "operating_profit_krw": 5131966005,
                "margin_yoy_pp": -2.122109006220542,
                "eps": [
                  468,
                  497
                ]
              }
            },
            "rs": -2.0764413105542556,
            "rs0": -6.014219790030539,
            "native": "NEAR_ENTRY"
          },
          {
            "code": "000080",
            "name": "하이트진로",
            "sector": "음식료·담배",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261113000784",
                "division": "CFS",
                "sales_yoy_pct": -5.545076391299708,
                "op_yoy_pct": 6.163833809035757,
                "operating_profit_krw": 57746588691,
                "margin_yoy_pp": 1.0070937987379986,
                "eps": [
                  415,
                  489
                ]
              }
            },
            "rs": -1.0300338079659244,
            "rs0": 1.8852497844908278,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "086280",
            "name": "현대글로비스",
            "sector": "운송·창고",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116000562",
                "division": "CFS",
                "sales_yoy_pct": 23.094181953068205,
                "op_yoy_pct": 8.118393749024854,
                "operating_profit_krw": 566527899760,
                "margin_yoy_pp": -0.8667383227827175,
                "eps": [
                  7663,
                  5225
                ]
              }
            },
            "rs": 2.885190886115685,
            "rs0": 0.019306090590154312,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "011210",
            "name": "현대위아",
            "sector": "운송장비·부품",
            "leading": false,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": false,
              "metric": {
                "receipt": "20261113000731",
                "division": "CFS",
                "sales_yoy_pct": 14.27229741504501,
                "op_yoy_pct": 5.518052769634307,
                "operating_profit_krw": 54709000000,
                "margin_yoy_pp": -0.1845834201405102,
                "eps": null
              }
            },
            "rs": -0.07368354106905839,
            "rs0": -0.6680479300972042,
            "native": "NEAR_ENTRY"
          },
          {
            "code": "473980",
            "name": "노머스",
            "sector": "오락·문화",
            "leading": false,
            "growth": {
              "basis": "RECONSTRUCTED_FILING",
              "positive": false,
              "metric": {
                "receipt": "20261116001035",
                "division": "CFS",
                "sales_yoy_pct": -20.554872024812365,
                "op_yoy_pct": -7.786397934528011,
                "operating_profit_krw": 5007888929,
                "margin_yoy_pp": 3.157334628518255,
                "eps": [
                  -96,
                  539
                ]
              }
            },
            "rs": -2.6800252698265803,
            "rs0": -5.206736796937328,
            "native": "ENTRY_READY"
          },
          {
            "code": "010170",
            "name": "대한광통신",
            "sector": "전기·전자",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261113001249",
                "division": "CFS",
                "sales_yoy_pct": 39.26214935492529,
                "op_yoy_pct": null,
                "operating_profit_krw": 2923780019,
                "margin_yoy_pp": 20.347646715230166,
                "eps": [
                  -13,
                  -68
                ]
              }
            },
            "rs": 7.03240770568907,
            "rs0": -1.5398533540749604,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "215200",
            "name": "메가스터디교육",
            "sector": "일반서비스",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116001240",
                "division": "CFS",
                "sales_yoy_pct": 4.182182248873367,
                "op_yoy_pct": 0.9477586277055972,
                "operating_profit_krw": 53688636806,
                "margin_yoy_pp": -0.6612408844754253,
                "eps": [
                  3802,
                  3618
                ]
              }
            },
            "rs": 5.548043835394179,
            "rs0": -7.809928661783882,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "086670",
            "name": "비엠티",
            "sector": "기계·장비",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": true,
              "metric": {
                "receipt": "20261113000198",
                "division": "CFS",
                "sales_yoy_pct": 34.005665820414734,
                "op_yoy_pct": 53.61470580708876,
                "operating_profit_krw": 8928984836,
                "margin_yoy_pp": 2.270351271699733,
                "eps": [
                  455,
                  1386
                ]
              }
            },
            "rs": -1.2534585654552899,
            "rs0": 8.336478208678999,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "038500",
            "name": "삼표시멘트",
            "sector": "비금속",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116001644",
                "division": "CFS",
                "sales_yoy_pct": -1.2366140751557064,
                "op_yoy_pct": -39.00171360815381,
                "operating_profit_krw": 7849877189,
                "margin_yoy_pp": -3.1479146148981507,
                "eps": [
                  5,
                  43
                ]
              }
            },
            "rs": -0.2673796791443861,
            "rs0": -2.970312840240974,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "025320",
            "name": "시노펙스",
            "sector": "전기·전자",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261113001005",
                "division": "CFS",
                "sales_yoy_pct": -1.987626453677993,
                "op_yoy_pct": 312.4518002715533,
                "operating_profit_krw": 3421137955,
                "margin_yoy_pp": 3.758630350912753,
                "eps": [
                  -48,
                  68
                ]
              }
            },
            "rs": 7.0899776782129775,
            "rs0": -8.60606838904,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          },
          {
            "code": "468530",
            "name": "프로티나",
            "sector": "일반서비스",
            "leading": false,
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116001991",
                "division": "OFS",
                "sales_yoy_pct": -67.81855029964967,
                "op_yoy_pct": null,
                "operating_profit_krw": -4048950217,
                "margin_yoy_pp": -1654.6845405083936,
                "eps": [
                  -267,
                  -248
                ]
              }
            },
            "rs": 6.199497292464451,
            "rs0": -10.791658982091135,
            "native": "NO_CONFIRMED_ENTRY_BAND"
          }
        ],
        "topdown": [
          {
            "code": "058850",
            "name": "KTcs",
            "market": "KOSPI",
            "sector": "IT 서비스",
            "growth": {
              "basis": "REFERENCE_ONLY",
              "positive": false,
              "metric": {
                "receipt": "20261116000673",
                "division": "CFS",
                "sales_yoy_pct": -6.916338922135945,
                "op_yoy_pct": 35.514879781815424,
                "operating_profit_krw": 12442257637,
                "margin_yoy_pp": 1.556206632806091,
                "eps": [
                  231,
                  186
                ]
              }
            },
            "rs": 5.85614147412733,
            "rs0": -3.08251313526009,
            "native": "NO_CONFIRMED_ENTRY_BAND",
            "has_native_record": true
          }
        ],
        "priority_codes": [
          "003480",
          "004690",
          "005710",
          "007120",
          "012860",
          "013310",
          "013720",
          "015750",
          "017390",
          "019540",
          "023590",
          "024740",
          "030190",
          "034590",
          "035510",
          "043370",
          "053270",
          "053700",
          "058850",
          "058860",
          "066590",
          "067390",
          "067570",
          "071850",
          "078000",
          "078590",
          "080470",
          "092460",
          "099320",
          "104040",
          "105330",
          "108380",
          "118990",
          "122350",
          "122690",
          "123040",
          "123410",
          "123750",
          "125490",
          "126640",
          "130740",
          "151860",
          "170030",
          "192080",
          "212560",
          "241690",
          "251270",
          "259960",
          "265560",
          "266690",
          "286940",
          "288180",
          "307950",
          "419050",
          "448900",
          "462870",
          "478340"
        ]
      }
    },
    "dec7_report_sha256": "e676b9c0cd9bce9bd8db96063898e0f7a54677c023cc022c695af5253a36dba2"
  },
  "chart_replay": {
    "20261207": {
      "count": {
        "technical_universe_fail": 103,
        "price_panel_unverified": 21
      },
      "technical_rows": [],
      "near_misses": [],
      "scope_fail_reasons_nonexclusive": {
        "low_turnover": 79,
        "heat": 51,
        "rs20_nonpositive": 32
      }
    },
    "20261211": {
      "count": {
        "entry_not_confirmed": 3,
        "price_panel_unverified": 8,
        "technical_universe_fail": 46
      },
      "technical_rows": [],
      "near_misses": [
        {
          "code": "058850",
          "name": "KTcs",
          "native": null,
          "reasons": [
            "NO_FRESH_CONFIRMED_PATTERN",
            "RECOVERY_PENDING"
          ]
        },
        {
          "code": "023590",
          "name": "다우기술",
          "native": null,
          "reasons": [
            "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
            "NO_FRESH_CONFIRMED_PATTERN"
          ]
        },
        {
          "code": "462870",
          "name": "시프트업",
          "native": null,
          "reasons": [
            "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
            "NO_FRESH_CONFIRMED_PATTERN"
          ]
        }
      ],
      "scope_fail_reasons_nonexclusive": {
        "low_turnover": 33,
        "heat": 16,
        "rs20_nonpositive": 15
      }
    }
  },
  "approval": false,
  "code": {
    "audit.py": "\"\"\"Offline comparison; no approvals, quotes, execution or delivery.\"\"\"\nimport functools, hashlib, json, re, sys, zipfile, io, contextlib\nfrom collections import Counter,defaultdict\nfrom statistics import mean,median\nfrom pathlib import Path\nsys.path.insert(0,'../multiday-1659')\nwith contextlib.redirect_stdout(io.StringIO()):\n import compare as A\ndef validate(p,h):\n assert hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()==h,p\n return zipfile.ZipFile(p)\nZ=validate('../finance-audit-2135/16614474159.zip','fd4efab06b412088dc4010bc91674d2315cd48091104c121265e6fdb396b25be')\nO=validate('../hanatour-1407/16652973229.zip','ded59a5219e754e0c36abdbf7bb3d861cc6fdead55dcca4260e7e43b8687d6ee')\nW=validate('../disclosures-1557/later.zip','506c2f348ec4c723072c952b7a8e1a5a732189889a12e264f28fd5052eacd550')\nfrom c3_nextgen_engine import NG_EXCLUDED_TERMS\np=json.loads(Z.read('analysis/public_statement_evidence.json'))\nq=json.loads(W.read('WORK_20261211_results.json'))\nassert p['asof']==q['contract']['asof']=='20261211'\nassert p['trade_approved'] is False and q['contract']['trade_approved'] is False\nworker={r['code']:r for r in q['rows']}\norig={r['code']:r for r in json.loads(O.read('20261211/daily_decision.json'))['candidate_disposition']}\ngpath=Path('../growth-1208/final.json')\ng=json.loads(gpath.read_text())\nassert g['asof']=='20261207' and g['source']=='NATIVE_KRX_AND_ARCHIVED_OPENDART'\nold={r['code']:r for r in g['rows']}\nissuers={r['code']:r for r in p['original_statements']}\ndef intv(row,k):\n s=row[k].replace(',','')\n return int(s) if s.lstrip('-').isdigit() else 0\ndef quart(r,d):\n s=(r or {}).get('interim')\n if not s:return None\n I=s['identity']; rec=I['receipt']; P=s['payload']; par=I['params']\n if P['status']!='000' or not re.fullmatch(r'\\d{14}',rec) or rec[:8]>=d or par['bsns_year']!='2026' or par['reprt_code']!='11014' or par['fs_div'] not in ('CFS','OFS'):return None\n assert s['sha256']==hashlib.sha256(json.dumps(P,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()\n good=[t for t in P['list'] if t['rcept_no']==rec and t['corp_code']==par['corp_code'] and t['sj_div'] in ('IS','CIS') and t['currency']=='KRW']\n def amt(ids):\n  for idset in ids:\n   tuples={(v.get('thstrm_amount'),v.get('frmtrm_q_amount')) for v in good if v['account_id'] in idset}\n   if len(tuples)==1:\n    try:return tuple(int(n.replace(',','')) for n in next(iter(tuples)))\n    except(AttributeError,ValueError):return None\n   if len(tuples)>1:return None\n v=amt([{'ifrs-full_Revenue','ifrs_Revenue'},{'ifrs-full_RevenueFromContractsWithCustomers','ifrs_RevenueFromContractsWithCustomers'}])\n e=amt([{'dart_OperatingIncomeLoss','ifrs-full_OperatingProfitLoss'}])\n eps=amt([{'ifrs-full_BasicEarningsLossPerShare','ifrs_BasicEarningsLossPerShare'}])\n if not v or not e or min(v)<=0:return None\n return {'receipt':rec,'division':par['fs_div'],'sales_yoy_pct':(v[0]/v[1]-1)*100,\n  'op_yoy_pct':(e[0]/e[1]-1)*100 if e[1]>0 else None,'operating_profit_krw':e[0],\n  'margin_yoy_pp':100*(e[0]/v[0]-e[1]/v[1]),'eps':eps}\ndef growth(c,d):\n if d=='20261207':\n  x=(old.get(c) or {}).get('quarter'); basis='ARCHIVED_DATED_QUARTER' if x else 'MISSING'\n else:\n  x=quart(issuers.get(c),d)\n  basis=(worker.get(c) or {}).get('finance_basis','MISSING') if x else 'MISSING'\n if not x:return {'basis':basis,'positive':None}\n y=x.get('op_yoy_pct')\n return {'basis':basis,'positive':(x['sales_yoy_pct']>0 and y is not None and y>0 and x['operating_profit_krw']>0 and x['margin_yoy_pp']>0),'metric':x}\n@functools.lru_cache(None)\ndef split(m,d):\n labels,raw=A.archive[d,m]; groups=defaultdict(list); v=[]\n for c,r in raw.items():\n  t=intv(r,'ACC_TRDVAL'); s=r['FLUC_RT']\n  if t>0 and s not in ('','-'):\n   v.append((float(s),c,t));groups[labels[c]].append((float(s),c,t))\n v.sort()\n for z in groups.values():z.sort()\n return v,groups,labels,raw,sum(t for _,_,t in v),{n:sum(t for _,_,t in z) for n,z in groups.items()},{n:sum(x>0 for x,_,_ in z) for n,z in groups.items()}\nfrom bisect import bisect_left\ndef omit_median(values,row):\n k=bisect_left(values,row); n=len(values)-1\n i,j=(n-1)//2,n//2\n return (values[i+(i>=k)][0]+values[j+(j>=k)][0])/2\ndef leadership(d,m,c):\n end=A.days.index(d); industry=A.archive[d,m][0][c]; fr=[]\n for dt in A.days[end-19:end+1]:\n  market,groups,labels,raw,T,tt,pos=split(m,dt)\n  if labels.get(c)!=industry:return None\n  r=raw[c]; cv=intv(r,'ACC_TRDVAL'); rv=r['FLUC_RT']; group=groups.get(industry,[])\n  active=cv>0 and rv not in ('','-')\n  N=len(group)-int(active)\n  if N<8:return None\n  if active:\n   item=float(rv),c,cv\n   fr.append(((tt[industry]-cv)/(T-cv),omit_median(group,item)-omit_median(market,item),(pos[industry]-(float(rv)>0))/N,tt[industry]-cv))\n  else:\n   fr.append((tt[industry]/T,median(z[0] for z in group)-median(z[0] for z in market),pos[industry]/N,tt[industry]))\n def criterion(n):\n  now,old=fr[-n:],fr[-2*n:-n]\n  return mean(x[0] for x in now)>mean(x[0] for x in old) and mean(x[1] for x in now)>0 and mean(x[2] for x in now)>=.55 and mean(x[3] for x in now)>mean(x[3] for x in old)\n return criterion(5) and criterion(10)\ndates=('20261207','20261211')\nout={}\nfor d in dates:\n i=A.days.index(d); counters=Counter(); rows=[]; covered=[]; baseline=[]\n for m in ('KOSPI','KOSDAQ'):\n  label,r=A.archive[d,m]\n  d5,d10=A.days[i-5],A.days[i-10]\n  bef=A.archive[d5,m][1]; bef10=A.archive[d10,m][1]\n  def equity(z):return intv(z,'LIST_SHRS')\n  marks={c:(intv(x,'TDD_CLSPRC')/intv(bef[c],'TDD_CLSPRC')-1,intv(bef[c],'TDD_CLSPRC')/intv(bef10[c],'TDD_CLSPRC')-1) for c,x in r.items() if c in bef and c in bef10 and equity(x)==equity(bef[c])==equity(bef10[c]) and all(intv(y,'TDD_CLSPRC')>0 and intv(y,'ACC_TRDVAL')>0 for y in (x,bef[c],bef10[c]))}\n  B,B0=(median(z[k] for z in marks.values()) for k in (0,1))\n  for c,x in r.items():\n   counters['universe']+=1\n   gg=growth(c,d)\n   a=old.get(c) if d=='20261207' else orig.get(c)\n   native=(a or {}).get('price_status' if d=='20261207' else 'price_state')\n   plan=(a or {}).get('entry' if d=='20261207' else 'band')\n   if native in ('ENTRY_READY','NEAR_ENTRY'):\n    baseline.append(dict(code=c,name=x['ISU_NM'],status=native,band=plan,risk=(a or {}).get('risk_pct'),growth=gg))\n   if c not in marks or any(t in x['ISU_NM'] for t in NG_EXCLUDED_TERMS):\n    counters['outside_positive_price_or_name_scope']+=1;continue\n   s=leadership(d,m,c)\n   counters['leading' if s is True else 'not_leading' if s is False else 'sector_unknown']+=1\n   rs,rs0=(marks[c][0]-B)*100,(marks[c][1]-B0)*100\n   if gg['positive'] is not None:\n    covered.append(dict(code=c,name=x['ISU_NM'],sector=label[c],leading=s,growth=gg,rs=rs,rs0=rs0,native=native))\n   if s is not True or not (rs>0 and rs>rs0):continue\n   counters['leading_and_rs_improving']+=1\n   counters['no_growth_data' if gg['positive'] is None else 'growth_positive' if gg['positive'] else 'growth_not_positive']+=1\n   rows.append(dict(code=c,name=x['ISU_NM'],market=m,sector=label[c],growth=gg,rs=rs,rs0=rs0,native=native,has_native_record=a is not None))\n out[d]=dict(count=counters,baseline=baseline,financial_coverage=covered,topdown=rows)\nPath('results.json').write_text(json.dumps(dict(result=out,dec7_report_sha256=hashlib.sha256(gpath.read_bytes()).hexdigest()),ensure_ascii=False,indent=2)+'\\n')\nfor d,v in out.items():\n print(d,v['count'],len(v['financial_coverage']),len(v['baseline']))\n print('TOP DOWN COVERED:')\n for r in v['topdown']:\n  if r['growth']['positive'] is not None:print(r)\n print('FINANCE & SECTOR before RS:')\n for r in v['financial_coverage']:\n  if r['growth']['positive'] and r['leading']:print(r)\n print('BASE:',[(x['code'],x['status'],x['growth']['positive']) for x in v['baseline']])\n",
    "chart_check.py": "\"\"\"Apply existing price gate to the industry/RS slice; missing growth never passes.\"\"\"\nimport json,sys\nfrom collections import Counter\nfrom pathlib import Path\nsys.path.insert(0,'../pullback-1725')\nfrom audit import days,series,bench,sha,bars,comparable,data,num\nfrom c3_nextgen_engine import analyze_symbol\nbase=json.loads(Path('results.json').read_text())['result']\nout={}\nfor d,s in base.items():\n i=days.index(d); counts=Counter(); rows=[]; blocked=[]; reasons=Counter()\n for a in s['topdown']:\n  m='stk' if a['market']=='KOSPI' else 'ksq'\n  c=a['code']\n  q=series(i,m,c)\n  if not q or any(r['volume']<=0 for r in q):\n   counts['price_panel_unverified']+=1;continue\n  analysis=analyze_symbol(q,a['market'],c,a['name'],bench(i,m),sha)\n  p=analysis['representative_plan'] or {}\n  result=dict(scope=analysis['opportunity_scope'],ready=analysis['formal_scope_candidate'] and p.get('state') in ('ENTRY_READY','NEAR_ENTRY'),state=p.get('state'),geometry=p.get('geometry'))\n  if not result['scope']:\n   counts['technical_universe_fail']+=1\n   for k,hit in dict(low_turnover=analysis['metrics']['value20']<1e9,heat=analysis['overheated'],rs20_nonpositive=analysis['metrics']['rs']<=0).items():\n    reasons[k]+=bool(hit)\n   continue\n  if not result['ready']:\n   counts['entry_not_confirmed']+=1\n   blocked.append(dict(code=c,name=a['name'],native=result['state'],reasons=analysis['reasons']))\n   continue\n  g=result['geometry']\n  L,U,S=(g[k] for k in ('entry_low','entry_high','stop'))\n  assert 0<S<L<=U and 20*(U-S)<=U\n  r=dict(a,native_replay=result['state'],lo=L,hi=U,stop=S,next=None,trade_approved=False)\n  if i+1<len(days):\n   dt=days[i+1]; B=bars.get((dt,c)); B0=bars[d,c]; x=data[dt,m].get(c)\n   if x and comparable(B0,B) and B.c-num(x,'CMPPREVDD_PRC')==B0.c:\n    r['next']=dict(day=dt,ohlc=[B.o,B.h,B.l,B.c],points=[k for k,z in zip('OHLC',(B.o,B.h,B.l,B.c)) if L<=z<=U],\n      range_overlap=B.h>=L and B.l<=U,open_above=B.o>U,close_stop=B.c<=S)\n  rows.append(r);counts['technical_ready_or_near']+=1\n out[d]=dict(count=counts,technical_rows=rows,near_misses=blocked,scope_fail_reasons_nonexclusive=reasons)\n print(d,counts,[(r['name'],r['native_replay'],r['growth']['positive'],r['next']) for r in rows])\nPath('chart.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\\n')\n"
  }
}
```
</details>
