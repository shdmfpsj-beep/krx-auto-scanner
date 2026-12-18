# DOTS: 12월 17일 무발송 증분 성공 및 10월 독립 표본

## 새로운 실제 수집 증빙
[후속 실행 50237214168](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50237214168), job 154940956977, 채팅 `aa356484f116d17a0887277f3f8cffbb4c0d0f23`. 4181d59에서는 첫 checkout만 성공했고, 이번에는 WORK 경로 제한까지 반영되어 세 checkout 및 실제 수집 단계가 모두 성공했다. **12월 18일 15:06 KST 수집, 기준 거래일 12월 17일.** 기존 118개 재사용, 해당일 2회만 호출(각 첫 시도 HTTP 200). 코스피 934·코스닥 1,837, 총 2,771종목.

[Artifact 17200497416](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50237214168/artifacts/17200497416) ZIP SHA-256 `cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68` 일치. 120개 원본 각각 메타 해시 일치, 재사용 118개는 [12/16 보관본](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49935541342/artifacts/17061928885)과 바이트 동일. 새 일자 입력의 종목코드 및 OHLC·거래량·거래대금은 [앞선 공식 일별 CSV](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/50211661890/artifacts/17189381058)와 차이 0건. 둘이 일치한다는 사실이 정규장 범위 인증을 대신하지는 않는다.

새 아티팩트만의 60일 원본으로 기존 NEXTGEN을 오프라인 재실행: 유효 2,528, ENTRY_READY 0 / NEAR_ENTRY 2 / WATCH 10, 가격 참고 구조 3. 공식 기업행위 확인 대상 분리: 주식수 변화 19, 종가 변동 대조 4(중복 가능). 이력 또는 기술 결과는 인증·승인과 다르다. 영수증: COMPLETE, 정규장·기업행위 인증 false, 발송·매매 승인 false, Telegram 전송 0. 오후 확보본은 당초 12/18 장전 발굴 증거로 볼 수 없다. **운영 HOLD.** 연구 중 새 KRX 호출, main/WORK/채팅 변경, 운영 발송·주문·예약 변경 없음.

```json
{
  "receipt": {
    "schema": "C3_WORK_KRX_CHECKPOINT_V1",
    "asof": "20261217",
    "status": "COMPLETE",
    "run_id": "50237214168",
    "run_attempt": "1",
    "delivery_authorized": false,
    "regular_session_certified": false,
    "corporate_actions_certified": false,
    "trade_approved": false
  },
  "boards": {
    "KOSPI": {
      "rows": 934,
      "sha256": "35708792639a6b52cfaef27571415c8806f7940f48dbece4fcdaf05d2417bf5c",
      "observed_at_utc": "2026-12-18T06:06:24.370491+00:00"
    },
    "KOSDAQ": {
      "rows": 1837,
      "sha256": "4c6a76d4c6768d7884890f19603741a9d4580a4d92b840a969fc0de4ea0af1bd",
      "observed_at_utc": "2026-12-18T06:06:26.058158+00:00"
    }
  },
  "reused_byte_matches": 118,
  "verified_raw_hashes": 120,
  "difference_vs_csv": {
    "KOSPI": {
      "keydiff": 0,
      "value_diff": 0
    },
    "KOSDAQ": {
      "keydiff": 0,
      "value_diff": 0
    }
  },
  "stats": {
    "valid_data_symbols": 2528,
    "states": {
      "NEAR_ENTRY": 2,
      "WATCH": 10
    },
    "executable_price_candidates": 3
  },
  "flags": {
    "share_count_changed": 19,
    "close_change_reconciliation": 4
  }
}
```

## 증분 원본 재현
기존 검증 모듈·12/16 보관 ZIP(`raw16.zip`)·12/17 CSV ZIP(`eod17.zip`)과 위 새 ZIP(`chat_17200497416.zip`)을 이전 검증과 같은 경로에 두고 실행한다.

