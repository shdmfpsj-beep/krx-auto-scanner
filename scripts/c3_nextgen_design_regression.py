"""Run the 70 NG-DESIGN-1.0 cases against the deployed calculation module."""
from pathlib import Path
from math import sin, pi
from statistics import mean
import json, hashlib
from c3_nextgen_logic import *

import argparse
_parser=argparse.ArgumentParser()
_parser.add_argument('--out',type=Path,required=True)
OUT=_parser.parse_args().out.resolve()
OUT.mkdir(parents=True,exist_ok=True)
results=[]


def check(case_id,name,scope,actual,expected,predicate=None):
    try:
        value=actual()
        ok=predicate(value) if predicate else value==expected
        error=None
    except Exception as exc:
        value=None;ok=False;error=f'{type(exc).__name__}: {exc}'
    results.append(dict(id=case_id,name=name,scope=scope,status='PASS' if ok else 'FAIL',
                        expected=expected,actual=value,error=error))


def raised(fn):
    try:fn()
    except ValueError as e:return str(e)
    return 'NO_ERROR'


normal=[Bar(98,111,97,110),Bar(110,110,103,104),Bar(104,105,100,102),
        Bar(102,107,101,106),Bar(106,110,105,109),Bar(109,114,108,113)]
def pb_trace(verified=True,bars=None):
    model=PullbackModel(90,95,5,(100,103),verified)
    return [model.step(b) for b in (normal if bars is None else bars)]

check('L01','정상 첫 눌림목과 회복','사건 상태 및 가상 OHLCV',lambda:pb_trace(),
      'IMPULSE→SUPPORT_TEST→RECOVERY→CONTINUATION, count=1',
      lambda x:x[0]['state']=='IMPULSE' and x[1]['state']=='SUPPORT_TEST' and x[4]['state']=='RECOVERY' and x[-1]['state']=='CONTINUATION' and x[-1]['observed_count']==1)
check('L02','보호저점 아래 종가','구조 이탈 우선순위',lambda:pb_trace(bars=normal[:3]+[Bar(102,103,93,94)])[-1],
      'INVALIDATED',lambda x:x['state']=='INVALIDATED')
check('L03','한 번 회복 후 재시험은 같은 조정','카운터',lambda:pb_trace(bars=normal[:5]+[Bar(109,109,100,102)])[-1],
      'count=1',lambda x:x['observed_count']==1 and x['state']=='SUPPORT_TEST')
check('L04','추세 연장 뒤 두 번째 조정','별도 유효 패턴을 일괄 탈락시키지 않음',lambda:pb_trace(bars=normal+[Bar(113,114,101,106)])[-1],
      'count=2, first_verified=false',lambda x:x['observed_count']==2 and not x['first_verified'] and x['state']!='INVALIDATED')
check('L05','관측창 이전 추세 시작','왼쪽 관측 누락',lambda:pb_trace(False)[4],
      'RECOVERY but first_verified=false',lambda x:x['state']=='RECOVERY' and not x['first_verified'] and x['origin']=='LEFT_CENSORED')
check('L06','관측된 구조 종료 없는 초기화 차단','카운터 초기화',lambda:raised(lambda:PullbackModel(90,95,5,(100,103)).reset_epoch(False)),
      'RESET_WITHOUT_OBSERVED_STRUCTURE_END')
check('L07','장기 미회복 조정','타임아웃',lambda:pb_trace(bars=normal[:3]+[Bar(102,104,100,102)]*12)[-1],
      'LATE_STAGE without count reset',lambda x:x['state']=='LATE_STAGE' and x['observed_count']==1)

peaks=[100,102,105,110,106,103,101]
pivot_bars=[Bar(x-1,x,x-2,x-1) for x in peaks]
check('L08','확정되지 않은 주 구조 피봇 제외','3좌·3우',lambda:confirmed_pivots(pivot_bars[:6],3,3),[])
check('L09','주 구조 피봇 확정 시각','실제 인지일',lambda:confirmed_pivots(pivot_bars,3,3)[0],
      'H at k=3 known=6',lambda x:x['kind']=='H' and x['center']==3 and x['known']==6)
