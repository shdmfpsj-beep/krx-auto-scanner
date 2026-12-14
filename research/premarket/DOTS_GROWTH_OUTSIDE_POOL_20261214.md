# DOTS: 기존 후보 밖의 성장·실제 사업 검증
2026-12-14 연구 전용. 배점 재실험이 아니라 12/11 기준 전체시장 후보의 공식 사업·실적 교차 검증이다.

직전 동결 기준 2,770종목 중 주도 업종 및 개선된 5일 상대강도 57종목. 56종목은 기존 31개 결과 밖. 동일 시각 기존 NEXTGEN의 유동성, 과열, 상대강도 및 60바 범위 검사를 통과한 것은 3종목이고, 밖의 종목은 다우기술·시프트업 2종목이다 (KTcs는 기존 후보 안). 기존 NEXTGEN은 두 종목 모두 주요 상승 구조 및 새 진입 패턴을 확인하지 못했다. 매수구간·손절을 사후 생성하지 않았다. 주도 업종은 두 종목 모두 12/11 KOSPI IT 서비스, 동일 시장·본 종목 제외 5일/10일 요건. 이 분류가 곧 기업 매출 수혜를 의미하지 않는다.

- **다우기술 023590**: KRX KIND 2026-12-09 공개 투자설명서의 연결 포괄손익계산서 3개월 열로 직접 계산. 전년 동기 대비 매출 +103.03%, 영업이익 +1.71%, 연결 영업이익률 12.32%→6.17% (−6.15%p). 별도 누적 수치 및 연결 누적 수치와 혼합하지 않음. 같은 문서의 연결 누적 영업수익 구성에서 금융 99.15%, 비금융 전체 1.37%, 연결조정 −0.52%. 비금융 전체는 IT만을 뜻하지 않으며 IT 업종 강세를 그룹 성장에 그대로 귀속할 수 없다. 공개본 정정 이력 미확정이라 연구 참고로만 사용. [KIND 원문](https://kind.krx.co.kr/external/2026/12/09/000075/20261209000119/10601.htm)
- **시프트업 462870**: 11/10 회사 가결산 발표 표의 표시 기준으로 매출 −38.80%, 영업이익 −58.22%, 이익률 65.63%→44.80%. 당기 연결·전년 별도이므로 같은 회계 범위 성장률로 점수화하지 않았다. 당분기 니케·스텔라 블레이드 두 IP의 합산 매출 비중 89.24%로 실사업은 확인되나, 주가 업종 강세와 회사의 실적 성장을 동일시할 수 없다. [회사 IR](https://shiftup.co.kr/ir/ir.php?category=&code=ir&idx=513&ptype=view)
- 새로 확인된 실전 매수 후보 0. 새로운 차트 기준·위험 기준·승인 경로를 만들지 않았다. 기존 후보 밖의 56종목 전체에 대해 실적을 모두 읽거나 우량 성장주가 없다는 결론을 낸 것은 아니다.
- **전체시장 보완:** [OpenDART 재무정보 일괄다운로드](https://opendart.fss.or.kr/disclosureinfo/fnltt/dwld/main.do)에서 2026년 3분기 묶음의 검색 목록 표시를 찾았지만 공식 페이지 원본 접속(HTTP 503/브라우저 HTTP2 오류)으로 바이트는 확보하지 못했다. 회사별 공시 공개일·정정 이력이 함께 확인되는 경우만 당시 입력으로 사용한다. 이미 있는 가격 원본 재수집 없음.
- 기존 실행 49239957102 / Artifact 16728334657: https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/49239957102/artifacts/16728334657 . 이번 실행 결과와 코드는 아래에 별도로 보관. 기본 링크·소스 해시는 스크립트에 고정. PDF의 텍스트 추출은 pdftotext -layout 사용. 12/15 08:00 KST 이후 WORK 공식 정규장 원본 확보 시 고정계획과 글로비스 참고구간 그대로 후속 관측.

<details><summary>공식 문서 대조 수치 및 재현 코드</summary>

```json
{
  "cases": [
    {
      "code": "023590",
      "name": "다우기술",
      "native": null,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "context": {
        "sector": "IT 서비스",
        "rs": 6.590346888637566,
        "rs0": -5.901083656406481,
        "has_native_record": false
      },
      "finance": {
        "sales": [
          7036118471057,
          3465605560170
        ],
        "operating_income": [
          434096649331,
          426800645478
        ],
        "sales_yoy_pct": 103.02710013865091,
        "op_yoy_pct": 1.709464109368608,
        "margin_pct": 6.169547188789559,
        "old_margin_pct": 12.315326659882896,
        "margin_change_pp": -6.145779471093339,
        "all_growth_good": false
      },
      "publication": "2026-12-09",
      "source_scope": "KIND_PROSPECTUS_CONSOLIDATED_THREE_MONTHS_KRW_AS_PUBLISHED_CORRECTION_CHAIN_NOT_ATTESTED",
      "segment": {
        "financial_share_pct": 99.15,
        "non_financial_share_pct": 1.37,
        "adjustment_share_pct": -0.52,
        "period": "YTD_Q3",
        "non_financial_is_not_it_segment_only": true
      },
      "link": "https://kind.krx.co.kr/external/2026/12/09/000075/20261209000119/10601.htm",
      "entry_eligible": false,
      "trade_approved": false
    },
    {
      "code": "462870",
      "name": "시프트업",
      "native": null,
      "reasons": [
        "MAJOR_UP_STRUCTURE_NOT_CONFIRMED",
        "NO_FRESH_CONFIRMED_PATTERN"
      ],
      "context": {
        "sector": "IT 서비스",
        "rs": 1.527219131198343,
        "rs0": -3.3362899426015113,
        "has_native_record": false
      },
      "finance": {
        "sales": [
          46205,
          75499
        ],
        "operating_income": [
          20701,
          49548
        ],
        "sales_yoy_pct": -38.800513914091574,
        "op_yoy_pct": -58.22031161701784,
        "margin_pct": 44.80251055080619,
        "old_margin_pct": 65.62735930277222,
        "margin_change_pp": -20.824848751966034,
        "all_growth_good": false
      },
      "publication": "2026-11-10",
      "source_scope": "ISSUER_PRELIMINARY_3M_KRW_MILLIONS_CURRENT_CONSOLIDATED_PRIOR_STANDALONE_NOT_EQUAL_SCOPE",
      "segment": {
        "nikke_and_stellar_current_share_pct": 89.23925982036576,
        "prior_sales_scope": "standalone"
      },
      "link": "https://shiftup.co.kr/ir/ir.php?category=&code=ir&idx=513&ptype=view",
      "entry_eligible": false,
      "trade_approved": false
    }
  ],
  "verify_py": "\"\"\"Check historical official earnings for the two price-screen survivors outside the frozen pool.\"\"\"\nfrom pathlib import Path\nimport hashlib,json,re\nfrom datetime import date\nfrom lxml import html\ndef load(p,expected):\n b=Path(p).read_bytes()\n assert hashlib.sha256(b).hexdigest()==expected\n return b\nD=html.fromstring(load('daou-prospectus.htm','1bd71e6e97396cdb8a879b062a389e291675511aa5582b78f33ea2a7741f0c4c'))\nload('shiftup.pdf','85608e6f0cc53ab392a05434e23651541f8c61c18b7e6f5ad7b577bd6b10f769')\ndrows=[[x.text_content().strip() for x in tr.xpath('./td|./th')] for tr in D.xpath('//tr')]\ndef vals(label, marker):\n rr=[r for r in drows if r and r[0].startswith(label) and marker in r]\n assert len(rr)==1,(label,len(rr))\n return rr[0][1:]\nsales=vals('매출액 (주4,23,24)','7,036,118,471,057')\nop=vals('영업이익 (주4)','434,096,649,331')\ndef asint(x):return int(x.replace(',',''))\ndef choose(x):return [asint(x[0]),asint(x[2])]\nsectors=[r for r in drows if '금융사업부 합계' in r and '99.15%' in r]\nassert len(sectors)>=1\nt=Path('shiftup.txt').read_text()\ndef vals2(l):\n row=next(z for z in t.splitlines() if z.strip().startswith(l) and re.search(r'\\d{2},\\d{3}',z))\n digits=re.findall(r'\\d{2},\\d{3}',row)\n assert len(digits)==5\n return [asint(digits[-1]),asint(digits[0])]\ndef calc(s,o):\n assert min(s)>0 and min(o)>0\n return dict(sales=list(s),operating_income=list(o),sales_yoy_pct=100*(s[0]/s[1]-1),op_yoy_pct=100*(o[0]/o[1]-1),\n     margin_pct=100*o[0]/s[0],old_margin_pct=100*o[1]/s[1],margin_change_pp=100*(o[0]/s[0]-o[1]/s[1]),all_growth_good=s[0]>s[1] and o[0]>o[1] and o[0]*s[1]>o[1]*s[0])\nfunnel=json.loads(Path('../growth-first-1740/results.json').read_text())['result']['20261211']\nchart=json.loads(Path('../growth-first-1740/chart.json').read_text())['20261211']\nby={r['code']:r for r in funnel['topdown']}\ntarget={r['code']:r for r in chart['near_misses'] if not by[r['code']]['has_native_record']}\nassert set(target)=={'023590','462870'}\ndetails={\n '023590':dict(finance=calc(choose(sales),choose(op)),publication='2026-12-09',source_scope='KIND_PROSPECTUS_CONSOLIDATED_THREE_MONTHS_KRW_AS_PUBLISHED_CORRECTION_CHAIN_NOT_ATTESTED',segment=dict(financial_share_pct=99.15,non_financial_share_pct=1.37,adjustment_share_pct=-.52,period='YTD_Q3',non_financial_is_not_it_segment_only=True),link='https://kind.krx.co.kr/external/2026/12/09/000075/20261209000119/10601.htm'),\n '462870':dict(finance=calc(vals2('영업수익'),vals2('영업이익')),publication='2026-11-10',source_scope='ISSUER_PRELIMINARY_3M_KRW_MILLIONS_CURRENT_CONSOLIDATED_PRIOR_STANDALONE_NOT_EQUAL_SCOPE',segment=dict(nikke_and_stellar_current_share_pct=(35309+5924)/46205*100,prior_sales_scope='standalone'),link='https://shiftup.co.kr/ir/ir.php?category=&code=ir&idx=513&ptype=view')}\nout=[]\nfor c,v in details.items():\n assert date.fromisoformat(v['publication'])<date(2026,12,11)\n assert v['finance']['all_growth_good'] is False and target[c]['native'] is None\n out.append(dict(target[c],context={k:by[c][k] for k in ('sector','rs','rs0','has_native_record')},**v, entry_eligible=False, trade_approved=False))\nPath('result.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\\n')\nprint(json.dumps(out,ensure_ascii=False,indent=2))\n"
}
```
</details>