```python
import csv,hashlib,io,json,sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
r=Path('futures/dec18-native');sys.path.insert(0,'futures/dec16-incident')
from c3_nextgen_shadow import normalize_payloads
from c3_nextgen_operating import build
H=lambda x:hashlib.sha256(x).hexdigest()
p=r/'chat_17200497416.zip'; assert H(p.read_bytes())=='cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68'
z=ZipFile(p); prior=ZipFile(r/'raw16.zip');e=ZipFile(r/'eod17.zip')
rd=lambda n:json.loads(z.read(n))
receipt=rd('receipt.json'); assert receipt['status']=='COMPLETE' and receipt['asof']=='20261217' and receipt['run_id']=='50237214168'
assert not any(receipt[k] for k in ('delivery_authorized','regular_session_certified','corporate_actions_certified','trade_approved'))
diag=rd('resume_source_diagnostics.json');assert diag['state']=='RESEARCH_SOURCE_READY' and diag['telegram_sends']==0
m=rd('krx_source_manifest.json');d=m['session_dates'];assert len(set(d))==60 and d==sorted(d) and d[-1]=='20261217'
fields=('TDD_OPNPRC','TDD_HGPRC','TDD_LWPRC','TDD_CLSPRC','ACC_TRDVOL','ACC_TRDVAL')
cfields=('open','high','low','close','volume','turnover_krw')
f=lambda r,fs:tuple(float(str(r[k]).replace(',','')) for k in fs)
P={};reuse=0;board={};diff={}
for market,ep,n in [('KOSPI','stk_bydd_trd',934),('KOSDAQ','ksq_bydd_trd',1837)]:
 for x in d:
  name=f'{ep}_{x}'; path=f'krx_live_attempt/{name}'; b=z.read(path+'.json');meta=rd(path+'.meta.json')
  assert H(b)==meta['sha256'] and meta['asof']==x
  q=json.loads(b)['OutBlock_1'];P[x,ep]=q
  if x!='20261217':
   assert b==prior.read('krx_source/'+name+'.json')
   reuse+=1;continue
  assert n==len(q)==len({a['ISU_CD'] for a in q})
  old=list(csv.DictReader(io.StringIO(e.read(f'2026-12-17/{market}_official.csv').decode('utf-8-sig'))))
  A={a['ISU_CD']:f(a,fields) for a in q}; B={a['ticker']:f(a,cfields) for a in old}
  diff[market]=dict(keydiff=len(A.keys()^B.keys()),value_diff=sum(A[k]!=B[k] for k in A.keys()&B.keys()))
  board[market]=dict(rows=n,sha256=meta['sha256'],observed_at_utc=meta['observed_at_utc'])
assert reuse==118
series,_,last,_=normalize_payloads(P,d); ids={(m,c) for m,c,_ in last};series=[x for x in series if (x['market'],x['code']) in ids]
pack,_,stats=build(series,'RESEARCH_CHAT_ARTIFACT_17200497416','2026-12-18T15:30:00+09:00')
flags=rd('continuity.json')
count=lambda k:len({t for v in flags.values() for t in v[k]})
res=dict(receipt=receipt,boards=board,reused_byte_matches=reuse,verified_raw_hashes=120,difference_vs_csv=diff,stats={k:stats[k] for k in ('valid_data_symbols','states','executable_price_candidates')},flags={k:count(k) for k in ('share_count_changed','close_change_reconciliation')})
(r/'chat_17200497416_result.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(res,ensure_ascii=False,indent=2))
```

## 10월 별도 표본: 동일 종목·동일 원본 비교
결과 보기 전 10/12~23 연속 10거래일을 고정. 기존 4개 사례 제외. 매일 당시까지 60일, 이전 [11월 검증](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/a2aded254af65da3a4da3391528bc01bc49891ad/research/premarket/DOTS_NOV_EARLY_PIT_AND_KRX_PREFLIGHT_20261218.md)과 같은 구조 검증·상단 위험 5%, 기간 내 첫 종목 신호, 시가 진입 관측, 추격 금지, 종가 손절 확인 후 다음 시가 청산. 주봉은 현재 주를 제외한 직전 두 완료 주의 저점 비교. 일봉 회복 표시는 저점 비하락과 종가 당일 범위 상반부. 실제 체결이 아니라 비용 전 시가 모형이다.