check('L10','내부 피봇과 주 구조 피봇 지연 구분','2/2와3/3',lambda:confirmed_pivots(pivot_bars[:6],2,2)[0]['known'],5)
tie_bars=[Bar(x-1,x,x-2,x-1) for x in [100,102,105,110,110,103,101]]
check('L11','피봇 고가 동률','엄격 부등호',lambda:confirmed_pivots(tie_bars,3,3),[])
future=pivot_bars+[Bar(190,201,189,200)]
check('L12','미래 봉 추가가 과거 피봇 확정을 변경하지 않음','과거 이벤트 불변',lambda:[p for p in confirmed_pivots(future,3,3) if p['known']<=6],confirmed_pivots(pivot_bars,3,3))
sequence=[Bar(100+i*.2,102+i*.2+3*sin(i*pi/5),98+i*.2+3*sin(i*pi/5),100+i*.2+3*sin(i*pi/5)) for i in range(60)]
# Use a valid envelope around each synthetic close.
sequence=[Bar(b.c-.3,b.c+1,b.c-1,b.c) for b in sequence]
check('L13','전체 입력과 접두 입력의 같은 시점 결과 동일','주 구조 미래 참조 검사',
      lambda:all(structure_trace(sequence[:t+1])[-1]==structure_trace(sequence)[t] for t in range(8,60)),True)

imp=[Bar(99,102,98,101,v) for v in [100,110,90]]
pull=[Bar(101,102,100,101,v) for v in [30,40,35]]
rec=Bar(101,104,100,103,50)
check('L14','저거래량 정상 조정 유지','단계별 거래량',lambda:volume_phase(imp,pull,rec)['dry_pullback'],True)
check('L15','낮은 당일 RVOL과 회복 참여는 공존','전역RVOL을 패턴으로 오해하지 않음',lambda:volume_phase(imp,pull,rec,[Bar(100,101,99,100,200)]*20),
      'RVOL=.25, recovery expansion true',lambda x:x['rvol']==.25 and x['recovery_expansion'] and not x['actual_institutional_flow_observed'])
check('L16','거래량이 커도 구조 붕괴는 무효','거래량과 방향 분리',lambda:pb_trace(bars=normal[:3]+[Bar(102,103,90,94,5000000)])[-1]['state'],'INVALIDATED')
check('L17','단계 표본 부족은 미확인','결측 처리',lambda:volume_phase(imp,pull[:1],rec)['pullback_volume_ratio'],None)

compressed=[Bar(100,102,98,100)]*6+[Bar(100,100.5,99.5,100)]*5
box=compression_box(compressed,10)
check('L18','압축 그 자체는 상승 방향 없음','확정 및 방향',lambda:compression_direction(box,compressed[-1],10),'NO_CONFIRMED_DIRECTION')
check('L19','압축 상단 위 다음 봉 종가','상승 확장',lambda:compression_direction(box,Bar(100,101.2,99.8,101),11),'UP')
check('L20','압축 하단 아래 다음 봉 종가','하락 이탈',lambda:compression_direction(box,Bar(100,100.2,98.5,99),11),'DOWN')
check('L21','압축 기준구역 만료','사후 박스 재선정 방지',lambda:compression_direction(box,Bar(100,101.2,99.8,101),16),'EXPIRED')
check('L22','장중 상단 돌파 후 내부 종가','가짜 돌파',lambda:compression_direction(box,Bar(100,102,99.8,100),11),'INSIDE')

zones=[dict(id='major',role='PROTECTED_HL',known=30,low=100,high=102,active=True),
       dict(id='higher',role='RECENT_PIVOT',known=35,low=102,high=103,active=True)]
check('L23','높은 가격보다 구조 역할 우선','지지 선택',lambda:choose_support(zones,40,101,104)['id'],'major')
check('L24','지지 후보가 오늘 새로 확정된 경우','t-1 지식 집합',lambda:choose_support([dict(zones[0],known=40)],40,101,104),None)
check('L25','가격을 이어 붙여 무제한 군집 확대 금지','complete-link',lambda:cluster_pivots([dict(id=str(i),price=x,atr=100,known=20) for i,x in enumerate([1000,1040,1080])],25),
      '2 clusters, no chain merge',lambda x:len(x)==2 and x[0]['members']==2)

base=lambda **kw:entry_geometry(**dict(dict(zlo=10000,zhi=10200,invalidation=10000,ma20=10100,atr=400,close=10050,r1=11000),**kw))
check('L26','정상 매수범위와 구조손절','호가·교집합·위험',lambda:base(),
      '10000..10200, stop=9800, risk=3.9215686%',lambda x:x['valid'] and (x['entry_low'],x['entry_high'],x['stop'])==(10000,10200,9800) and abs(x['risk']-400/10200)<1e-12)
