# DOTS 48개 성장성 조회 후보의 기존 매수구간 검증

2026-12-11 기준. 2,770개 중 접수번호에 연결된 잠정 응답 110개 중 누적 매출과 영업이익 증가/흑자 조건으로 선별했던 48개 전부를 기존 NEXTGEN 엔진에서 확인했다. 주도 업종부터 자른 기존 부분 검증과 달리 업종 강세를 미리 요구하지 않았다. 기존 31종목과 겹친 1개 제외, 47개 중 제약 4개 제외, 60거래일 가격 연결 미검증 5개, 나머지 38개는 주요 상승 구조와 신규 확정 패턴이 없어 신규 가격 후보 0. 업종 및 실적은 실전 승인 근거가 아니다. 확인되지 않은 가격구간을 생성하지 않았다.

쎄트렉아이는 이 표본의 38개에 포함된다. 신세계I&C는 별도로 원문을 확보한 사례로 이 48개 집합 밖이므로 합산하지 않았다. 앞선 검증 자료는 DOTS 79038ee와 cd07737 참조. 현재 표본은 전체시장 재무 전수조사도 새로운 거래일도 아니다. 기존 31개 분류, 20일 중복 및 손절 정책은 수정하지 않았다. 새 매수 표본이 없으므로 상대적 선행일, 도달·손절률, 후속 성과는 미산출이다.

잠정 공시 ZIP SHA a199decb8e80cd578e8a68c899901e01f18a6cdc98491f37079ffddc664cc852, WORK 기존 KRX Artifact 16614986547, 기준 후보 16728334657의 new.json 사용. 재현 코드는 직전 검증의 고정 원본 로더(pullback-1725/audit.py) 및 sector 조인(multiday-1659/compare.py), market-overlay-1827/replay.json에 의존하며 실제 원본을 포함하지 않는다.

DART 추가 9건(259960, 241690, 118990, 043370, 019540, 286940, 123410, 192080, 012030) HTTP 503, 공식 검증 범위 증가 없음. 다음 공식 원본은 12/15 08:00 KST 이후 WORK 자료만 사용한다. 네 계획과 현대글로비스 참고구간을 그대로 두고 일봉 도달과 실제 체결을 구분한다.

