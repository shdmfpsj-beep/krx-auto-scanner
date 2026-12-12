# DOTS 독립 검증: TOP 차단·주도 섹터·매수 품질 (12월 11일)

결론: **TOP 0은 시장 기회 부재로 해석할 수 없다.** 31건 중 가격 적격은 5건(READY 1, 근접 4), 정책 중복 1건을 빼면 4건이 공통/개별 공식 증빙을 기다린다. 나머지 26건은 가격대 미형성 24·상단 거리 초과 2. 최종 REVIEW 26, WATCH 2, 제외 3, TOP 0, HOLD. 연구 비교 1/2회, 실전 적격 검증 0회. 기준일까지 수익률이나 이후 성과는 계산하지 않았다.

## 사용 자료와 재현
- [WORK 9260d2f](https://github.com/shdmfpsj-beep/krx-auto-scanner/commit/9260d2feea5bbb943a381cac306d82a34dac34fd), [구현 1e2546b 실제 실행](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48976099691), [결과 16617965920](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48976099691/artifacts/16617965920), [원본 16614986547](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/48969931306/artifacts/16614986547).
- audit_ultimate_selection_blockers.py RAW.zip RESULT.zip: 두 ZIP, 120개 원본 해시·날짜, 코드·종가, 결과·전달 증빙의 원본 집합 해시 대조. 2,770개 원본 집합 SHA-256 72d7a4abb84555e7d92db7a4edca86f3237d7e16f29933ebc7f3e689f5c63b15. 해시 변조 부정 테스트 차단.
- audit_work_gate_wiring.py ARCHIVE.py SESSIONS.py WORKFLOW.yml: ARCHIVE는 d61f0912 scripts/c3_source_archive.py, 나머지는 9260d2f research/premarket/work_krx_sessions.py 와 .github/workflows/work_krx_incremental_validation.yml. 무발송 진단만 수행하며 조건·승인값 수정 없음.

## TOP 체인
| 키 | 만든 곳 · 확인된 실패 원인 | 최소 조치 |
|---|---|---|
| regular_session_certified | WORK load_panel이 native validate_payloads의 검증 객체 전체 일치를 요구. 해당 생성 함수는 regular_session_price_certified를 리터럴 False로 반환 | 가격 원본 검증과 별도 정규장 증빙을 분리. 공식 규정 및 정확 일자·양 시장·컷오프·원본 해시로 확인된 패킷에만 의존. 파일 내부 False 덮어쓰기 금지 |
| corporate_actions_certified | 같은 생성 함수에서 항상 False | 버전 있는 권리 발생·해제·기준가격을 대조. 공통 조회 범위가 완전한 경우와 특정 종목에 영향이 미확인인 경우를 분리하고 WORK 검증 결과로만 판정 |
| duplicate_scope_verified | WORK history가 운영 스냅샷에서 직전 20거래일 영수증·원장 해시와 차단 목록 생성. 별도 --risk의 attested와 일치해야 함. 현 workflow 인자 없음 | 해당 읽기 전용 스냅샷을 신뢰 경계에서 재사용해 독립 범위·해시 일치 확인. 중복 조건을 낮추지 않음 |
| core_pass | WORK classify가 원본·날짜·가격계획 해시에 맞는 위험 패킷, 5개 핵심 위험 상태, 거래 제한·정정 확인으로 계산. 실제 0/31. 이전 core_handoff 도구는 12/10 고정이며 이 날짜 입력을 대체하지 못함 | 공식 근거부터 수집해 하나의 증빙 패킷을 만든 뒤 연구 실행에 전달. 상폐 근거를 분류와 미리보기에서 중복 요청하지 말고 같은 근거를 재검증 |
| duplicate_clear_20d | 공통 20거래일 범위 검증 및 종목별 미중복에서 유도. 실제 0/31, 실차단 2 | 공통 이력 입력을 수정. 미리보기 재확인은 방어 검사로 유지 |
| evidence | WORK 세션이 각 종목 halt/management/delisting/rights 네 범주의 독립 핀과 공식 출처·문서 해시로 검증. 현재 실행에 --listing, --risk, --market-pins, --sector 모두 없는 것을 세 호출에서 확인 | 수집과 검증에 같은 표준 입력을 사용. 실제 출력 코드는 core_pass/duplicate_clear_20d/evidence 세 키를 직렬화한다. 이번 문제는 이제 필드 누락이 아니라 입력 없음. 연구용 승인 차단은 정상 |

P1: 정규장/권리 두 항목에 따라 이 경로에서는 원본 숫자가 있어도 market_verified가 참이 될 수 없다. P0 안전 경계: WORK 미리보기는 수동 승인·같은 원본·가격계획·당일 중복·증빙·PNG를 다시 요구한다. 네 시장 위험 필드를 참으로 만드는 근거 공급 없이 실제 연구 출력으로 승인 연결을 시험하지 않는다. 연구 TOP과 실전 승인 사이 권한 경계를 그대로 둔다.

## 공식 위험 확인 최소 경로
- **정규장:** [KRX 전종목 시세](https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015)는 과거 조회일 OHLC를 정규장으로 설명한다. 보관 OpenAPI 필드가 동일 의미인지 확인하는 근거 또는 과거일 전종목 시세 대조가 별도로 필요하다. 종가가 양수라는 이유로 인증하지 않는다. 조건부 기본 비용은 시장별 1회 수준 + 페이지·대조이며 실제 접근·가격 일치는 미검증.
- **정지·관리·상폐·권리:** [KRX 정지 이력](https://data.krx.co.kr/contents/MDC/STAT/issue/MDCSTAT213.jsp), [관리 현황](https://data.krx.co.kr/contents/MDC/STAT/issue/MDCSTAT214.jsp), [관리 이력](https://data.krx.co.kr/contents/MDC/STAT/issue/MDCSTAT215.jsp), [KIND 상세공시](https://kind.krx.co.kr/disclosure/details.do?method=searchDetailsMain). 신규일은 공식 일괄 목록의 범위·페이지·해시를 1회 보존하고 예외 종목만 상세 확인. 과거는 유효일과 해제·취소를 함께 확인. 현재 목록이나 API 오류/빈 결과로 과거 정상 추정 금지. 공개 화면이 있어도 배치 무료 사용 및 실제 요청 횟수는 입력 경로 검증 전 확정하지 않음.
- **회생·부도·감사·계속기업·잠식:** [OpenDART 주요사항](https://opendart.fss.or.kr/guide/main.do?apiGrpCd=DS005), [감사의견](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS002&apiId=2020009), [공시검색](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019001). 공식 목록과 보관 감사·정기보고서를 재사용하고 부족한 후보만 접수번호로 원문 대조. 인증키·페이지 및 요청 제한이 있는 공개 서비스. 전체 주석 전수 재조회 불필요. 자본잠식은 적용 기준과 자본금·해당 자본근거가 필요하며 단순 연결 수치로 확정하지 않음. 과거 사후 점검은 시점·정정 증빙이 없는 경우 보류.

## 주도 섹터
- 원본 KOSPI 934개는 SECT_TP_NM 공란, KOSDAQ 1,836개는 우량기업부·벤처기업부 등을 담은 소속부. 31개 전부 섹터 점수와 동종 분류 미확인. [KRX Data Marketplace 업종분류](https://data.krx.co.kr/)의 날짜별 공식 로스터를 한 날짜·양 시장부터 시험. 오늘의 KIND 업종은 과거 시장 구성 전체를 증명하지 않음. 대한조선은 [KIND 상장심사](https://kind.krx.co.kr/listinvstg/pubofrprogcomdetail.do?bzProcsNo=20250109000190&method=searchProgComDetailMain)에서 업종과 주요 제품 모두 선박 및 보트 건조업으로, 보관 재무 모델 AUTO_PARTS는 대체 분류가 될 수 없음.
- swing_growth_sector.py 재사용: 5/10/20 거래일 시장 대비 업종 중앙값, 동일 기간 거래대금 점유율 및 직전 동일 길이 변화, 상승 폭 확산, 본 종목 제외 동종 중앙값. 20일 직전 구간까지 비교에는 40거래일의 당시 구성 이력 또는 효력일 이력이 필요. 기업의 공식 업종·주요 제품·정기보고서 주요 사업이 일치하면 사업 연결의 첫 단계로 인정하되, 수혜 규모와 사업 이익은 미확인 별도. 기업 RS/거래대금은 20/25에만 득점으로 두고 섹터 15는 본 종목을 제외한 동종 확산과 공식 실제 사업 연결로만 별도 검토. 유효 표본 전에는 15점 가중치를 바꾸지 않고 미산출.
- 기존 60거래일로 업종 미사용 시장 참고치를 실제 계산: 동일 시장 상장·유효 거래·변화 없는 상장주식수 필터에서 5/10/20 비교 2,596/2,548/2,468개(권리 미확정, 공식 지수 아님). 거래대금은 매매 활동이며 순유입이 아님. 표본 결과는 코드 출력으로 재현 가능.

## 네 종목의 당시 진입 품질
- 노머스: 유일한 구간 내 가격, R1 손익비 2.22. 시장 비교군 대비 5/10일 -3.09/-8.51%p, 같은 창의 평균 거래대금도 직전 창 대비 -59.81/-65.52%. 구간 접근은 좋으나 추세 지속과 실제 체결은 미확인.
- 대한조선: 5일 시장 대비 +2.11%p, 10일 -2.47%p, 10주선 2주 -3.86%. 실적과 단기 반등은 보이지만 상단 초과 및 R1 여력 6.69%, 장기 전환 미확인.
- 현대위아: 5/10일 평균 거래대금 +108.05/+105.34%. R1 손익비 0.48, 여력 2.37%, 상단 초과. 거래대금 증가로 좁은 가격 여유를 상쇄했다고 볼 근거 없음.
- 하나투어: 5/10일 시장 대비 -1.49/-8.54%p, 거래대금 -51.80/-80.34%, 구간 상단 초과, 사용 가능 주봉 5개. R2 2.10배만으로 진입 품질 개선을 주장할 수 없음.
- 손절 위험 한도 5%, 추격 금지, 2배 일괄 필터 없음 유지. 35점 안에서 가까운 검증 저항의 여유·추세 구조를 다음 실제 거래일에 비교하고, 그전에는 신규 가감점 없이 진단만 유지.

## 재무 시점
31개 모두 실제 순위 재무점수 없음. 기존 공개 실적을 다음 날 처음 내려받은 합성 건은 현 코드에서 참고용. 반대로 순위 증빙 검사만 분리한 합성 입력에서 기준일 장 마감 이후라고 기재한 메타데이터가 통과했다. 원본 헬퍼가 기준일 당일 접수 실적을 별도로 막으므로 12/11 실제 미래 정보 사용을 관찰한 것은 아니다. 개선 시 수집일을 소급하지 말고, 기준일 15:30 KST 이전 공개된 원문 해시·권위 있는 시각·정정 이력을 묶은 별도 재구성 경로만 허용. 권위 있는 시각이 없고 같은 날 정정 가능하면 미확인. 점수 시점은 사용자가 정한 장마감 기준과 구분된 별도 장전 스냅샷에서만 따로 적용.

다음: 증빙이 공급된 실행에서 실제 4건의 차단 전후를 확인한다. 두 번째 거래일에서 매수구간 도달, 미도달 PASS, 순서 미확인과 실제 체결을 구분한다. 5·10거래일 성과는 경과 후 보고한다. main·WORK·전송·원장·예약은 변경하지 않는다.
