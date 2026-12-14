# 12/11 독립 성장주 검색: 쎄트렉아이 공식 원문 교차검증

2,770개 가격표에 기존 v92 공시 탐색 자료를 붙였다. 이 자료는 261개 대상 수집 맥락의 API 사후 스냅숏이며, 2026년 3분기 110개가 당일 KRX 종목코드와 일치(3.97%). 48개가 연결 매출·영업이익 증가 및 흑자 조건으로 공시 원문 조회 큐에 들어갔다. 원본 증거 또는 미래정보 검증을 대신하지 않는다. 나머지 2,660개에 대해 무성장/탈락이라고 판단하지 않는다. SHA-256 a199decb8e80cd578e8a68c899901e01f18a6cdc98491f37079ffddc664cc852.

기존 31개 밖에서 이전 연구의 날짜별 주도 업종·5일 상대강도 개선을 함께 충족한 스냅숏 매칭 4개: KTis, 성우하이텍, 쎄트렉아이, 엔브이에이치코리아. KTis는 별도 공시 스냅숏과 60바 가격 패널 미검증이라 연결 비교에 넣지 않음. 나머지 음수 사후 수치도 원본 확인 없이 확정 탈락하지 않았다. 4개 중 연결 성장 조회 대상으로 넘어간 1개는 쎄트렉아이(099320)다.

