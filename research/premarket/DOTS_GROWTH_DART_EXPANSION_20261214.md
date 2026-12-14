# DOTS 성장주 공시 원문 확대 | 2026-12-14

기준 거래일 2026-12-11. 2,770종목의 기존 KRX 원본(Artifact 16614986547, SHA-256 `4d8d1da6af09e837ff794f6c48696635e138f06e702aa40a6b4cb5a598f15cd7`)과 날짜별 시장 업종 원본(SHA-256 `86cc8eddde07dd425836b204598ff8741246afac1266dec596f67b59e42320ae`)을 재사용했다. 기존 31종목을 바꾸지 않았고 신규 KRX 원본 수집·발송·주문은 하지 않았다. 기준 결과는 WORK 49229855114 / 16724199953, 채팅 성공 replay 49239957102 / 16728334657.

동일 시장의 주도 업종 및 상대강도 개선 경로에서 기존 31종목 밖의 회사 4곳에 대해 DART 원문상 2026·2025년 3분기 연결 3개월 실적과 9개월 누적을 각각 대조했다. 잠정 매칭 110과 별도의 신규 원문 근거 4개이며, 114를 공식 검증 완료로 합산하지 않는다. 넷마블로 검색된 번호를 DART에 넣었더니 에어서울 합병 공시였으므로 거부했다. 접수번호 네임스페이스와 발행사·공시종류의 대조는 필수다. 본문에 연결 범위와 보고기간이 있고 공시일은 모두 12/11 이전이다. 정정 이력 전수 인증은 하지 않았으므로 참조 연구에만 사용한다.

공시 원문과 주도 업종의 교집합 중 신세계I&C는 매출·영업이익·이익률 모두 개선됐고 IT 서비스가 누적 매출의 61.73%다. 종전 31종목에 없던 연구 관찰 대상이다. 11/16→11/17 상장주식 수 13,980,900→13,563,355주가 바뀌어 기존 60일 원본 비교 게이트에서 공시 이후 19일 모두 미검증이다. 기준종가와 공표 등락률은 맞지만 공식 사건 본문을 확인하지 못했고 원본 기준을 우회하지 않았다. 신규 매수 타점과 발굴 선행일은 미확정이다. 한라IMS는 매출과 영업이익이 늘었지만 이익률 하락, 기존 엔진 추세·신규 패턴 미확정으로 매수구간 미산출. 대양전기공업·현대오토에버는 누적 매출/영업익 개선과 달리 3개월 영업익이 감소했으며 기존 과열 검사에 걸렸다.

추가 매수 적격 0, 동일 원본의 기존 분류 불변. 전략의 가격 도달률, 손절률, 5·10·20일 수익 기회, +10%/+20% 도달 효과는 새 검증 매수계획이 없어 미산출이다. 12/14 정규장 관측은 12/15 08:00 KST 이후 WORK 공식 원본으로 별도 수행한다.

### 재현
이전 DOTS 검증의 고정 입력 `pullback-1725/audit.py`, `multiday-1659/compare.py`, `growth-first-1740/results.json`, `bulk-growth-1753/final.json`을 재사용한다. 아래 입력 URL에 대응하는 DART 원본을 각각 저장하고, 코드와 결과의 자료 식별자·SHA를 확인한다. 공급원 응답의 바이트가 바뀌면 원본과 같은 것으로 간주하지 않는다.

공시 세부 URL 목록:
```json
[
  [
    "035510",
    "income",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116001919&dcmNo=11661874&eleId=21&offset=204597&length=29785&dtd=dart4.xsd"
  ],
  [
    "035510",
    "business",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116001919&dcmNo=11661874&eleId=11&offset=27941&length=7454&dtd=dart4.xsd"
  ],
  [
    "035510",
    "sales",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116001919&dcmNo=11661874&eleId=13&offset=57762&length=25776&dtd=dart4.xsd"
  ],
  [
    "092460",
    "income",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261113000633&dcmNo=11653937&eleId=21&offset=354614&length=31210&dtd=dart4.xsd"
  ],
  [
    "092460",
    "business",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261113000633&dcmNo=11653937&eleId=11&offset=77645&length=15478&dtd=dart4.xsd"
  ],
  [
    "092460",
    "sales",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261113000633&dcmNo=11653937&eleId=13&offset=138585&length=20603&dtd=dart4.xsd"
  ],
  [
    "108380",
    "income",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000969&dcmNo=11659192&eleId=21&offset=245771&length=33396&dtd=dart4.xsd"
  ],
  [
    "108380",
    "business",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000969&dcmNo=11659192&eleId=11&offset=54521&length=18610&dtd=dart4.xsd"
  ],
  [
    "108380",
    "sales",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000969&dcmNo=11659192&eleId=13&offset=126916&length=26391&dtd=dart4.xsd"
  ],
  [
    "307950",
    "income",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000917&dcmNo=11659073&eleId=21&offset=151004&length=37610&dtd=dart4.xsd"
  ],
  [
    "307950",
    "business",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000917&dcmNo=11659073&eleId=11&offset=12061&length=7295&dtd=dart4.xsd"
  ],
  [
    "307950",
    "sales",
    "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000917&dcmNo=11659073&eleId=13&offset=31392&length=18809&dtd=dart4.xsd"
  ]
]
```

