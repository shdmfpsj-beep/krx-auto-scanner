"""Use approved V3 score functions on existing private inputs, not new data.

Drop-in operating(snapshot,intake,handoff) plus optional same-date existing
pattern_gaps and watch_context. This is a score/display adapter only:
classification, prices, TOP permission and absence of trades stay unchanged.
"""
from math import isclose
import re
from ultimate_v3_confirmed_score import (
    WEIGHTS, finite, finance_components, structure_points, summarize
)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def index(rows):
    out={}
    for r in rows:
        require(r["code"] not in out, "duplicate code")
        out[r["code"]]=r
    return out

def eligible(row, key, cap):
    cell=(row.get("score_input") or {}).get(key) or {}
    v=cell.get("ranking")
    if v is None or cell.get("reason")!="ELIGIBLE_INPUT":
        return None
    require(finite(v) and 0<=v<=cap, "invalid legacy component")
    return v

def matching(src, row):
    return src.get("code")==row["code"] or (
        src.get("code") is None and src.get("status")=="MATCH"
        and src.get("source_url")=="https://dart.fss.or.kr/dsaf001/main.do?rcpNo="+str(src.get("receipt")))

def quarter_inputs(src, day):
    doc=src.get("official_statement_rows") or {}
    if (not src.get("source_url") or not re.fullmatch("[0-9]{14}",str(src.get("receipt")))
        or str(src["receipt"])[:8]>day or doc.get("scope") not in ("CFS","OFS")
        or not re.fullmatch("[0-9a-f]{64}",str(doc.get("payload_sha256")))
        or (doc.get("period_order") or [])[:2]!=["q3_current","q3_prior"]):
        return {}
    sales_rows=doc.get("sales_krw") or []; profit_rows=doc.get("operating_profit_krw") or []
    if len(sales_rows)<2 or len(profit_rows)<2:return {}
    a,b=sales_rows[:2]; c,d=profit_rows[:2]
    if not all(finite(v) for v in (a,b,c,d)) or min(a,b)<=0:
        return {}
    sales=100*(a-b)/b
    op=100*(c-d)/d if d>0 else None
    margin=100*c/a
    delta=margin-100*d/b
    for k,v in (("sales_yoy_pct",sales),("operating_profit_yoy_pct",op),("op_margin_pct",margin)):
        q=src.get("quarterly") or {}
        if k in q and v is not None and (not finite(q[k]) or not isclose(q[k],v,abs_tol=.005)):
            return {}
    return dict(sales_yoy_pct=sales,op_yoy_pct=op,operating_profit_krw=c,
                operating_profit_prior_krw=d,margin_pct=margin,margin_yoy_pp=delta,
                state="TURNAROUND_REPORTED" if c>0>=d else None)

def sector_points(evidence, peer):
    s=evidence.get("sector_input")
    if s is not None:
        require(s["code"]==evidence["code"] and s.get("official") is True
                and type(s.get("sector_evidence")) is bool and s.get("basis")
                and s.get("source_url","").startswith("https://")
                and evidence.get("peer_coverage")=="VERIFIED_DATED_ROSTER", "invalid reviewed sector input")
        if s["sector_evidence"] is False:
            return 0,"REVIEWED_NOT_LEADING"
        require(evidence.get("business_relationship_verified") is True
                and peer.get("multi_window_leading") is True, "unverified sector leadership")
        return 15,"REVIEWED_LEADING_BUSINESS"
    if peer.get("peer_coverage")=="VERIFIED_DATED_ROSTER" and peer.get("multi_window_leading") is False and peer.get("krx_industry"):
        return 0,"DATED_PEER_NOT_LEADING"
    return None,"DATA_PENDING"