쎄트렉아이: 2026-11-13 공개 [KIND 분기보고서 연결 3개월 원문](https://kind.krx.co.kr/external/2026/11/13/001026/20261113002195/11013.htm) 확인. 매출 전년비 +11.40%, 영업이익 +235.54%, 영업이익률 4.87%→14.66%. 이전 API +7.08%·+22.14%는 같은 원문의 **9개월 누적** 수치로, 단일 분기 성장률이 아니다. 3분기 누적 매출에서 위성사업 94%로 실제 연관 사업을 확인했으나, KRX 운송장비·부품 대분류가 우주산업 단독 강세나 독점적 경쟁력을 입증하는 것은 아니다.

12/11 동일 시장 대비 5일 상대강도 +6.72%p 및 본 종목 제외 업종 강도 통과. 당시 20일 주가 +37.28%, 20일선 위 +14.29%로 NEXTGEN 과열 기준 초과. 확인된 진입 패턴·밴드 및 계획손절 없음. **추격 금지, 연구 WATCH 1개 / 신규 ENTRY 0개 / 승인 0개.** 새 매수가·손절·목표를 만들지 않았다. 공시 후부터 12/11까지 20세션에서 기존 엔진을 조회: 14세션 자료 연속성 판정 미충족 등 미검증, 평가 가능한 6세션 모두 과열·ENTRY 없음; 이 6세션에서 주도 업종 조건은 12/11에만 통과. 그러므로 앞선 유효 매수 기회를 입증하지 못했으며, 14세션의 부재를 단정하지 않는다.

연구 예약은 17:55 KST(08:55 UTC)에 실제 수신 확인. 당시 WORK 8a7415c/49229855114 이후 신규 정규장 분석 없음; 채팅 89a4cba/49239957102 성공 유지. 12/15 08:00 KST 이후 공식 원본·WORK 증빙 확보 시 고정계획 4개와 현대글로비스 참고구간을 그대로 테스트. 기다리는 동안 예약/운영 브랜치/실전 환경 변경 없음.

가격 기준 아카이브 16614986547, 기존 채팅 replay [16728334657](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49239957102/artifacts/16728334657). 아래는 이번 별도 실행의 결과와 재현 코드.

<details><summary>조회 결과·재현 코드</summary>

```json
{
  "bulk": {
    "date": "20261211",
    "krx_universe": 2770,
    "provisional_quarter_coverage": 110,
    "matched_krx_codes": 110,
    "provisional_growth_screens": 48,
    "scope": "RETRIEVAL_ONLY_NOT_PIT",
    "rows": [
      {
        "code": "058860",
        "name": "KTis",
        "market": "KOSPI",
        "industry": "IT 서비스",
        "rs5_pp": 0.037122883465035006,
        "provisional_lead": false,
        "filing": "20261116002119",
        "provisional_growth": {
          "revenue_yoy_pct": "8.9606",
          "op_profit_yoy_pct": "4.1841",
          "op_margin_pct": "4.5292",
          "fs_div": "OFS"
        },
        "native": null,
        "approved": false
      },
      {
        "code": "015750",
        "name": "성우하이텍",
        "market": "KOSDAQ",
        "industry": "운송장비·부품",
        "rs5_pp": 6.649616368286448,
        "provisional_lead": false,
        "filing": "20261116000623",
        "provisional_growth": {
          "revenue_yoy_pct": "-3.2958",
          "op_profit_yoy_pct": "-16.6642",
          "op_margin_pct": "4.7582",
          "fs_div": "CFS"
        },
        "native": {
          "ready": false,
          "state": null,
          "geometry": null,
          "reasons": [
            "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
            "NO_FRESH_CONFIRMED_PATTERN"
          ],
          "scope": false,
          "heat": true,
          "rs20_pp": 0.4041288761708062,
          "turnover_20_krw": 1251287938.1
        },
        "approved": false
      },
      {
        "code": "099320",
        "name": "쎄트렉아이",
        "market": "KOSDAQ",
        "industry": "운송장비·부품",
        "rs5_pp": 6.715163961753379,
        "provisional_lead": true,
        "filing": "20261113000821",
        "provisional_growth": {
          "revenue_yoy_pct": "7.0772",
          "op_profit_yoy_pct": "22.1359",
          "op_margin_pct": "5.26",
          "fs_div": "CFS"
        },
        "native": {
          "ready": false,
          "state": null,
          "geometry": null,
          "reasons": [
            "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
            "NO_FRESH_CONFIRMED_PATTERN"
          ],
          "scope": false,
          "heat": true,
          "rs20_pp": 37.126508058326934,
          "turnover_20_krw": 6436579250
        },
        "approved": false,
        "primary": {
          "source": "https://kind.krx.co.kr/external/2026/11/13/001026/20261113002195/11013.htm",
          "hash": "88ce77b118033d808348a7a0b5572f85117421f00a00072788e9978afe8b2d87",
          "publication": "20261113",
          "quarter_sales_yoy": 11.400479215856873,
          "quarter_op_yoy": 235.53942499823978,
          "cum_sales_yoy": 7.077238997379287,
          "cum_op_yoy": 22.1358879671379,
          "quarter_margin": 14.66229306134984,
          "quarter_margin_prior": 4.867942041225927,
          "satellite_ytd_revenue_share_reported_pct": 94
        },
        "designation": "RESEARCH_WATCH_NO_NATIVE_BAND"
      },
      {
        "code": "067570",
        "name": "엔브이에이치코리아",
        "market": "KOSDAQ",
        "industry": "운송장비·부품",
        "rs5_pp": 4.922241079338652,
        "provisional_lead": false,
        "filing": "20261116001359",
        "provisional_growth": {
          "revenue_yoy_pct": "-2.054",
          "op_profit_yoy_pct": "-49.712",
          "op_margin_pct": "2.1195",
          "fs_div": "CFS"
        },
        "native": {
          "ready": false,
          "state": null,
          "geometry": null,
          "reasons": [
            "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
            "NO_FRESH_CONFIRMED_PATTERN"
          ],
          "scope": false,
          "heat": false,
          "rs20_pp": -1.6488190444768014,
          "turnover_20_krw": 148740696.7
        },
        "approved": false
      }
    ]
  },
  "reference_trace": [
    {
      "day": "20261116",
      "panel": "UNVERIFIED"
    },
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
      "sector_leading": false,
      "ready": false,
      "state": null,
      "risk": null,
      "band": [
        null,
        null
      ],
      "r20_pct": 59.760956175298794,
      "dist20_pct": 15.420594372886232,
      "rvol": 1.6329620288404496,
      "heat": true,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ]
    },
    {
      "day": "20261207",
      "sector_leading": false,
      "ready": false,
      "state": null,
      "risk": null,
      "band": [
        null,
        null
      ],
      "r20_pct": 40.325497287522595,
      "dist20_pct": 9.915014164305958,
      "rvol": 0.708423331612638,
      "heat": true,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ]
    },
    {
      "day": "20261208",
      "sector_leading": false,
      "ready": false,
      "state": null,
      "risk": null,
      "band": [
        null,
        null
      ],
      "r20_pct": 38.89845094664373,
      "dist20_pct": 12.505227938101203,
      "rvol": 0.5437692543977463,
      "heat": true,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ]
    },
    {
      "day": "20261209",
      "sector_leading": false,
      "ready": false,
      "state": null,
      "risk": null,
      "band": [
        null,
        null
      ],
      "r20_pct": 28.637059724349157,
      "dist20_pct": 15.598981628018983,
      "rvol": 0.9754553626403056,
      "heat": true,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ]
    },
    {
      "day": "20261210",
      "sector_leading": false,
      "ready": false,
      "state": null,
      "risk": null,
      "band": [
        null,
        null
      ],
      "r20_pct": 40.553745928338756,
      "dist20_pct": 16.763631443647675,
      "rvol": 1.2723636974433552,
      "heat": true,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ]
    },
    {
      "day": "20261211",
      "sector_leading": true,
      "ready": false,
      "state": null,
      "risk": null,
      "band": [
        null,
        null
      ],
      "r20_pct": 37.28,
      "dist20_pct": 14.28571428571428,
      "rvol": 0.8599802097374967,
      "heat": true,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ]
    }
  ],
  "code": {
    "audit.py": "import csv,hashlib,json,zipfile\nfrom pathlib import Path\nfrom collections import Counter\nimport importlib.util\nS=importlib.util.spec_from_file_location('native_replay_inputs','../pullback-1725/audit.py');N=importlib.util.module_from_spec(S);S.loader.exec_module(N)\ns=Path('../incident-1210/evidence-1155/opendart-v92.zip')\nassert hashlib.sha256(s.read_bytes()).hexdigest()=='a199decb8e80cd578e8a68c899901e01f18a6cdc98491f37079ffddc664cc852'\nwith zipfile.ZipFile(s) as z:\n raw=list(csv.DictReader(z.read('v91_financial_pit_provisional.csv').decode('utf-8-sig').splitlines()))\n assert json.loads(z.read('v91_financial_collection_status.json'))['strict_pit_approved'] is False\nd='20261211'\nq=[r for r in raw if r['report_year']=='2026' and r['report_code']=='11014' and r['available_date']<= '2026-12-11']\nassert all(x['validation_status']=='PROVISIONAL_API_SNAPSHOT_NOT_PIT_VERIFIED' for x in q)\nidx={x['ticker']:x for x in q}\nassert len(idx)==len(q)==110\nr=json.loads(Path('../growth-first-1740/results.json').read_text())['result'][d]\ndef lead(x):\n return x['fs_div']=='CFS' and float(x['revenue_yoy_pct'] or '0')>0 and float(x['op_profit_yoy_pct'] or '0')>0 and int(x['op_profit_amount_krw'])>0\nfrom c3_nextgen_engine import analyze_symbol\nres=[]\nfor a in r['topdown']:\n if a['has_native_record'] or a['code'] not in idx:continue\n c=a['code']; v=idx[c]; i=N.days.index(d); m='stk' if a['market']=='KOSPI' else 'ksq'\n s=N.series(i,m,c)\n t=None\n if s and min(x['volume'] for x in s)>0:\n  j=analyze_symbol(s,a['market'],c,a['name'],N.bench(i,m),N.sha)\n  p=j['representative_plan'] or {}\n  t=dict(ready=j['formal_scope_candidate'] and p.get('state') in ('ENTRY_READY','NEAR_ENTRY'),state=p.get('state'),geometry=p.get('geometry'),reasons=j['reasons'],scope=j['opportunity_scope'],heat=j['overheated'],rs20_pp=j['metrics']['rs']*100,turnover_20_krw=j['metrics']['value20'])\n res.append(dict(code=c,name=a['name'],market=a['market'],industry=a['sector'],rs5_pp=a['rs'],provisional_lead=lead(v),filing=v['receipt_no'],provisional_growth={k:v[k] for k in ('revenue_yoy_pct','op_profit_yoy_pct','op_margin_pct','fs_div')},native=t,approved=False))\nassert len(res)==4\nout=dict(date=d,krx_universe=r['count']['universe'],provisional_quarter_coverage=len(idx), matched_krx_codes=len(set(idx)&(set(N.data[d,'stk'])|set(N.data[d,'ksq']))),provisional_growth_screens=sum(lead(v) for v in idx.values()),scope='RETRIEVAL_ONLY_NOT_PIT',rows=res)\nPath('result.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\\n')\nprint(json.dumps(out,ensure_ascii=False,indent=2))\n",
    "confirm.py": "import contextlib,hashlib,io,json,sys\nfrom pathlib import Path\nfrom lxml import html\np=Path('satrec.htm')\nassert hashlib.sha256(p.read_bytes()).hexdigest()=='88ce77b118033d808348a7a0b5572f85117421f00a00072788e9978afe8b2d87'\ndoc=html.parse(str(p))\ndef rows(table):\n return [[' '.join(y.itertext()).strip() for y in tr.xpath('./td|./th')] for tr in table.xpath('.//tr')]\nts=doc.xpath('//table'); T=next(t for t in ts if '8,238,520,849' in ' '.join(t.itertext())); rr=rows(T)\nassert rr[1]==['3개월','누적','3개월','누적']\ndef num(s):return int(s.replace(',',''))\nsales=list(map(num,next(r for r in rr if r[0]=='수익')[1:]))\nop=list(map(num,next(r for r in rr if r[0]=='영업이익(손실)')[1:]))\nsegments=[r for t in ts for r in rows(t) if r and r[0]=='위성사업' and '135,686' in r]\nassert any(r[3]=='94%' for r in segments)\nassert 100*sales[0]>100*sales[2] and op[0]>op[2]>0 and op[0]*sales[2]>op[2]*sales[0]\na=json.loads(Path('result.json').read_text())\nr=next(x for x in a['rows'] if x['code']=='099320')\ndef yoy(x,i,j):return (x[i]/x[j]-1)*100\nr['primary']=dict(source='https://kind.krx.co.kr/external/2026/11/13/001026/20261113002195/11013.htm',hash='88ce77b118033d808348a7a0b5572f85117421f00a00072788e9978afe8b2d87',publication='20261113',quarter_sales_yoy=yoy(sales,0,2),quarter_op_yoy=yoy(op,0,2),cum_sales_yoy=yoy(sales,1,3),cum_op_yoy=yoy(op,1,3),quarter_margin=op[0]/sales[0]*100,quarter_margin_prior=op[2]/sales[2]*100,satellite_ytd_revenue_share_reported_pct=94)\nassert abs(r['primary']['cum_sales_yoy']-float(r['provisional_growth']['revenue_yoy_pct']))<.001\nassert abs(r['primary']['cum_op_yoy']-float(r['provisional_growth']['op_profit_yoy_pct']))<.001\nr['designation']='RESEARCH_WATCH_NO_NATIVE_BAND'\nPath('final.json').write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\\n')\nprint(r['primary'])\n",
    "trace.py": "\"\"\"Determine whether the fixed chart engine had a usable earlier band after the primary filing.\"\"\"\nimport importlib.util,contextlib,io,sys,json\nfrom pathlib import Path\nfrom c3_nextgen_engine import analyze_symbol\nS=importlib.util.spec_from_file_location('native_replay_inputs','../pullback-1725/audit.py');N=importlib.util.module_from_spec(S);S.loader.exec_module(N)\nsys.path.insert(0,'../multiday-1659')\nwith contextlib.redirect_stdout(io.StringIO()):\n import compare as C\nc='099320'; m='ksq'; rows=[]\nfor d in (d for d in N.days if '20261113'<d<='20261211'):\n i=N.days.index(d); q=N.series(i,m,c)\n if not q or min(x['volume'] for x in q)<=0:\n  rows.append(dict(day=d,panel='UNVERIFIED'));continue\n x=analyze_symbol(q,'KOSDAQ',c,'쎄트렉아이',N.bench(i,m),N.sha)\n p=x['representative_plan'] or {}; g=p.get('geometry') or {}; w=x['metrics']\n near=x['formal_scope_candidate'] and p.get('state') in ('ENTRY_READY','NEAR_ENTRY')\n sec=C.sector(d,'KOSDAQ',c) if d in C.days else None\n rows.append(dict(day=d,sector_leading=sec,ready=near,state=p.get('state'),risk=g.get('risk'),band=[g.get('entry_low'),g.get('entry_high')],r20_pct=w['r20']*100,dist20_pct=w['distance_ma20']*100,rvol=w['rvol'],heat=x['overheated'],reasons=x['reasons']))\nprint('days',len(rows),'ready',[x for x in rows if x.get('ready')],'sector',[x['day'] for x in rows if x.get('sector_leading')], 'last',rows[-1])\nPath('trace.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\\n')\n"
  }
}
```
</details>