```text
df814b15bcc64bef09c1bd81df3e7ec3309459f86a3cbaac563800d11b292323  screen48.json
{
  "date": "20261211",
  "scope": "PROVISIONAL_FILING_LEADS_ONLY_NOT_PIT",
  "existing_count": 1,
  "outside_count": 47,
  "outside_dispositions": {
    "EXCLUDED_PHARMA_SECTOR": 4,
    "NO_NATIVE_PRICE_ENTRY": 38,
    "UNVERIFIED_60_DAY_INPUT": 5
  },
  "nominated": [],
  "rows": [
    {
      "code": "000100",
      "name": "유한양행",
      "market": "KOSPI",
      "receipt": "20261116001200",
      "existing": false,
      "sector_leading": false,
      "sector": "제약",
      "approved": false,
      "disposition": "EXCLUDED_PHARMA_SECTOR"
    },
    {
      "code": "000250",
      "name": "삼천당제약",
      "market": "KOSDAQ",
      "receipt": "20261113001330",
      "existing": false,
      "sector_leading": false,
      "sector": "제약",
      "approved": false,
      "disposition": "EXCLUDED_PHARMA_SECTOR"
    },
    {
      "code": "000430",
      "name": "대원강업",
      "market": "KOSPI",
      "receipt": "20261116002232",
      "existing": false,
      "sector_leading": false,
      "sector": "운송장비·부품",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "000500",
      "name": "가온전선",
      "market": "KOSPI",
      "receipt": "20261116000241",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "000660",
      "name": "SK하이닉스",
      "market": "KOSPI",
      "receipt": "20261116001715",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "disposition": "UNVERIFIED_60_DAY_INPUT"
    },
    {
      "code": "000850",
      "name": "화천기공",
      "market": "KOSPI",
      "receipt": "20261116001558",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "001440",
      "name": "대한전선",
      "market": "KOSPI",
      "receipt": "20261113000584",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "003160",
      "name": "디아이",
      "market": "KOSPI",
      "receipt": "20261112000240",
      "existing": false,
      "sector_leading": null,
      "sector": "의료·정밀기기",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "006340",
      "name": "대원전선",
      "market": "KOSPI",
      "receipt": "20261109000022",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    },
    {
      "code": "006800",
      "name": "미래에셋증권",
      "market": "KOSPI",
      "receipt": "20261116002051",
      "existing": false,
      "sector_leading": false,
      "sector": "증권",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "007810",
      "name": "코리아써키트",
      "market": "KOSPI",
      "receipt": "20261113000913",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "009070",
      "name": "KCTC",
      "market": "KOSPI",
      "receipt": "20261113001235",
      "existing": false,
      "sector_leading": false,
      "sector": "운송·창고",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "009540",
      "name": "HD한국조선해양",
      "market": "KOSPI",
      "receipt": "20261116000939",
      "existing": false,
      "sector_leading": false,
      "sector": "기타금융",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "010120",
      "name": "LS ELECTRIC",
      "market": "KOSPI",
      "receipt": "20261116002011",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "010130",
      "name": "고려아연",
      "market": "KOSPI",
      "receipt": "20261116000994",
      "existing": false,
      "sector_leading": false,
      "sector": "금속",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    },
    {
      "code": "010140",
      "name": "삼성중공업",
      "market": "KOSPI",
      "receipt": "20261116001822",
      "existing": false,
      "sector_leading": false,
      "sector": "운송장비·부품",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "011780",
      "name": "금호석유화학",
      "market": "KOSPI",
      "receipt": "20261116001188",
      "existing": false,
      "sector_leading": false,
      "sector": "화학",
      "approved": false,
      "disposition": "UNVERIFIED_60_DAY_INPUT"
    },
    {
      "code": "012030",
      "name": "DB",
      "market": "KOSPI",
      "receipt": "20261116001407",
      "existing": false,
      "sector_leading": true,
      "sector": "IT 서비스",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "012450",
      "name": "한화에어로스페이스",
      "market": "KOSPI",
      "receipt": "20261112000647",
      "existing": false,
      "sector_leading": false,
      "sector": "운송장비·부품",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "014680",
      "name": "한솔케미칼",
      "market": "KOSPI",
      "receipt": "20261112000704",
      "existing": false,
      "sector_leading": false,
      "sector": "화학",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "015860",
      "name": "일진홀딩스",
      "market": "KOSPI",
      "receipt": "20261112000454",
      "existing": false,
      "sector_leading": false,
      "sector": "기타금융",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    },
    {
      "code": "016450",
      "name": "한세예스24홀딩스",
      "market": "KOSPI",
      "receipt": "20261116002034",
      "existing": false,
      "sector_leading": false,
      "sector": "섬유·의류",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "028670",
      "name": "팬오션",
      "market": "KOSPI",
      "receipt": "20261111000213",
      "existing": false,
      "sector_leading": false,
      "sector": "운송·창고",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "033500",
      "name": "동성화인텍",
      "market": "KOSDAQ",
      "receipt": "20261113000999",
      "existing": false,
      "sector_leading": false,
      "sector": "화학",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "033790",
      "name": "피노",
      "market": "KOSDAQ",
      "receipt": "20261113001309",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "disposition": "UNVERIFIED_60_DAY_INPUT"
    },
    {
      "code": "034020",
      "name": "두산에너빌리티",
      "market": "KOSPI",
      "receipt": "20261113000856",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "035720",
      "name": "카카오",
      "market": "KOSPI",
      "receipt": "20261113001344",
      "existing": false,
      "sector_leading": true,
      "sector": "IT 서비스",
      "approved": false,
      "disposition": "UNVERIFIED_60_DAY_INPUT"
    },
    {
      "code": "036830",
      "name": "솔브레인홀딩스",
      "market": "KOSDAQ",
      "receipt": "20261116001688",
      "existing": false,
      "sector_leading": false,
      "sector": "일반서비스",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "039030",
      "name": "이오테크닉스",
      "market": "KOSDAQ",
      "receipt": "20261113000455",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "042370",
      "name": "비츠로테크",
      "market": "KOSDAQ",
      "receipt": "20261116000800",
      "existing": false,
      "sector_leading": false,
      "sector": "금융",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "042660",
      "name": "한화오션",
      "market": "KOSPI",
      "receipt": "20261111000263",
      "existing": false,
      "sector_leading": false,
      "sector": "운송장비·부품",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "047810",
      "name": "한국항공우주",
      "market": "KOSPI",
      "receipt": "20261113001396",
      "existing": false,
      "sector_leading": false,
      "sector": "운송장비·부품",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "052690",
      "name": "한전기술",
      "market": "KOSPI",
      "receipt": "20261116000524",
      "existing": false,
      "sector_leading": false,
      "sector": "일반서비스",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "062040",
      "name": "산일전기",
      "market": "KOSPI",
      "receipt": "20261116001322",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "064850",
      "name": "에프앤가이드",
      "market": "KOSDAQ",
      "receipt": "20261110000116",
      "existing": false,
      "sector_leading": false,
      "sector": "IT 서비스",
      "approved": false,
      "disposition": "UNVERIFIED_60_DAY_INPUT"
    },
    {
      "code": "067080",
      "name": "대화제약",
      "market": "KOSDAQ",
      "receipt": "20261116001131",
      "existing": false,
      "sector_leading": false,
      "sector": "제약",
      "approved": false,
      "disposition": "EXCLUDED_PHARMA_SECTOR"
    },
    {
      "code": "068270",
      "name": "셀트리온",
      "market": "KOSPI",
      "receipt": "20261116001228",
      "existing": false,
      "sector_leading": false,
      "sector": "제약",
      "approved": false,
      "disposition": "EXCLUDED_PHARMA_SECTOR"
    },
    {
      "code": "071970",
      "name": "HD현대마린엔진",
      "market": "KOSPI",
      "receipt": "20261116001343",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "074600",
      "name": "원익QnC",
      "market": "KOSDAQ",
      "receipt": "20261116000665",
      "existing": false,
      "sector_leading": false,
      "sector": "비금속",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "078600",
      "name": "대주전자재료",
      "market": "KOSDAQ",
      "receipt": "20261116000711",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    },
    {
      "code": "081580",
      "name": "성우전자",
      "market": "KOSDAQ",
      "receipt": "20261116001251",
      "existing": false,
      "sector_leading": false,
      "sector": "전기·전자",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "082740",
      "name": "한화엔진",
      "market": "KOSPI",
      "receipt": "20261113000737",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "083450",
      "name": "GST",
      "market": "KOSDAQ",
      "receipt": "20261116000284",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "083650",
      "name": "비에이치아이",
      "market": "KOSDAQ",
      "receipt": "20261113000182",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    },
    {
      "code": "084370",
      "name": "유진테크",
      "market": "KOSDAQ",
      "receipt": "20261113001222",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": false
    },
    {
      "code": "086280",
      "name": "현대글로비스",
      "market": "KOSPI",
      "receipt": "20261116000562",
      "existing": true,
      "sector_leading": false,
      "sector": "운송·창고",
      "approved": false,
      "price_state": "PASS_GEOMETRY",
      "risk": 0.04205607476635514,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "NO_CONFIRMED_R1",
        "RECOVERY_PENDING"
      ],
      "heat": false
    },
    {
      "code": "089030",
      "name": "테크윙",
      "market": "KOSDAQ",
      "receipt": "20261116000236",
      "existing": false,
      "sector_leading": false,
      "sector": "기계·장비",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    },
    {
      "code": "099320",
      "name": "쎄트렉아이",
      "market": "KOSDAQ",
      "receipt": "20261113000821",
      "existing": false,
      "sector_leading": true,
      "sector": "운송장비·부품",
      "approved": false,
      "price_state": null,
      "risk": null,
      "disposition": "NO_NATIVE_PRICE_ENTRY",
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "heat": true
    }
  ]
}

--- REPRODUCER ---
"""Research-only join; provisional finances never qualify a trade."""
from pathlib import Path
import collections,contextlib,csv,hashlib,importlib.util,io,json,sys,zipfile
spec=importlib.util.spec_from_file_location('price_inputs','../pullback-1725/audit.py')
n=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(n)
sys.path.insert(0,'../multiday-1659')
with contextlib.redirect_stdout(io.StringIO()): import compare as sector
from c3_nextgen_engine import analyze_symbol
path=Path('../incident-1210/evidence-1155/opendart-v92.zip')
assert hashlib.sha256(path.read_bytes()).hexdigest()=='a199decb8e80cd578e8a68c899901e01f18a6cdc98491f37079ffddc664cc852'
date='20261211'
baseline=json.loads(Path('../market-overlay-1827/replay.json').read_text())
assert baseline['contract']['asof']==date
existing={r['code'] for r in baseline['rows']}
assert len(existing)==31
with zipfile.ZipFile(path) as z: rows=list(csv.DictReader(z.read('v91_financial_pit_provisional.csv').decode('utf-8-sig').splitlines()))
eligible=[r for r in rows if r['report_year']=='2026' and r['report_code']=='11014' and r['available_date']<='2026-12-11' and r['fs_div']=='CFS' and float(r['revenue_yoy_pct'] or '0')>0 and float(r['op_profit_yoy_pct'] or '0')>0 and int(r['op_profit_amount_krw'])>0]
assert len(eligible)==len({r['ticker'] for r in eligible})==48
j=n.days.index(date); out=[]
for r in eligible:
 c=r['ticker']; m=next((k for k in ('stk','ksq') if c in n.data[date,k]),None)
 if m is None:
  out.append(dict(code=c,disposition='NOT_IN_UNIVERSE')); continue
 name=n.data[date,m][c]['ISU_NM']
 exchange='KOSPI' if m=='stk' else 'KOSDAQ'
 s=n.series(j,m,c)
 row=dict(code=c,name=name,market=exchange,receipt=r['receipt_no'],existing=c in existing,sector_leading=sector.sector(date,exchange,c),sector=sector.archive[date,exchange][0][c],approved=False)
 if "제약" in row["sector"] or "바이오" in row["sector"]:
  out.append(dict(row,disposition="EXCLUDED_PHARMA_SECTOR"));continue
 if not s or min(x['volume'] for x in s)<=0:
  out.append(dict(row,disposition='UNVERIFIED_60_DAY_INPUT'))
  continue
 x=analyze_symbol(s,exchange,c,name,n.bench(j,m),n.sha); plan=x['representative_plan'] or {}
 risk=(plan.get('geometry') or {}).get('risk')
 price_ready=x['formal_scope_candidate'] and plan.get('state') in ('ENTRY_READY','NEAR_ENTRY')
 out.append(dict(row,price_state=plan.get('state'),risk=risk,disposition='NATIVE_PRICE_CANDIDATE' if price_ready else 'NO_NATIVE_PRICE_ENTRY',reasons=x['reasons'],heat=x['overheated']))
outside=[r for r in out if r.get('existing') is False]
result=dict(date=date,scope='PROVISIONAL_FILING_LEADS_ONLY_NOT_PIT',existing_count=len(out)-len(outside),outside_count=len(outside),outside_dispositions=dict(collections.Counter(r['disposition'] for r in outside)),nominated=[r for r in outside if r['disposition']=='NATIVE_PRICE_CANDIDATE'],rows=out)
Path('screen48.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print({k:v for k,v in result.items() if k!='rows'})
```
