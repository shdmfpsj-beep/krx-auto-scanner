# 신세계I&C 공식 변경상장 대조 | DOTS 2026-12-14

기존 보유 KIND 발행·변경상장 원본의 035510·2026-11-17 행에서 주식소각 -417,545주 확인. 공식 집계 https://kind.krx.co.kr/corpgeneral/stockissuelist.do?method=loadInitPage . KRX 원본 16614986547 등의 상장주식 수 13,980,900→13,563,355주와 일치. 당일 원본 종가 13,220원에서 전일 대비 -180원을 빼면 기준가격 13,400원으로 11/16 종가 일치. 아카이브 수집 시각은 12/13로 당시 공식 공시 본문의 공개 시점은 별도 인증되지 않았다. 현재 시점의 사후 원인 확인이며 거래 승인이나 권리변동 전체의 안전 증명이 아니다.

주식소각 단일 건만 연구용으로 연결해 원시 OHLC/거래량/대금 변경 없이 기존 엔진을 실행. 11/27~12/11 중 5일은 60거래일 자료 부족. 12/04, 12/07~11의 6일은 검증 가능, 신규 매수구간 0, 12/07~11 5일 기존 과열. 승인 및 실전 기준 변경 없음. 재무 110/2770 잠정·48 원문 조회 대상 유지, 새 성장주·수익 성과 없음. 12/15 08:00 KST 이후 WORK 정규장 원본을 기다린다.

재현: 기존 pullback-1725/audit.py의 고정 입력과 sector-0316/KRX_KIND_20261213.zip을 사용. 아래 결과와 코드 참조.

```text
397703ade1eddd767c45c85368ab89c8f7f999441bf7d0db25a2ffd950120716  ../sector-0316/KRX_KIND_20261213.zip
73fee06f47a203bd06f903c1e875e14ce48299af68dd493e06b6e8e144dbe530  result.json
{
  "scope": "ONE_EVENT_RESEARCH_ONLY_NO_APPROVAL",
  "source_row": [
    "신세계I&C",
    "035510",
    "2026-11-17",
    "변경상장",
    "-417,545",
    "500",
    "주식소각"
  ],
  "reference": 13400,
  "rows": [
    {
      "day": "20261127",
      "price_state": "MISSING_HISTORICAL_BAR"
    },
    {
      "day": "20261130",
      "price_state": "MISSING_HISTORICAL_BAR"
    },
    {
      "day": "20261201",
      "price_state": "MISSING_HISTORICAL_BAR"
    },
    {
      "day": "20261202",
      "price_state": "MISSING_HISTORICAL_BAR"
    },
    {
      "day": "20261203",
      "price_state": "MISSING_HISTORICAL_BAR"
    },
    {
      "day": "20261204",
      "price_state": null,
      "native_candidate": false,
      "overheated": false,
      "geometry": null
    },
    {
      "day": "20261207",
      "price_state": null,
      "native_candidate": false,
      "overheated": true,
      "geometry": null
    },
    {
      "day": "20261208",
      "price_state": null,
      "native_candidate": false,
      "overheated": true,
      "geometry": null
    },
    {
      "day": "20261209",
      "price_state": null,
      "native_candidate": false,
      "overheated": true,
      "geometry": null
    },
    {
      "day": "20261210",
      "price_state": null,
      "native_candidate": false,
      "overheated": true,
      "geometry": null
    },
    {
      "day": "20261211",
      "price_state": null,
      "native_candidate": false,
      "overheated": true,
      "geometry": null
    }
  ]
}
import hashlib,zipfile,json,contextlib,io,importlib.util
from pathlib import Path
from lxml import html
from c3_nextgen_engine import analyze_symbol
z=zipfile.ZipFile('../sector-0316/KRX_KIND_20261213.zip')
b=z.read('KIND_issue_20261213.xls')
assert hashlib.sha256(b).hexdigest()=='fa31c432b4379f6131744b1f09ec25e0fb8affeacb46be540e8bab520f312022'
c='035510'; day='20261117'; m='stk'
rows=[[' '.join(t.text_content().split()) for t in tr.xpath('./td')] for tr in html.fromstring(b.decode('cp949')).xpath('//tr')]
match=[r for r in rows if c in r and '2026-11-17' in r]
assert match==[['신세계I&C',c,'2026-11-17','변경상장','-417,545','500','주식소각']]
spec=importlib.util.spec_from_file_location('native_inputs','../pullback-1725/audit.py')
n=importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(n)
d0='20261116'
a,b=n.data[d0,m][c],n.data[day,m][c]
assert int(b['LIST_SHRS'])-int(a['LIST_SHRS'])==-417545
assert int(b['TDD_CLSPRC'])-int(b['CMPPREVDD_PRC'])==int(a['TDD_CLSPRC'])
def bridge(prev,cur,db,dc):
 if n.comparable(prev,cur):return True
 return (db,dc)==(d0,day) and cur.shares-prev.shares==-417545 and abs(100*(cur.c/prev.c-1)-cur.change)<.08
rows=[]
for d in (d for d in n.days if '20261127'<=d<='20261211'):
 i=n.days.index(d); ds=n.days[i-59:i+1]
 if len(ds)!=60 or not all((x,c) in n.bars and c in n.data.get((x,m),{}) for x in ds):
  rows.append(dict(day=d,price_state='MISSING_HISTORICAL_BAR'));continue
 assert all(n.b0[x,c]==n.b1[x,c] for x in ds if (x,c) in n.b0 and (x,c) in n.b1)
 bs=[n.bars[x,c] for x in ds]
 assert [ds[j+1] for j,(v,w) in enumerate(zip(bs,bs[1:])) if not n.comparable(v,w)]==[day]
 assert all(bridge(v,w,db,dc) for v,w,db,dc in zip(bs,bs[1:],ds,ds[1:]))
 assert n.series(i,m,c) is None
 s=[dict(date=x,open=v.o,high=v.h,low=v.l,close=v.c,volume=int(n.data[x,m][c]['ACC_TRDVOL']),value=int(n.data[x,m][c]['ACC_TRDVAL'])) for x,v in zip(ds,bs)]
 assert min(r['volume'] for r in s)>0
 j=analyze_symbol(s,'KOSPI',c,'신세계I&C',n.bench(i,m),n.sha)
 p=j['representative_plan'] or {}
 rows.append(dict(day=d,price_state=p.get('state'),native_candidate=j['formal_scope_candidate'],overheated=j['overheated'],geometry=p.get('geometry')))
out=dict(scope='ONE_EVENT_RESEARCH_ONLY_NO_APPROVAL',source_row=match[0],reference=int(a['TDD_CLSPRC']),rows=rows)
Path('result.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False,indent=2))
```