check('L27','5% 초과로 교집합이 없는 경우','손절을 높이지 않음',lambda:base(invalidation=9400),
      'stop=9200 and empty',lambda x:not x['valid'] and x['stop']==9200 and 'EMPTY_EXECUTABLE_INTERSECTION' in x['reasons'])
check('L28','위험 상한 안의 낮은 진입 부분만 채택','진입 상단 축소',lambda:base(zhi=10500,ma20=10500,close=10310,r1=12000),
      '10300..10310, unchanged stop9800',lambda x:x['valid'] and (x['entry_low'],x['entry_high'],x['stop'])==(10300,10310,9800) and x['risk']<=.05)
check('L29','원시 구역 역전','잘못된 경계 교환 금지',lambda:base(zlo=10300,zhi=10200)['reasons'],['INVALID_SUPPORT_ZONE'])
check('L30','호가 반올림 후 빈 구간','두 개의 서로 다른 실행 호가 필요',lambda:base(zlo=10001,zhi=10009,ma20=10000,atr=20,close=10000)['reasons'],['EMPTY_EXECUTABLE_INTERSECTION'])
check('L31','회복 미확인 상태의 범위 접근','회복 대기',lambda:entry_class(10000,10200,10050,trigger=False),'RECOVERY_PENDING')
check('L32','매수범위 미도달','하단 아래를 WATCH5로 올리지 않음',lambda:entry_class(10000,10200,9950),'BELOW_ENTRY_RECOVERY_PENDING')
check('L33','정확히 2% 거리','기존 분류 경계',lambda:entry_class(9700,9800,10000),'NEAR_ENTRY')
check('L34','2% 초과 관찰','기존 분류 경계',lambda:entry_class(9700,9790,10000),'WATCH')
check('L35','정확히 5% 거리','기존 분류 경계',lambda:entry_class(9400,9500,10000),'WATCH')
check('L36','5% 초과 추격 거리','분류 밖',lambda:entry_class(9400,9490,10000),'TOO_FAR_ABOVE')
check('L37','거리 5% 안이어도 ATR 기하 탈락','실패를 WATCH5로 승격하지 않음',lambda:base(atr=200,close=10600),
      'ENTRY_TOO_FAR_FROM_CLOSE',lambda x:not x['valid'] and 'ENTRY_TOO_FAR_FROM_CLOSE' in x['reasons'])
check('L38','손익비 2 미만도 자동 탈락하지 않음','기존 폐지 원칙',lambda:base(r1=10500),
      'valid and RR=.75',lambda x:x['valid'] and abs(x['rr1']-.75)<1e-12)
check('L39','목표가 없는 경우 임의 생성 금지','종목 기하 부적합',lambda:base(r1=None)['reasons'],['NO_CONFIRMED_R1'])
check('L40','최근 저항구역 안의 가격','멀리 있는 다음 저항으로 건너뛰지 않음',
      lambda:nearest_targets([dict(id='a',known=20,active=True,low=10000,high=10300),dict(id='b',known=22,active=True,low=11000,high=11200)],10100,30)['reason'],'AT_RESISTANCE')
check('L41','유효한 첫 저항과 다음 저항','R1·R2',lambda:nearest_targets([dict(id='a',known=20,active=True,low=11000,high=11200),dict(id='b',known=22,active=True,low=12000,high=12200)],10100,30),dict(r1=11000,r2=12000,reason=None))
check('L42','최고가 위 저항 자료 부재','빈 목표',lambda:nearest_targets([],10100,30),dict(r1=None,r2=None,reason='NO_CONFIRMED_RESISTANCE'))
check('L43','손절은 원시 무효화 완충 아래 호가','반올림 제안 차이',lambda:base(invalidation=10005,atr=185),
      'raw_stop9912.5 -> floor9910; old ceil9920',lambda x:x['valid'] and x['raw_stop']==9912.5 and x['stop']==9910 and round_tick(x['raw_stop'],'up')==9920)
check('L44','기존 1.5% 하한 보존','하한을 없애지 않음',lambda:base(zhi=10020,ma20=10010,atr=20,close=10010)['reasons'],['RISK_OUTSIDE_EXISTING_1_5_TO_5'])
check('L45','호가 경계 반올림','2000·5000·20000 경계',lambda:[round_tick(1999.8,'up'),round_tick(4999.8,'up'),round_tick(20001,'down'),previous_tick(20000)],[2000,5000,20000,19990])