| 동일 입력 | 후보 / 시가 접근 | 5일 평균(n) | 10일 평균(n) | 20일 평균(n) |
|---|---:|---:|---:|---:|
| 기존 기술 조건 | 44 / 13 | -2.88% (13) | -4.92% (12) | -5.73% (13) |
| 주봉 저점 유지 | 32 / 7 | -4.73% (7) | -6.03% (6) | -5.85% (7) |
| 일봉 회복 단독 / 일·주봉 동시 | 각각 0 / 0 | 미산출 | 미산출 | 미산출 |

10일 경계에서 종가 손절만 확인되고 다음 시가가 기간 밖인 1건은 10일 청산값 미산출. 기존 기준선에서 20일까지 13건 모두 모형상 손절 청산, 이 중 8건은 비용 전 손실 5% 초과. 시가 상단 초과 18건 및 나머지 장중 접촉·겹침 등은 시가 진입에 넣지 않았다. 이 기간 주봉 저점 유지가 개선되지 않았으나 표본 하나로 일반화할 수 없다. 전략 후보가 아니라 차트 신호의 분리 검증이어서 당시 공시 성장성, 공식 섹터와 제약·바이오 및 실전 원장 필터 전체는 검증/적용하지 않았다. 전체 운영 성과로 해석하지 않는다. 새 매수·탈락 규칙, 배점 35·25·20·15·5 변경 없음.

