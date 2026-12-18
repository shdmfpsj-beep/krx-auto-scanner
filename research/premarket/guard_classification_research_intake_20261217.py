"""Research-only export. Does not run classification, send, or place orders."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

INTAKE_SHA = "915108e117885bcc5c12fe380f8b1dc23390e0b5af699873b29cab49e3aec930"
CANONICAL_SHA = "b94fec4195a03b9ef5d042a43e91d154934ba3386b0b2511706f085ce16af616"
SOURCE_SHA = "cf473f2b64e016a1533e0007df89b028cf567a1bada96ec1d1257cd286728a68"
TECHNICAL_SHA = "74e5b760517d91ef526684adb7d72c279f974808d00bbc1aa235f4012f1099d3"
DAY = "20261217"
EXPIRY = "2026-12-18T15:30:00+09:00"
WEIGHTS = dict(chart=35,growth=25,sector=20,turnover=15,relative_strength=5)
PRICE_KEYS = ("entry","stop","r1","r2","entry_valid_until")
AUTH_KEYS = ("trade_approved","approved","delivery_authorized")

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def validate_node(row, label):
    require(all(k not in row or row[k] is False for k in AUTH_KEYS), label + " approval")
    require(all(row.get(k) is None for k in PRICE_KEYS), label + " executable price")
    require(row.get("sector_score") is None, label + " sector score")

def index(rows):
    out={row["code"]:row for row in rows}
    require(len(rows)==len(out)==31, "31 unique codes")
    return out

def normalize(i,c):
    for x in (i,c):
        require(x["asof"]==DAY and x["source_sha256"]==SOURCE_SHA, "wrong source or day")
        require(x["decision"]=="HOLD" and x["trade_approved"] is False and x["delivery_authorized"] is False, "not research hold")
    require(i["classification_executed"] is False and i["technical_sha256"]==TECHNICAL_SHA, "technical scope")
    require(c["weights"]==WEIGHTS and c["research_only"] is True and c["sector_score_state"]=="DATA_PENDING", "canonical scope")
    left,right=index(i["rows"]),index(c["rows"])
    require(left.keys()==right.keys(), "code set")
    out=[]
    for k in sorted(left):
        src, canon=left[k],right[k]
        validate_node(src,"input row")
        validate_node(canon,"canonical")
        j=src["join"]
        validate_node(j,"join")
        require(j["code"]==k and j["operating_state"]=="HOLD" and j["research_only"] is True, "join scope")
        require(j["growth_score"]==canon["finance"]["score"], "growth mismatch")
        g=src["growth"]
        if g is not None:
            validate_node(g,"growth")
            require(g["code"]==k and g["score"]==canon["finance"]["score"], "growth scope")
        # Native technical geometry is intentionally not an executable-price source.
        hist=canon["historical_reference_only"]
        if hist is not None:
            require(hist["expiry"]==EXPIRY and hist["verified_risk_pct"]<=5, "historical scope")
            hist={p:hist[p] for p in ("low","high","stop","r1","r2","expiry","verified_risk_pct","verified_r1_headroom_pct")}
        out.append(dict(code=k,name=canon["name"],close=src["close"],growth_score=canon["finance"]["score"],
          finance_status=canon["finance"]["status"],official_sector="DATA_PENDING",sector_score=None,
          technical_state=canon["technical_state"],weekly_context=canon["weekly_context"],vcp=canon["vcp"],
          turnover_lead_verified=canon["turnover_lead_verified"],relative_strength_20_pp=canon["relative_strength_20_pp"],
          historical_reference_state=canon["historical_reference_state"],historical_reference_only=hist,
          entry=None,stop=None,r1=None,r2=None,trade_approved=False,delivery_authorized=False))
    return dict(schema="DOTS_DEC17_CLASSIFICATION_RESEARCH_HANDOFF_V1",asof=DAY,source_sha256=SOURCE_SHA,
        source_artifact=17200497416,technical_artifact=17206736553,intake_artifact=17223091012,
        intake_sha256=INTAKE_SHA,canonical_sha256=CANONICAL_SHA,weights=WEIGHTS,
        rows=out,decision="HOLD",classification_executed=False,research_only=True,
        trade_approved=False,delivery_authorized=False,regular_session_certified=False,sector_score_state="DATA_PENDING",
        performance_5_10_20="NOT_MATURED",reference_only_count=sum(r["historical_reference_only"] is not None for r in out),
        fresh_entry_count=0,validation={"available_negative_semantic_cases":8})

def test(i,c):
    trials=[
      ("wrong day",lambda a,b: a.update(asof="20261216")),
      ("duplicate code",lambda a,b: a["rows"].append(a["rows"][0])),
      ("nested sector",lambda a,b: a["rows"][0]["join"].update(sector_score=20)),
      ("nested approval",lambda a,b: a["rows"][0]["join"].update(trade_approved=True)),
      ("expired promoted",lambda a,b: a["rows"][0]["join"].update(entry={"low":28050,"high":28550})),
      ("growth mismatch",lambda a,b: a["rows"][0]["join"].update(growth_score=25)),
      ("changed weights",lambda a,b: b["weights"].update(sector=0)),
      ("missing expiry",lambda a,b: b["rows"][0]["historical_reference_only"].update(expiry=None)),
    ]
    for name,change in trials:
        a,b=deepcopy(i),deepcopy(c)
        change(a,b)
        try:
            normalize(a,b)
        except ValueError:
            continue
        raise AssertionError(name)
    return len(trials)

def main():
    p=argparse.ArgumentParser()
    for x in ("intake","canonical","output"):
        p.add_argument(x,type=Path)
    p.add_argument("--test",action="store_true")
    a=p.parse_args()
    inputs=[a.intake.read_bytes(),a.canonical.read_bytes()]
    require([hashlib.sha256(x).hexdigest() for x in inputs]==[INTAKE_SHA,CANONICAL_SHA],"input SHA-256 mismatch")
    i,c=map(json.loads,inputs)
    result=normalize(i,c)
    if a.test:
        print(f"{test(i,c)} negative tests passed")
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(f"{len(result['rows'])} rows; HOLD; not classified or approved")

if __name__=="__main__":
    main()