avbars=[Bar(100,102,98,100,10,1000),Bar(110,112,108,110,30,3330)]
check('L46','일봉 HLC3 근사와 보고 거래대금 비율 구분','AVWAP',lambda:[anchored_average(avbars,0,0,1),anchored_average(avbars,0,0,1,method='REPORTED_TURNOVER')],[107.5,108.25])
check('L47','앵커 인지 전 사용 금지','AVWAP 시점',lambda:anchored_average(avbars,0,1,0),None)
check('L48','60봉 창 밖 앵커를 창 첫날로 옮기지 않음','AVWAP 이력',lambda:anchored_average(avbars,0,0,1,window_start=1),None)
original={'initial_date':'SYNTHETIC_D0','initial_stop':9800,'initial_entry':[10000,10200],'reason':'FIRST_PULLBACK_LOCAL_DEFENCE','actual_user_price':None}
check('L49','신규 스캔 손절로 최초 계획 덮어쓰기 금지','수동 계획 분리',lambda:attach_scan_reference(original,9300),
      'original9800, scan9300',lambda x:x['original']==original and x['original']['initial_stop']==9800 and x['scan_reference_stop']==9300)
check('L50','손실 회피 하향 변경 제안 차단','최초 계획 보존',lambda:attach_scan_reference(original,9300,9200)['proposed_raise'],None)
check('L51','상향도 제안 값으로만 별도 표시','자동 보유 관리 없음',lambda:attach_scan_reference(original,9900,9900),
      'initial9800; proposed9900',lambda x:x['original']['initial_stop']==9800 and x['proposed_raise']==9900 and not x['original_changed'])
check('L52','59봉 데이터는 정상 CASH가 아님','데이터 조건',lambda:raised(lambda:validate_bars(sequence[:59],True)),'INSUFFICIENT_OR_EXCESS_SOURCE_SESSIONS')
check('L53','0거래량을 채워 넣지 않음','결측·거래정지 미인증',lambda:raised(lambda:validate_bars([Bar(100,101,99,100,0,0)])),'INVALID_OHLCV')
check('L54','공통 오류는 CASH로 둔갑하지 않음','집계',lambda:global_decision(system_error=True),'ERROR')
check('L55','정상 무선정 CASH','집계',lambda:global_decision(),'CASH_NO_ELIGIBLE')
check('L56','개별 기업 오류의 제외 범위','독립 재무 승인',lambda:global_decision(official=1,issuer_errors=1),'TOP5_READY')
check('L57','심사 범위 미완료는 HOLD','독립 승인과 누락 구분',lambda:global_decision(financial_scope_complete=False),'HOLD_FINANCIAL_UNVERIFIED')
check('L58','데이터 실패 시 후속 계산 차단 상태','입력 상태 계약',lambda:global_decision(data_complete=False),'SOURCE_DATA_ERROR')
check('L59','현재 운영 기술점수 식 재계산','기존 식과 보고서 대조',lambda:legacy_score(.03,.10,.02,.04,1.2),69.65)
check('L60','가상 60봉 OHLCV 기본 유효성','입력 예시',lambda:validate_bars(sequence,True),None)

turn_points=[120,112,116,106,111,101,108,104,114,109,118,112,121,108,115,102]
turn_values=[]
for a,b in zip(turn_points,turn_points[1:]):turn_values += [a+(b-a)*j/5 for j in range(5)]
turn_values.append(turn_points[-1])
turn_bars=[Bar(c-.2,c+1,c-1,c) for c in turn_values]
turn_trace=structure_trace(turn_bars)
check('L61','내부 고점만 넘으면 주 하락 구조는 유지','보호 고점과 내부 고점 구별',lambda:turn_trace[38],
      'INTERNAL_HIGH_BREAK and DOWNTREND',lambda x:x['direction']=='DOWNTREND' and 'INTERNAL_HIGH_BREAK' in x['events'])
check('L62','보호 고점 돌파는 아직 전환 후보','CHoCH와 상승 확립 분리',lambda:turn_trace[40],
      'UP_CANDIDATE, no protected low',lambda x:x['direction']=='UP_CANDIDATE' and x['protected_low'] is None)
check('L63','HL과 후속 고점 돌파로 상승 확립','BOS와 보호저점 연결',lambda:turn_trace[49],
      'UPTREND, protected_low108, epoch1',lambda x:x['direction']=='UPTREND' and x['protected_low']==108 and x['epoch']==1)
check('L64','후속 BOS는 주기를 초기화하지 않음','주기와 연장',lambda:turn_trace[59],
      'protected_low111, same epoch1',lambda x:x['protected_low']==111 and x['epoch']==1)