## 결과 증빙
```json
{"source_days":["20260615","20261217"],"predeclared_signal_days":["20261012","20261013","20261014","20261015","20261016","20261019","20261020","20261021","20261022","20261023"],"scans":{"20261012":{"valid_data_symbols":2465,"states":{"ENTRY_READY":6,"NEAR_ENTRY":10,"WATCH":65}},"20261013":{"valid_data_symbols":2464,"states":{"ENTRY_READY":6,"NEAR_ENTRY":11,"WATCH":55}},"20261014":{"valid_data_symbols":2464,"states":{"ENTRY_READY":3,"NEAR_ENTRY":7,"WATCH":53}},"20261015":{"valid_data_symbols":2464,"states":{"ENTRY_READY":3,"NEAR_ENTRY":4,"WATCH":66}},"20261016":{"valid_data_symbols":2466,"states":{"ENTRY_READY":1,"NEAR_ENTRY":4,"WATCH":58}},"20261019":{"valid_data_symbols":2463,"states":{"NEAR_ENTRY":6,"WATCH":40}},"20261020":{"valid_data_symbols":2463,"states":{"ENTRY_READY":3,"NEAR_ENTRY":5,"WATCH":41}},"20261021":{"valid_data_symbols":2463,"states":{"ENTRY_READY":2,"NEAR_ENTRY":3,"WATCH":45}},"20261022":{"valid_data_symbols":2465,"states":{"ENTRY_READY":6,"NEAR_ENTRY":5,"WATCH":46}},"20261023":{"valid_data_symbols":2464,"states":{"ENTRY_READY":1,"NEAR_ENTRY":3,"WATCH":39}}},"signals":[{"code":"005440","name":"현대지에프홀딩스","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"ENTRY_READY","plan":[12510,12650,12020],"recovery":false,"prior_week_higher_low":false,"access":"OPEN_INSIDE_PROXY","next_bar":[12600,12750,12110,12490,"현대지에프홀딩스"],"results":{"5":[0.5556,"HORIZON_CLOSE"],"10":[-5.5556,"STOP_NEXT_OPEN"],"20":[-5.5556,"STOP_NEXT_OPEN"]}},{"code":"007540","name":"샘표","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"ENTRY_READY","plan":[45250,46850,44550],"recovery":false,"prior_week_higher_low":true,"access":"OTHER_OHLC_TOUCH_UNPRICED","next_bar":[45050,45450,43800,44700,"샘표"],"results":{}},{"code":"004090","name":"한국석유","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"ENTRY_READY","plan":[11360,11760,11180],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[11430,11610,11150,11360,"한국석유"],"results":{"5":[1.0499,"HORIZON_CLOSE"],"10":[null,"STOP_EXECUTION_PENDING_AT_HORIZON"],"20":[-4.8119,"STOP_NEXT_OPEN"]}},{"code":"073490","name":"LIG아큐버","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"ENTRY_READY","plan":[31200,32050,30450],"recovery":false,"prior_week_higher_low":true,"access":"OTHER_OHLC_TOUCH_UNPRICED","next_bar":[30600,31500,29450,30450,"LIG아큐버"],"results":{}},{"code":"112040","name":"위메이드","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"ENTRY_READY","plan":[14800,15290,14530],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[14990,15240,14500,15200,"위메이드"],"results":{"5":[-7.0714,"STOP_NEXT_OPEN"],"10":[-7.0714,"STOP_NEXT_OPEN"],"20":[-7.0714,"STOP_NEXT_OPEN"]}},{"code":"120110","name":"코오롱인더","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"ENTRY_READY","plan":[53500,54900,52200],"recovery":false,"prior_week_higher_low":true,"access":"NO_TOUCH","next_bar":[52400,52400,49400,52200,"코오롱인더"],"results":{}},{"code":"010170","name":"대한광통신","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[15580,15680,14900],"recovery":false,"prior_week_higher_low":true,"access":"NO_TOUCH","next_bar":[14770,15130,14160,14670,"대한광통신"],"results":{}},{"code":"170920","name":"엘티씨","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[37600,38200,36300],"recovery":false,"prior_week_higher_low":true,"access":"OTHER_OHLC_TOUCH_UNPRICED","next_bar":[37000,38500,35150,37700,"엘티씨"],"results":{}},{"code":"061970","name":"LB세미콘","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[4180,4265,4055],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[4185,4275,4010,4145,"LB세미콘"],"results":{"5":[-10.3943,"STOP_NEXT_OPEN"],"10":[-10.3943,"STOP_NEXT_OPEN"],"20":[-10.3943,"STOP_NEXT_OPEN"]}},{"code":"232680","name":"라온로보틱스","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[9810,10010,9510],"recovery":false,"prior_week_higher_low":true,"access":"RANGE_OVERLAP_UNPRICED","next_bar":[9720,10230,9520,10100,"라온로보틱스"],"results":{}},{"code":"011170","name":"롯데케미칼","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[56400,57500,54700],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[56700,57700,54200,57300,"롯데케미칼"],"results":{"5":[-3.5273,"STOP_NEXT_OPEN"],"10":[-3.5273,"STOP_NEXT_OPEN"],"20":[-3.5273,"STOP_NEXT_OPEN"]}},{"code":"065350","name":"신성델타테크","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[30300,30800,29600],"recovery":false,"prior_week_higher_low":true,"access":"RANGE_OVERLAP_UNPRICED","next_bar":[30150,31300,29500,31200,"신성델타테크"],"results":{}},{"code":"035250","name":"강원랜드","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[14150,14300,14030],"recovery":false,"prior_week_higher_low":false,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[14390,14400,14140,14400,"강원랜드"],"results":{}},{"code":"054920","name":"한컴위드","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[4565,4580,4355],"recovery":false,"prior_week_higher_low":true,"access":"RANGE_OVERLAP_UNPRICED","next_bar":[4485,4930,4295,4645,"한컴위드"],"results":{}},{"code":"003670","name":"포스코퓨처엠","market":"KOSPI","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[171800,175000,166300],"recovery":false,"prior_week_higher_low":true,"access":"RANGE_OVERLAP_UNPRICED","next_bar":[170700,178100,164000,177200,"포스코퓨처엠"],"results":{}},{"code":"032500","name":"케이엠더블유","market":"KOSDAQ","day":"20261012","entry_date":"20261013","input":"NEAR_ENTRY","plan":[18110,18430,17510],"recovery":false,"prior_week_higher_low":true,"access":"RANGE_OVERLAP_UNPRICED","next_bar":[18000,18730,17800,18440,"케이엠더블유"],"results":{}},{"code":"101160","name":"월덱스","market":"KOSDAQ","day":"20261013","entry_date":"20261014","input":"ENTRY_READY","plan":[29850,30350,29050],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[30600,30600,28100,28500,"월덱스"],"results":{}},{"code":"001430","name":"세아베스틸지주","market":"KOSPI","day":"20261013","entry_date":"20261014","input":"ENTRY_READY","plan":[42950,43600,41450],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[44500,45000,42000,43200,"세아베스틸지주"],"results":{}},{"code":"425420","name":"티에프이","market":"KOSDAQ","day":"20261013","entry_date":"20261014","input":"NEAR_ENTRY","plan":[61000,61500,58500],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[62500,66000,58300,59500,"티에프이"],"results":{}},{"code":"403870","name":"HPSP","market":"KOSDAQ","day":"20261013","entry_date":"20261014","input":"NEAR_ENTRY","plan":[59600,60500,57500],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[61500,61600,56100,57100,"HPSP"],"results":{}},{"code":"217820","name":"원익피앤이","market":"KOSDAQ","day":"20261013","entry_date":"20261014","input":"NEAR_ENTRY","plan":[2170,2215,2105],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[2300,2320,2210,2255,"원익피앤이"],"results":{}},{"code":"432720","name":"퀄리타스반도체","market":"KOSDAQ","day":"20261013","entry_date":"20261014","input":"NEAR_ENTRY","plan":[10060,10170,9670],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[10320,10580,9720,9870,"퀄리타스반도체"],"results":{}},{"code":"078340","name":"컴투스","market":"KOSDAQ","day":"20261013","entry_date":"20261014","input":"NEAR_ENTRY","plan":[33200,34150,32450],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[34550,34950,34050,34250,"컴투스"],"results":{}},{"code":"086390","name":"유니테스트","market":"KOSDAQ","day":"20261014","entry_date":"20261015","input":"ENTRY_READY","plan":[11980,12100,11500],"recovery":false,"prior_week_higher_low":true,"access":"NO_TOUCH","next_bar":[11100,11270,10240,10550,"유니테스트"],"results":{}},{"code":"005830","name":"DB손해보험","market":"KOSPI","day":"20261014","entry_date":"20261015","input":"ENTRY_READY","plan":[180300,185600,176800],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[187100,192000,183400,185200,"DB손해보험"],"results":{}},{"code":"089790","name":"제이티","market":"KOSDAQ","day":"20261014","entry_date":"20261015","input":"NEAR_ENTRY","plan":[5850,5890,5600],"recovery":false,"prior_week_higher_low":true,"access":"NO_TOUCH","next_bar":[5500,5750,5190,5260,"제이티"],"results":{}},{"code":"083450","name":"GST","market":"KOSDAQ","day":"20261015","entry_date":"20261016","input":"ENTRY_READY","plan":[44600,45150,42900],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[45600,47000,44900,45850,"GST"],"results":{}},{"code":"416180","name":"신성에스티","market":"KOSDAQ","day":"20261015","entry_date":"20261016","input":"NEAR_ENTRY","plan":[25500,25600,24350],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[26450,27950,25850,27000,"신성에스티"],"results":{}},{"code":"218410","name":"RFHIC","market":"KOSDAQ","day":"20261015","entry_date":"20261016","input":"NEAR_ENTRY","plan":[46450,47000,44650],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[48050,51100,47700,50300,"RFHIC"],"results":{}},{"code":"006405","name":"삼성SDI우","market":"KOSPI","day":"20261015","entry_date":"20261016","input":"NEAR_ENTRY","plan":[202000,207000,196700],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[212500,214500,207000,212500,"삼성SDI우"],"results":{}},{"code":"041960","name":"코미팜","market":"KOSDAQ","day":"20261016","entry_date":"20261019","input":"NEAR_ENTRY","plan":[10570,10810,10270],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[10610,10800,9640,9930,"코미팜"],"results":{"5":[-6.2205,"STOP_NEXT_OPEN"],"10":[-6.2205,"STOP_NEXT_OPEN"],"20":[-6.2205,"STOP_NEXT_OPEN"]}},{"code":"009450","name":"경동나비엔","market":"KOSPI","day":"20261016","entry_date":"20261019","input":"NEAR_ENTRY","plan":[60300,60900,59200],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[60500,61600,60500,61100,"경동나비엔"],"results":{"5":[-1.8182,"HORIZON_CLOSE"],"10":[-3.8017,"STOP_NEXT_OPEN"],"20":[-3.8017,"STOP_NEXT_OPEN"]}},{"code":"383220","name":"F&F","market":"KOSPI","day":"20261020","entry_date":"20261021","input":"ENTRY_READY","plan":[66700,68600,65200],"recovery":false,"prior_week_higher_low":true,"access":"OPEN_INSIDE_PROXY","next_bar":[67900,67900,65600,66000,"F&F"],"results":{"5":[-5.1546,"STOP_NEXT_OPEN"],"10":[-5.1546,"STOP_NEXT_OPEN"],"20":[-5.1546,"STOP_NEXT_OPEN"]}},{"code":"010955","name":"S-Oil우","market":"KOSPI","day":"20261020","entry_date":"20261021","input":"NEAR_ENTRY","plan":[77700,78400,74500],"recovery":false,"prior_week_higher_low":false,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[78700,80900,76000,78900,"S-Oil우"],"results":{}},{"code":"114810","name":"한솔아이원스","market":"KOSDAQ","day":"20261020","entry_date":"20261021","input":"NEAR_ENTRY","plan":[11870,11970,11380],"recovery":false,"prior_week_higher_low":false,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[12390,12970,12320,12700,"한솔아이원스"],"results":{}},{"code":"006120","name":"SK디스커버리","market":"KOSPI","day":"20261021","entry_date":"20261022","input":"NEAR_ENTRY","plan":[61000,61700,58700],"recovery":false,"prior_week_higher_low":false,"access":"OPEN_INSIDE_PROXY","next_bar":[61600,62100,59700,61500,"SK디스커버리"],"results":{"5":[-6.3312,"STOP_NEXT_OPEN"],"10":[-6.3312,"STOP_NEXT_OPEN"],"20":[-6.3312,"STOP_NEXT_OPEN"]}},{"code":"032640","name":"LG유플러스","market":"KOSPI","day":"20261022","entry_date":"20261023","input":"ENTRY_READY","plan":[14340,14590,14120],"recovery":false,"prior_week_higher_low":false,"access":"OPEN_INSIDE_PROXY","next_bar":[14490,14490,14060,14160,"LG유플러스"],"results":{"5":[-2.6225,"STOP_NEXT_OPEN"],"10":[-2.6225,"STOP_NEXT_OPEN"],"20":[-2.6225,"STOP_NEXT_OPEN"]}},{"code":"005420","name":"코스모화학","market":"KOSPI","day":"20261022","entry_date":"20261023","input":"ENTRY_READY","plan":[10060,10170,9670],"recovery":false,"prior_week_higher_low":false,"access":"NO_TOUCH","next_bar":[9940,10020,9520,9580,"코스모화학"],"results":{}},{"code":"259630","name":"엠플러스","market":"KOSDAQ","day":"20261022","entry_date":"20261023","input":"NEAR_ENTRY","plan":[8840,8930,8490],"recovery":false,"prior_week_higher_low":false,"access":"OPEN_INSIDE_PROXY","next_bar":[8880,8980,8570,8780,"엠플러스"],"results":{"5":[-0.9009,"HORIZON_CLOSE"],"10":[-3.7162,"STOP_NEXT_OPEN"],"20":[-3.7162,"STOP_NEXT_OPEN"]}},{"code":"004490","name":"세방전지","market":"KOSPI","day":"20261022","entry_date":"20261023","input":"NEAR_ENTRY","plan":[57400,58600,55700],"recovery":false,"prior_week_higher_low":false,"access":"OPEN_INSIDE_PROXY","next_bar":[57400,57900,56400,57100,"세방전지"],"results":{"5":[-2.439,"HORIZON_CLOSE"],"10":[-6.2718,"STOP_NEXT_OPEN"],"20":[-6.2718,"STOP_NEXT_OPEN"]}},{"code":"006400","name":"삼성SDI","market":"KOSPI","day":"20261022","entry_date":"20261023","input":"NEAR_ENTRY","plan":[498000,503000,478500],"recovery":false,"prior_week_higher_low":false,"access":"OPEN_INSIDE_PROXY","next_bar":[501000,509000,475000,490500,"삼성SDI"],"results":{"5":[7.3852,"HORIZON_CLOSE"],"10":[1.5968,"HORIZON_CLOSE"],"20":[-8.982,"STOP_NEXT_OPEN"]}},{"code":"006730","name":"서부T&D","market":"KOSDAQ","day":"20261023","entry_date":"20261026","input":"NEAR_ENTRY","plan":[11460,11630,11050],"recovery":false,"prior_week_higher_low":true,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[11690,11750,11300,11340,"서부T&D"],"results":{}},{"code":"023160","name":"태광","market":"KOSDAQ","day":"20261023","entry_date":"20261026","input":"NEAR_ENTRY","plan":[24800,25150,23900],"recovery":false,"prior_week_higher_low":false,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[25300,26000,24500,24600,"태광"],"results":{}},{"code":"150900","name":"파수AI","market":"KOSDAQ","day":"20261023","entry_date":"20261026","input":"NEAR_ENTRY","plan":[3810,3820,3630],"recovery":false,"prior_week_higher_low":false,"access":"NO_CHASE_OPEN_ABOVE","next_bar":[3825,4550,3815,4100,"파수AI"],"results":{}}],"official_corporate_actions_checked":false,"operating_eligibility_tested":false,"actual_fills":null,"comparison":{"baseline":{"5":{"outcomes":13,"mean_pct":-2.8838},"10":{"outcomes":12,"mean_pct":-4.9225},"20":{"outcomes":13,"mean_pct":-5.7278},"signals":44,"access":{"OPEN_INSIDE_PROXY":13,"OTHER_OHLC_TOUCH_UNPRICED":3,"NO_TOUCH":5,"RANGE_OVERLAP_UNPRICED":5,"NO_CHASE_OPEN_ABOVE":18}},"recovery_only":{"5":{"outcomes":0,"mean_pct":null},"10":{"outcomes":0,"mean_pct":null},"20":{"outcomes":0,"mean_pct":null},"signals":0,"access":{}},"no_recovery":{"5":{"outcomes":13,"mean_pct":-2.8838},"10":{"outcomes":12,"mean_pct":-4.9225},"20":{"outcomes":13,"mean_pct":-5.7278},"signals":44,"access":{"OPEN_INSIDE_PROXY":13,"OTHER_OHLC_TOUCH_UNPRICED":3,"NO_TOUCH":5,"RANGE_OVERLAP_UNPRICED":5,"NO_CHASE_OPEN_ABOVE":18}},"prior_week_only":{"5":{"outcomes":7,"mean_pct":-4.7338},"10":{"outcomes":6,"mean_pct":-6.0283},"20":{"outcomes":7,"mean_pct":-5.8545},"signals":32,"access":{"OTHER_OHLC_TOUCH_UNPRICED":3,"OPEN_INSIDE_PROXY":7,"NO_TOUCH":4,"RANGE_OVERLAP_UNPRICED":5,"NO_CHASE_OPEN_ABOVE":13}},"daily_and_weekly":{"5":{"outcomes":0,"mean_pct":null},"10":{"outcomes":0,"mean_pct":null},"20":{"outcomes":0,"mean_pct":null},"signals":0,"access":{}}}}
```

