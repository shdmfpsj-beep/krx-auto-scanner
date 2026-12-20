from datetime import datetime
from zoneinfo import ZoneInfo
LABELS={
'MISSING_DUPLICATE_SCOPE_VERIFIED':'20거래일 중복 이력 미확인',
'MISSING_REGULAR_SESSION_CERTIFIED':'정규장 자료 미인증',
'EXPIRED_SIGNAL':'매수 유효기간 종료',
'OBSERVATION_ONLY_IN_ARCHIVE':'관찰 전용',
'NO_CONFIRMED_ENTRY_BAND':'매수구간 미확정',
'OVERHEAT_OR_UNVERIFIED':'과열 또는 과열 여부 미확인',
'UNVERIFIED_OR_INACTIVE_ORIGINAL_STRUCTURE':'기존 가격 구조 미확인 또는 비활성',
'INVALID_GEOMETRY':'매수·손절 가격 구조 부적합',
'STOP_RISK_ABOVE_5PCT':'손절 위험 5% 초과',
'DUPLICATE_WITHIN_20_SESSIONS':'20거래일 이내 중복',
'PHARMA_BIO_OR_SCREEN_UNVERIFIED':'제약·바이오 또는 제외 여부 미확인',
'PHARMA_BIO_OFFICIAL_PRODUCT':'제약·바이오 제품 확인',
'OFFICIAL_KRX_RESTRICTION':'거래소 제한 종목',
'EXISTING_CORE_RISK_VETO':'기존 핵심 위험 기준 해당',
'INCONSISTENT_EVIDENCE':'근거 자료 불일치',
'CAPITAL_REVIEW':'자본 검토 필요',
'ABOVE_BAND':'매수구간 상회','BELOW_BAND':'매수구간 하회'}
def explain(row):
    return ' · '.join(LABELS.get(k,'추가 확인 ('+k+')') for k in dict.fromkeys(row.get('native_reasons',[])+row.get('reasons',[]))) or '세부 근거 미기재'
def validity(row,d):
    t=datetime.fromisoformat(d['expiry']).astimezone(ZoneInfo('Asia/Seoul'))
    return t.strftime('%Y-%m-%d %H:%M KST')+(' (만료)' if datetime.now(t.tzinfo)>=t else ' (연구용)' if row.get('entry_valid_until') else ' (매수구간 미승인)')

LABELS.update({
'HALT_UNVERIFIED':'거래정지 여부 미확인',
'MANAGEMENT_UNVERIFIED':'관리종목 여부 미확인',
'LIQUIDATION_UNVERIFIED':'청산 여부 미확인',
'DELISTED_UNVERIFIED':'상장폐지 여부 미확인',
'DELISTING_RISK_UNVERIFIED':'상장폐지 위험 미확인',
'AUDIT_OPINION_UNVERIFIED':'감사의견 미확인',
'GOING_CONCERN_UNVERIFIED':'계속기업 관련 사항 미확인',
'CAPITAL_IMPAIRMENT_UNVERIFIED':'자본잠식 여부 미확인',
'INSOLVENCY_UNVERIFIED':'지급불능 여부 미확인',
'RIGHTS_UNVERIFIED':'권리변동 미확인',
'TOO_FAR_ABOVE_BAND':'매수구간 상단과 이격 과다 · 추격 금지'})

LABELS.update({
'STOP_STRUCTURE_INVALID':'구조손절 기준 미충족',
'PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER':'신호 이후 기존 매매 근거 무효',
'SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER':'신호 이후 지지구간 아래에서 마감',
'RECOVERY_PENDING':'회복 확인 대기',
'NO_FRESH_CONFIRMED_PATTERN':'신규 패턴 미확정',
'RESISTANCE_AT_OR_BELOW_ENTRY':'진입가 이하에 저항 존재',
'TOO_FAR_ABOVE':'진입구간 이격 과다',
'NO_CONFIRMED_R1':'첫 저항선 미확정'})

LABELS.update(MAJOR_UP_STRUCTURE_NOT_CONFIRMED='주요 상승 구조 미확정',MAJOR_UP_STRUCTURE_INVALIDATED='주요 상승 구조 이탈')

def geometry(growth):
    g=growth.get('reference_geometry')
    if not g: return '참고 구간 미확정'
    def price(field):
        v=g.get(field)
        return f'{v:,}원' if isinstance(v,(int,float)) else '미확인'
    return (f"구간 {price('low')}~{price('high')} · 구조손절 {price('stop')} · "
            f"R1 {price('r1')} · R2 {price('r2')}")

LABELS.update(P5_INITIAL_PHASE_ENDED_AFTER_OBSERVED_PULLBACK='눌림목 이후 P5 초기 구간 종료',EMPTY_EXECUTABLE_INTERSECTION='동시에 충족하는 진입구간 없음',SUPPORT_EVIDENCE_OUTSIDE_CONFIRMED_WINDOW='확인 기간 밖의 지지 근거')
SUPPORT={'NO_ZONE':'전일 활성 지지구간 없음','NO_TEST':'전일 지지구간 미접촉','RECOVERY':'접촉 후 회복 조건 충족','UNRESOLVED':'접촉 후 회복 미확인','CLOSE_BELOW':'지지구간 하단 아래 마감','GAP_BELOW':'지지구간 아래 갭 하락','MIXED':'구간별 결과 혼재'}