check('L65','보호저점 이탈은 상승 지속 후보 중단','하락 전환 후보',lambda:turn_trace[64],
      'CHOCH_DOWN, DOWN_CANDIDATE',lambda x:'CHOCH_DOWN' in x['events'] and x['direction']=='DOWN_CANDIDATE')
wick=turn_bars[:61]+[Bar(turn_bars[61].o,turn_bars[61].h,107,turn_bars[61].c)]
check('L66','보호저점 아래 꼬리 후 위 종가','장중 침입과 종가 무효 구분',lambda:structure_trace(wick)[-1],
      'UPTREND retained',lambda x:x['direction']=='UPTREND' and 'CHOCH_DOWN' not in x['events'])
check('L67','구조 전체 OHLCV 경로 접두 일치','DOWN→CHoCH→BOS→종료',
      lambda:all(structure_trace(turn_bars[:t+1])[-1]==turn_trace[t] for t in range(8,len(turn_bars))),True)
check('L68','진폭 0 압축비율의 분모 처리','0을 상승 압축 신호로 채우지 않음',
      lambda:compression_box([Bar(100,100,100,100)]*11,10)['status'],'UNAVAILABLE')

def retest_chain():
    # Target was known at20. Break at30, tests31/32, recovery33.
    target=10000; prior_close=9990; breakout_close=10300
    zone=dict(id='BOS:30',role='BOS_RETEST',known=30,low=9900,high=10100,active=True)
    test_bars=[Bar(10050,10110,9980,10080),Bar(10080,10090,9970,10020)]
    recovery=Bar(10020,10200,10000,10150)
    support=choose_support([zone],33,min(b.l for b in test_bars),max(b.h for b in test_bars))
    recovered=recovery.c>max(b.h for b in test_bars) and recovery.c>recovery.o
    invalidation=min(support['low'],min(b.l for b in test_bars))
    geometry=entry_geometry(support['low'],support['high'],invalidation,10100,400,recovery.c,11000)
    return dict(breakout=prior_close<=target<breakout_close,zone_known=zone['known'],recovery_at=33,
                recovered=recovered,invalidation=invalidation,geometry=geometry,
                classification=entry_class(geometry['entry_low'],geometry['entry_high'],recovery.c,geometry['valid'],recovered))
check('L69','돌파→재시험→회복→기하의 합성 연결','P2 가격·정보시점 계약',lambda:retest_chain(),
      'known30 < recovery33, I9900,K9700,L9900,U10140,NEAR_ENTRY',
      lambda x:x['breakout'] and x['recovered'] and x['zone_known']<x['recovery_at'] and x['invalidation']==9900
      and x['geometry']['valid'] and (x['geometry']['stop'],x['geometry']['entry_low'],x['geometry']['entry_high'])==(9700,9900,10140) and x['classification']=='NEAR_ENTRY')
check('L70','정확히5%인 실행 상단','위험 경계',lambda:entry_geometry(9900,10000,9700,10000,400,9950,11000),
      'K9500,U10000,risk5%,valid',lambda x:x['valid'] and x['stop']==9500 and x['entry_high']==10000 and x['risk']==.05)

fixture={'normal_pullback':[asdict(b) for b in normal],'major_pivot':[asdict(b) for b in pivot_bars],
         'compression':[asdict(b) for b in compressed],'prefix_invariance_60':[asdict(b) for b in sequence],
         'major_structure_turns':[asdict(b) for b in turn_bars],
         'note':'정의와 논리만 검토하는 합성 가격. 상태 예시는 가상 가격지수, 기하·호가 예시는 가상 원화. 체결·손익·수익률·매매 성공률을 계산하지 않음.'}
(OUT/'Synthetic_OHLCV_Fixtures.json').write_text(json.dumps(fixture,ensure_ascii=False,indent=2))
payload={'scope':'PRODUCTION_CALCULATION_MODULE_SYNTHETIC_LOGIC','production_engine_implemented':True,
         'calculation_module':'c3_nextgen_logic.py',
         'real_symbols_analyzed':0,'backtests':0,'trades_simulated':0,
         'tests':results,'passed':sum(x['status']=='PASS' for x in results),'failed':sum(x['status']=='FAIL' for x in results)}
(OUT/'Logical_Test_Results.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in payload.items() if k!='tests'},ensure_ascii=False))
for r in results:
    if r['status']=='FAIL':print(json.dumps(r,ensure_ascii=False))
if payload['failed']:raise SystemExit(1)