실행 결과:
```json
{
  "asof": "20261211",
  "universe": 2770,
  "provisional_universe_unchanged": 110,
  "new_dart_verified": 4,
  "original_outside_pool_new_qualified_financial_research": 1,
  "new_trade_candidates": 0,
  "notes": [
    "AS_FILED_OFFICIAL_PRIMARY_ONLY_NO_CERTIFICATION_OR_LIVE_RANK",
    "MARKET_PRICE_NO_FILLS"
  ],
  "rows": [
    {
      "code": "035510",
      "name": "신세계I&C",
      "market": "KOSPI",
      "receipt": "20261116001919",
      "source": "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116001919&dcmNo=11661874&eleId=21&offset=204597&length=29785&dtd=dart4.xsd",
      "source_hash": "16705b6e041f07c48c9a399304e311b834bcc5fb313f6ca7ba4ac4d6039272af",
      "receipt_page_hash": "8df00bea4d09df0689550ca10038fbd74665ddf5e95e3226191296a5b93aa48b",
      "sales_krw": [
        176892985945,
        530461725741,
        163557863322,
        517101302532
      ],
      "op_krw": [
        16194000279,
        43875789128,
        12550924352,
        36668836907
      ],
      "q_sales": 8.153152867219138,
      "q_op": 29.026355548222817,
      "q_margin": 9.154687616633414,
      "q_old_margin": 7.673690580862331,
      "ytd_sales": 2.5837148627513296,
      "ytd_op": 19.65416094128747,
      "all_growth": true,
      "sector": "IT 서비스",
      "rs5_pp": 9.358366373995864,
      "rs_prev5_pp": 5.137973608682955,
      "approved": false,
      "trace": [
        {
          "day": "20261117",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261118",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261119",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261120",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261123",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261124",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261125",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261126",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261127",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261130",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261201",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261202",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261203",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261204",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261207",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261208",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261209",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261210",
          "panel": "UNVERIFIED"
        },
        {
          "day": "20261211",
          "panel": "UNVERIFIED"
        }
      ],
      "on_1211": {
        "day": "20261211",
        "panel": "UNVERIFIED"
      },
      "business": {
        "source": "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116001919&dcmNo=11661874&eleId=11&offset=27941&length=7454&dtd=dart4.xsd",
        "sha256": "3adc3d2ccd5ce6e8187f96a7d36fd19b5131a93c743d64ba3713acf2ffc2ff09",
        "segment": "IT서비스 소계",
        "ytd_share_pct": 61.73
      },
      "price_panel_block": {
        "previous": "20261116",
        "effective_session": "20261117",
        "shares_before": 13980900,
        "shares_after": 13563355,
        "previous_close": 13400,
        "next_close": 13220,
        "reported_return_pct": -1.34,
        "share_delta": -417545,
        "official_event_attestation": "NOT_FETCHED"
      }
    },
    {
      "code": "092460",
      "name": "한라IMS",
      "market": "KOSDAQ",
      "receipt": "20261113000633",
      "source": "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261113000633&dcmNo=11653937&eleId=21&offset=354614&length=31210&dtd=dart4.xsd",
      "source_hash": "280829f7cac03a30b606ad185220e8062bcb43ee16c37bff2d8dc20a9736fa9b",
      "receipt_page_hash": "5fa1da98155fd71b8fd8c8eaa9be0c01476ccee8faa7b6eb76d542318972da2e",
      "sales_krw": [
        41720950899,
        123913846230,
        31667701866,
        93885457465
      ],
      "op_krw": [
        6119946802,
        20831952394,
        5440686298,
        16730155932
      ],
      "q_sales": 31.74606441458785,
      "q_op": 12.484831265675012,
      "q_margin": 14.668761545764978,
      "q_old_margin": 17.1805529843054,
      "ytd_sales": 31.984068220783215,
      "ytd_op": 24.517383332658827,
      "all_growth": false,
      "sector": "운송장비·부품",
      "rs5_pp": 2.526862488510151,
      "rs_prev5_pp": -3.50000972224922,
      "approved": false,
      "on_1211": {
        "day": "20261211",
        "state": null,
        "geometry": null,
        "ready": false,
        "heat": false,
        "r20_pct": -3.189792663476876,
        "ma20_dist_pct": -0.6017930978016173,
        "reasons": [
          "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
          "NO_FRESH_CONFIRMED_PATTERN"
        ],
        "sector_leading": true
      },
      "business": {
        "source": "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261113000633&dcmNo=11653937&eleId=11&offset=77645&length=15478&dtd=dart4.xsd",
        "sha256": "4e63fa258fdac93091598b900e27f5e07c579879d549a1c4d038a8b9b1075737",
        "segment": "선박 통합제어 및 모니터링 시스템",
        "ytd_share_pct": 49.1
      }
    },
    {
      "code": "108380",
      "name": "대양전기공업",
      "market": "KOSDAQ",
      "receipt": "20261116000969",
      "source": "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000969&dcmNo=11659192&eleId=21&offset=245771&length=33396&dtd=dart4.xsd",
      "source_hash": "c5435c9605c56f0ee98d32b9d5f66ef4a1a5b0d5db4a9a373155df3bcfa32dba",
      "receipt_page_hash": "86dc33ce8e017a28b61155c400651b101f0479f84e37987d8f50f4c8488fd91c",
      "sales_krw": [
        57984851650,
        179715625771,
        61532716523,
        173498531035
      ],
      "op_krw": [
        6472603243,
        20305962778,
        7743335847,
        19236337113
      ],
      "q_sales": -5.76581869528523,
      "q_op": -16.4106611040553,
      "q_margin": 11.162576188120678,
      "q_old_margin": 12.584095558507737,
      "ytd_sales": 3.583370244642481,
      "ytd_op": 5.560443543470361,
      "all_growth": false,
      "sector": "운송장비·부품",
      "rs5_pp": 5.789402655240461,
      "rs_prev5_pp": 5.486591319316592,
      "approved": false,
      "on_1211": {
        "day": "20261211",
        "state": null,
        "geometry": null,
        "ready": false,
        "heat": true,
        "r20_pct": 3.382533825338263,
        "ma20_dist_pct": 9.568504758180163,
        "reasons": [
          "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
          "NO_FRESH_CONFIRMED_PATTERN"
        ],
        "sector_leading": true
      }
    },
    {
      "code": "307950",
      "name": "현대오토에버",
      "market": "KOSPI",
      "receipt": "20261116000917",
      "source": "https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116000917&dcmNo=11659073&eleId=21&offset=151004&length=37610&dtd=dart4.xsd",
      "source_hash": "45d27654f5449e34a4cd6574c3609af96b340b69714c56cf6c22109b44eeab1d",
      "receipt_page_hash": "20aa78c05354ba3dad9c2f1c09130a025389a3d0fe0d98fc86723e387ea2c2b5",
      "sales_krw": [
        1224702890000,
        3411149953000,
        1054258216000,
        2929320474000
      ],
      "op_krw": [
        68906104000,
        180628559000,
        70755406000,
        178835975000
      ],
      "q_sales": 16.167260678004514,
      "q_op": -2.6136547078819627,
      "q_margin": 5.626352690324753,
      "q_old_margin": 6.7113924203935245,
      "ytd_sales": 16.448506855996527,
      "ytd_op": 1.0023620806719702,
      "all_growth": false,
      "sector": "IT 서비스",
      "rs5_pp": 11.593433153922906,
      "rs_prev5_pp": -0.5688808535666112,
      "approved": false,
      "on_1211": {
        "day": "20261211",
        "state": null,
        "geometry": null,
        "ready": false,
        "heat": true,
        "r20_pct": 49.03677758318739,
        "ma20_dist_pct": 18.030513176144236,
        "reasons": [
          "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
          "NO_FRESH_CONFIRMED_PATTERN"
        ],
        "sector_leading": true
      }
    }
  ]
}
```