def operating(snapshot,intake,handoff,pattern_gaps=None,watch_context=None):
    require(intake["expected_weights"]==WEIGHTS,"wrong approved weights")
    keys=("asof","source_artifact","source_sha256")
    require(all(snapshot[k]==intake[k] for k in keys),"wrong intake source")
    day,pin=snapshot["asof"],snapshot["source_sha256"]
    require((handoff["asof"],handoff["source_sha256"])==(day,pin),"wrong sector source")
    require(all(doc[k] is False for doc in (snapshot,intake,handoff)
                for k in ("trade_approved","delivery_authorized")),"wrong research scope")
    raw=index(snapshot["candidate_disposition"]); by=index(intake["rows"]); peers=index(handoff["rows"])
    require(raw.keys()==by.keys() and peers.keys()<=raw.keys(),"wrong universe")
    focus=index(handoff.get("focus",[]))
    def existing(doc):
        if doc is None:return {}
        require(doc["asof"]==day and doc["raw_sha256"]==pin and doc["observation_only"] is True,"wrong chart scope")
        return index(doc["rows"])
    gaps=existing(pattern_gaps); context=existing(watch_context)
    require(all(x.keys()<=raw.keys() for x in (focus,gaps,context)),"unknown chart code")
    rows=[]
    for c,row in raw.items():
        src=row.get("source_growth") or {}; matched=matching(src,row)
        q=quarter_inputs(src,day) if matched else {}
        growth,profit=finance_components(q)
        t=eligible(row,"turnover",15); r=eligible(row,"relative_strength",5)
        sector,basis=sector_points(by[c],peers.get(c,{}))
        p=summarize(dict(structure=eligible(row,"structure",35),growth=growth,
              profitability=profit,sector=sector,
              turnover_relative_strength=None if t is None or r is None else (t+r)/4))
        points=p["components"]
        watch65=ref=ref_total=None
        chart_state="NO_CONFIRMED_GEOMETRY" if points["structure"] is None else "FORMAL_CHART_SCORE"
        g=src.get("reference_geometry") or {}
        if row["bucket"]=="WATCH":
            if all(points[k] is not None for k in WEIGHTS if k!="structure"):
                watch65=round(sum(points[k] for k in WEIGHTS if k!="structure"),3)
            if points["structure"] is None and g and matched and src.get("close",row["close"])==row["close"] and g.get("expiry","")[:10].replace("-","")>=day:
                v=structure_points(dict(band=[g.get("low"),g.get("high")],stop=g.get("stop"),
                    r1=g.get("r1"),close=row["close"],price_state=src.get("native_state"),reasons=row.get("reasons",[])))
                if v is not None:
                    ref=round(v,3); chart_state="REFERENCE_CHART_ONLY"
                    if watch65 is not None:ref_total=round(watch65+ref,3)
        # Observations are copied from the existing analysis, never converted to entry prices/scores.
        obs={}
        if c in gaps:
            ob=gaps[c]
            obs["pattern"]={k:ob.get(k) for k in ("direction","protected_low_active","pullback_state","pattern","plan_state","reasons")}
        if c in focus:
            ob=focus[c]
            obs["focus"]={k:ob.get(k) for k in ("engine_direction","engine_state","technical_scope","recovery_compression","lows_by_5_sessions")}
        if c in context:
            ob=context[c]
            obs["watch_context"]={k:ob.get(k) for k in ("engine_direction","trend_context","technical_gates")}
        rows.append(dict(code=c,name=row["name"],bucket=row["bucket"],quarter_margin_pct=q.get("margin_pct"),
            points=points,missing=[k for k,v in points.items() if v is None],total=p["full_score"],
            rank=None,watch_score_65=watch65,reference_chart=ref,reference_total=ref_total,
            chart_state=chart_state,chart_observation=obs,sector_basis=basis,
            reference_valid_until=g.get("expiry") if ref is not None else None,
            reference_only=ref is not None,
            trade_approved=False,delivery_authorized=False))
    ranked=sorted((x for x in rows if x["total"] is not None and x["bucket"]!="EXCLUDED"),key=lambda x:-x["total"])
    for i,x in enumerate(ranked):
        x["rank"]=ranked[i-1]["rank"] if i and ranked[i-1]["total"]==x["total"] else i+1
    return dict(**{k:snapshot[k] for k in keys},weights=dict(WEIGHTS),rows=rows,
        coverage={k:sum(x["points"][k] is not None for x in rows) for k in WEIGHTS},
        watch65=sum(x["watch_score_65"] is not None for x in rows),
        reference_count=sum(x["reference_total"] is not None for x in rows),
        ranked=len(ranked),decision=snapshot["decision"],top_count=len(snapshot["top"]),
        watch_with_chart_observation=sum(x["bucket"]=="WATCH" and bool(x["chart_observation"]) for x in rows),
        trade_approved=False,orders_enabled=False,delivery_authorized=False)
