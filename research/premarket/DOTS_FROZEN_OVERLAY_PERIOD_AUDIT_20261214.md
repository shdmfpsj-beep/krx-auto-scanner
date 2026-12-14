# DOTS frozen real-market overlay audit | 2026-12-14

Verified chat run 49252880407 completed successfully at a8179441dd373ed9b006a615f2df2898ca8ef762. Result artifact 16734572474 lists SHA-256 6d32c988ee17a3231a4d545c391a1fd02fb3d5d9f581692aebd309136c961b6c. Independently reproduced locally from both pinned inputs, artifact 16728334657 replay new.json / SHA dcaa1b8d3b4f42c1b3fadea9770f7b5377427993b447692f763bb18aa1081bfb, and artifact 16614474159 evidence and pool / SHA fd4efab06b412088dc4010bc91674d2315cd48091104c121265e6fdb396b25be. No source collection or outbound delivery.

The finance builder reads cumulative DART fields. Side-by-side forensic comparison is separate and does not redefine eligibility: as-filed consolidated 3-month vs nine-month columns, same report receipt, KRW, and growth-positive = sales rising, operating profit positive and rising, margin improving. Coverage 22/22 paired; 7 pass both, 4 switch (3 to positive, 1 to negative). The quarter shows weakness for SeAH Besteel Holdings even when cumulative results appear positive. Use distinct labels and never count overlapping periods as independent evidence. For previous losses retain sign/turnaround rather than an invalid percent. This does not clear issuer risk or certify point-in-time data.

The 31-symbol output retained WATCH 15 / REVIEW 12 / EXCLUDED 4 and TOP 0. It cannot add names outside the baseline. The market-wide evidence remains 110 provisional matches / 2,770, with 48 initial lookup leads. The prior outside-pool research on Satrec Initiative and Shinsegae I&C is not a new fill, price target, or independent timing success; no new market-wide growth names were verified in this round. Actual returns and eligibility improvement not established. Waiting for WORK official regular-session Dec 14 inputs at or after Dec 15 08:00 KST. Keep the four fixed plans and Hyundai Glovis reference unchanged; separate observed bounds from actual fill and mature 5/10/20-day outcomes.

## Local hashes, shadow comparison and reproducer

Extract new.json from the pinned replay as replay.json, and analysis/pool.json and analysis/public_statement_evidence.json from the pinned finance archive as pool.json and evidence.json. Run the two CLI entrypoints pinned at a817944 with --asof 20261211 and corresponding --output growth.json / overlay.json. Then run the following reproducer. The two attachment artifacts retain distinct purposes: base replay versus after-the-fact score overlay.