검증 코드:
```python
import contextlib, io, importlib.util, hashlib, json, re, sys
from pathlib import Path
from lxml import html
S=importlib.util.spec_from_file_location('inputs','../pullback-1725/audit.py')
N=importlib.util.module_from_spec(S)
with contextlib.redirect_stdout(io.StringIO()): S.loader.exec_module(N)
sys.path.insert(0,'../multiday-1659')
with contextlib.redirect_stdout(io.StringIO()): import compare as C
from c3_nextgen_engine import analyze_symbol
d='20261211'
pool=json.loads(Path('../growth-first-1740/results.json').read_text())['result'][d]
prev=json.loads(Path('../bulk-growth-1753/final.json').read_text())
assert pool['count']['universe']==2770
candidates={p['code']:p for p in pool['topdown'] if not p['has_native_record']}
sources={(c,n):u for c,n,u in json.loads(Path('sources.json').read_text())}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [[' '.join(x.text_content().split()) for x in tr.xpath('./td|./th')] for tr in html.parse(str(p)).xpath('//tr')]
def calc(c,n,m,day):
 src=sources[c,'income']; receipt=re.search(r'rcpNo=(\d{14})',src)[1]
 assert receipt[:8]<day
 p=Path(c+'.dart')
 date=receipt[:4]+'.'+receipt[4:6]+'.'+receipt[6:8]
 assert f'<title>{n}/분기보고서/{date}</title>' in p.read_text()
 assert receipt in p.read_text() and '연결 포괄손익계산서' in p.read_text()
 f=Path(c+'-income.html'); rr=rows(f)
 assert ['3개월','누적','3개월','누적'] in rr
 assert all(any(f'{y}.09.30' in ' '.join(r) for r in rr) for y in (2025,2026))
 unit=1000 if ['(단위 : 천원)'] in rr else 1
 assert unit==1000 or ['(단위 : 원)'] in rr
 def pick(ll):
  out=[r for r in rr if r and r[0] in ll]; assert len(out)==1 and len(out[0])==5
  return [int(x.replace(',',''))*unit for x in out[0][1:]]
 a,b=pick({'매출액','수익'}),pick({'영업이익','영업이익(손실)'})
 assert min(a)>0 and min(b)>0
 def yoy(v,i):return (v[i]/v[i+2]-1)*100
 score=dict(q_sales=yoy(a,0),q_op=yoy(b,0),q_margin=b[0]/a[0]*100,q_old_margin=b[2]/a[2]*100,ytd_sales=yoy(a,1),ytd_op=yoy(b,1))
 score['all_growth']=a[0]>a[2] and b[0]>b[2] and b[0]*a[2]>b[2]*a[0]
 return dict(code=c,name=n,market=m,receipt=receipt,source=src,source_hash=digest(f),receipt_page_hash=digest(p),sales_krw=a,op_krw=b,**score)
def replay(c,n,m,day):
 i=N.days.index(day); s=N.series(i,'stk' if m=='KOSPI' else 'ksq',c)
 if not s or min(x['volume'] for x in s)<=0:return dict(day=day,panel='UNVERIFIED')
 x=analyze_symbol(s,m,c,n,N.bench(i,'stk' if m=='KOSPI' else 'ksq'),N.sha)
 p=x['representative_plan'] or {}; g=p.get('geometry'); mt=x['metrics']
 return dict(day=day,state=p.get('state'),geometry=g,ready=x['formal_scope_candidate'] and p.get('state') in ('ENTRY_READY','NEAR_ENTRY'),heat=x['overheated'],r20_pct=mt['r20']*100,ma20_dist_pct=mt['distance_ma20']*100,reasons=x['reasons'],sector_leading=C.sector(day,m,c) if day in C.days else None)
out=[]
for c in ('035510','092460','108380','307950'):
 x=candidates[c]
 assert c not in {q['code'] for q in prev['rows']}
 row=calc(c,x['name'].replace('신세계 I&C','신세계I&C'),x['market'],d)
 row.update(sector=x['sector'],rs5_pp=x['rs'],rs_prev5_pp=x['rs0'],approved=False)
 if row['all_growth']:
  row['trace']=[replay(c,row['name'],x['market'],day) for day in N.days if row['receipt'][:8]<day<=d]
 row['on_1211']=replay(c,row['name'],x['market'],d)
 if c in ('035510','092460'):
  b=Path(c+'-business.html'); rr=rows(b)
  val=('61.73' if c=='035510' else '49.1')
  desc=('IT서비스 소계' if c=='035510' else '선박 통합제어 및 모니터링 시스템')
  assert any(val in r and ('소 계' in r if c=='035510' else any('통합제어' in q for q in r)) for r in rr)
  row['business']=dict(source=sources[c,'business'],sha256=digest(b),segment=desc,ytd_share_pct=float(val))
 out.append(row)
assert [r['code'] for r in out if r['all_growth']]==['035510']
assert all(not r['on_1211'].get('ready') for r in out)
assert '에어서울/회사합병결정' in Path('251270.dart').read_text()
j=dict(asof=d,universe=2770,provisional_universe_unchanged=110,new_dart_verified=4,original_outside_pool_new_qualified_financial_research=1,new_trade_candidates=0,notes=['AS_FILED_OFFICIAL_PRIMARY_ONLY_NO_CERTIFICATION_OR_LIVE_RANK','MARKET_PRICE_NO_FILLS'],rows=out)
Path('verified.json').write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n')
for r in out: print({k:v for k,v in r.items() if k not in ('trace','source','source_hash','receipt_page_hash')}); print([(t['day'],t.get('ready'),t.get('heat'),t.get('sector_leading'),t.get('panel')) for t in r.get('trace',[])])

```