## 10월 표본 재현 변경점
위 11월 보고서가 가리키는 동일 모듈과 보관 원본을 사용. 11월 초기 표본 코드에서 다음 diff 적용(파일 SHA-256 `1b5e4aee26278d7e71b892de614da08bebeaf4183835f282d65fcc757cecd692`).
```diff
--- futures/dec18-native/holdout_early.py	2026-12-18 14:57:21.372065638 +0900
+++ futures/dec18-native/holdout_oct.py	2026-12-18 15:06:02.468957787 +0900
@@ -26,7 +26,7 @@
 early=collections.defaultdict(list)
 with ZipFile(extra) as ez, ez.open('official_120_sessions.csv.gz') as gz:
  for x in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=gz),encoding='utf-8')):
-  if '20260710'<=x['session']<'20260907':early[x['session'],eps[x['market']]].append(x)
+  if '20260615'<=x['session']<'20260907':early[x['session'],eps[x['market']]].append(x)
 P={}; I={}
 for d in sorted(set(days)|set(om['session_dates'])|{k[0] for k in early}):
  for market,ep in eps.items():
@@ -45,7 +45,7 @@
   assert len(rr)==len({x['ticker'] for x in rr})=={'KOSPI':934,'KOSDAQ':1837}[market]
   assert all(x['asof']=='2026-12-17' and x['market']==market for x in rr)
   I['20261217',market]={x['ticker']:dict(zip(fields,(x['open'],x['high'],x['low'],x['close'])),ISU_NM=x['name'],ACC_TRDVOL=x['volume']) for x in rr if x['valid_daily_bar']=='True'}
-grid=sorted({d for d,ep in P})+['20261217']; signal_days=['20261102','20261103','20261104','20261105','20261109','20261110','20261111','20261112','20261113']
+grid=sorted({d for d,ep in P})+['20261217']; signal_days=['20261012','20261013','20261014','20261015','20261016','20261019','20261020','20261021','20261022','20261023']
 def bar(t,m,d):
  x=I.get((d,m),{}).get(t,{})
  try:
@@ -118,5 +118,7 @@
   r[str(h)]={"outcomes":len(vals),"mean_pct":round(statistics.mean(vals),4) if vals else None}
  return r
 out["comparison"]={"baseline":group_stats(all_signals),"recovery_only":group_stats([x for x in all_signals if x['recovery']]),"no_recovery":group_stats([x for x in all_signals if not x['recovery']])}
-p=root/'futures/dec18-native/holdout_early_result.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(p.read_text())
+out["comparison"]["prior_week_only"]=group_stats([x for x in all_signals if x["prior_week_higher_low"] is True])
+out["comparison"]["daily_and_weekly"]=group_stats([x for x in all_signals if x["recovery"] and x["prior_week_higher_low"] is True])
+p=root/'futures/dec18-native/holdout_oct_result.json';p.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(p.read_text())
```

인계: 채팅 수집 결과는 날짜 고정 연구 원본으로 재사용한다. 공식 정규장·기업행위·기준일 업종 증빙을 별도 대조하고 데이터·분석·발송 승인을 분리한다. 10월과 11월 결과로 기존 배점·위험·매매 기준을 바꾸지 않는다.