```text
c797ddec4761aebdbac31bd5a9f7746d961d7a1ca01043651b40906ade315b17  growth.json
d6853c1ad1ad73c8fa7b84c1efe554ba0659c58479fbe65bb723e40a24d9a0c9  overlay.json
c15d6ea7fbd7eaf0d602c68dc3d4f6fe09c595c63a192e9ae921853732311c51  period_result.json
{
  "asof": "20261211",
  "decisions": {
    "REVIEW": 12,
    "EXCLUDED": 4,
    "WATCH": 15
  },
  "coverage": {
    "structure": 7,
    "growth": 22,
    "sector": 24,
    "turnover": 29,
    "relative_strength": 29
  },
  "completed_comparison": 22,
  "unknown": [],
  "both_positive": 7,
  "flips": [
    {
      "code": "001430",
      "name": "세아베스틸지주",
      "receipt": "20261116001409",
      "cumulative": {
        "sales_yoy": 13.23585624904473,
        "operating_profit_yoy": 17.660412712757157,
        "margin_delta_pp": 0.12540763133984528,
        "growth_positive": true
      },
      "quarter": {
        "sales_yoy": 14.085997072122215,
        "operating_profit_yoy": -46.43329900640014,
        "margin_delta_pp": -1.5443944777587986,
        "growth_positive": false
      }
    },
    {
      "code": "010170",
      "name": "대한광통신",
      "receipt": "20261113001249",
      "cumulative": {
        "sales_yoy": 30.155299758035948,
        "operating_profit_yoy": null,
        "margin_delta_pp": 14.812251455357908,
        "growth_positive": false
      },
      "quarter": {
        "sales_yoy": 39.26214935492529,
        "operating_profit_yoy": null,
        "margin_delta_pp": 20.347646715230166,
        "growth_positive": true
      }
    },
    {
      "code": "004100",
      "name": "태양금속",
      "receipt": "20261116001930",
      "cumulative": {
        "sales_yoy": -0.14431148546315553,
        "operating_profit_yoy": 49.08316613257073,
        "margin_delta_pp": 1.1976164037969057,
        "growth_positive": false
      },
      "quarter": {
        "sales_yoy": 0.21047079406490976,
        "operating_profit_yoy": 172.8116079558695,
        "margin_delta_pp": 2.802016623092168,
        "growth_positive": true
      }
    },
    {
      "code": "012750",
      "name": "에스원",
      "receipt": "20261116001584",
      "cumulative": {
        "sales_yoy": 0.38171685052472704,
        "operating_profit_yoy": -15.778184799276396,
        "margin_delta_pp": -1.3665695796517525,
        "growth_positive": false
      },
      "quarter": {
        "sales_yoy": 2.571909357294877,
        "operating_profit_yoy": 5.261144194778766,
        "margin_delta_pp": 0.2331064649954459,
        "growth_positive": true
      }
    }
  ],
  "scope": "OFFLINE_RESEARCH_NOT_APPROVED"
}

---REPRODUCER---
"""Shadow-only comparison on the preserved report scope; no candidate selection."""
import collections, json
from pathlib import Path
from chat_growth_evidence import build
def read(f):return json.loads(Path(f+'.json').read_text())
e=read('evidence'); a=read('replay'); b=read('overlay'); g=read('growth'); d='20261211'
assert build(e,d)==g
assert {r['code']:r['after'] for r in a['rows']}=={r['code']:r['decision'] for r in b['rows']}
by={r['code']:r for r in e['original_statements']}
labels={r['code']:r['name'] for r in b['rows']}
def comp(s,t,o,q):
 assert s>0 and t>0
 return {'sales_yoy':100*(s/t-1),'operating_profit_yoy':100*(o/q-1) if q>0 else None,'margin_delta_pp':100*(o/s-q/t),'growth_positive':s>t and o>max(q,0) and o*t>q*s}
def take(p,receipt,id,keys):
 rows=[z for z in p['list'] if z['account_id']==id and z['currency']=='KRW' and z['rcept_no']==receipt and z.get('sj_div') in ('IS','CIS')]
 assert len(rows)==1
 return [int(rows[0][k]) for k in keys]
comparable=[];missing=[]
for x in g['rows']:
 c=x['code'];p=by[c]['interim']['payload']
 def values(keys):
  return [n for k in ('ifrs-full_Revenue','dart_OperatingIncomeLoss') for n in take(p,x['receipt'],k,keys)]
 try:
  q=comp(*values(('thstrm_amount','frmtrm_q_amount')))
  y=comp(*values(('thstrm_add_amount','frmtrm_add_amount')))
 except (AssertionError,ValueError,KeyError,TypeError):
  missing.append(c);continue
 assert abs(y['sales_yoy']-x['sales_yoy']) < 1e-9
 comparable.append(dict(code=c,name=labels.get(c,c),receipt=x['receipt'],cumulative=y,quarter=q))
print(json.dumps(dict(asof=d,decisions=dict(collections.Counter(r['decision'] for r in b['rows'])),
coverage={k:sum(x['new_components'][k] is not None for x in b['rows']) for k in b['weights']},
completed_comparison=len(comparable),unknown=missing,
both_positive=sum(r['cumulative']['growth_positive'] and r['quarter']['growth_positive'] for r in comparable),
flips=[r for r in comparable if r['cumulative']['growth_positive']!=r['quarter']['growth_positive']],scope='OFFLINE_RESEARCH_NOT_APPROVED'),ensure_ascii=False,indent=2))
```
