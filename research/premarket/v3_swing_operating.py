"""Private daily integration for the approved swing score.

Use existing WORK classification and dated source evidence. This adapter only
calculates comparison points and copies chart observations; it cannot create
eligibility, plans, orders or delivery. Optional chart files are exact-date only.
"""
from v3_operating_approved import require, index, eligible, matching, sector_points
from ultimate_v3_confirmed_score import WEIGHTS as SOURCE_WEIGHTS
from ultimate_v3_swing_score import WEIGHTS, score, snapshot_score, observation50, chart_and_upside

def operating(snapshot, intake, handoff, pattern_gaps=None, watch_context=None):
    keys=("asof","source_artifact","source_sha256")
    require(all(snapshot[k]==intake[k] for k in keys),"wrong intake identity")
    require(intake["expected_weights"] in (SOURCE_WEIGHTS,WEIGHTS),"unknown intake contract")
    day,pin=snapshot["asof"],snapshot["source_sha256"]
    require((handoff["asof"],handoff["source_sha256"])==(day,pin),"wrong sector identity")
    require(all(d[k] is False for d in (snapshot,intake,handoff)
                for k in ("trade_approved","delivery_authorized")),"wrong research scope")
    raw=index(snapshot["candidate_disposition"]); peers=index(handoff["rows"]); inputs=index(intake["rows"])
    require(raw.keys()==inputs.keys() and peers.keys()<=raw.keys(),"wrong universe")
    focus=index(handoff.get("focus",[]))
    def observations(doc):
        if doc is None:return {}
        require(doc["asof"]==day and doc["raw_sha256"]==pin and doc["observation_only"] is True,"stale chart observations")
        return index(doc["rows"])
    gaps=observations(pattern_gaps); context=observations(watch_context)
    require(all(d.keys()<=raw.keys() for d in (focus,gaps,context)),"unknown chart code")
    rows=[]
    for c,row in raw.items():
        src=row.get("source_growth") or {}; matched=matching(src,row)
        s,basis=sector_points(inputs[c],peers.get(c,{}))
        formal=eligible(row,"structure",35) is not None
        result=snapshot_score(row,formal,eligible(row,"turnover",15),eligible(row,"relative_strength",5),s)
        points=result["components"]
        watch50=observation50(result) if row["bucket"]=="WATCH" else None
        ref=ref_up=ref_total=None
        chart_state="FORMAL_CHART_SCORE" if formal else "NO_CONFIRMED_GEOMETRY"
        g=src.get("reference_geometry") or {}
        if (row["bucket"]=="WATCH" and not formal and g and matched and
                src.get("close",row["close"])==row["close"] and
                g.get("expiry","")[:10].replace("-","")>=day):
            reference=dict(band=[g.get("low"),g.get("high")],stop=g.get("stop"),r1=g.get("r1"),
                 close=row["close"],price_state=src.get("native_state"),reasons=row.get("reasons",[]))
            chart,up=chart_and_upside(reference)
            if chart is not None:
                ref,ref_up=round(chart,3),round(up,3)
                chart_state="REFERENCE_CHART_ONLY"
                if watch50 is not None:ref_total=round(watch50+ref+ref_up,3)
        ob={}
        if c in gaps:
            ob["pattern"]={k:gaps[c].get(k) for k in ("direction","protected_low_active","pullback_state","pattern","plan_state","reasons")}
        if c in focus:
            ob["focus"]={k:focus[c].get(k) for k in ("engine_direction","engine_state","technical_scope","recovery_compression","lows_by_5_sessions")}
        if c in context:
            ob["watch_context"]={k:context[c].get(k) for k in ("engine_direction","trend_context","technical_gates")}
        # Existing finance evidence is reference only and never contributes points.
        f={}
        if matched:
            f={k:src.get(k) for k in ("source_url","receipt","score_period","quarterly","score_basis","official_statement_rows")
               if src.get(k) is not None}
        rows.append(dict(code=c,name=row["name"],bucket=row["bucket"],price_state=row.get("price_state"),
                points=points,missing=[k for k,v in points.items() if v is None],total=result["full_score"],
                observed_points=result["observed_points"],observed_weight=result["observed_weight"],
                watch_score_50=watch50,watch_rank_50=None,formal_score_rank=None,
                reference_chart=ref,reference_upside_reward_risk=ref_up,reference_total=ref_total,
                reference_only=ref is not None,reference_valid_until=g.get("expiry") if ref is not None else None,
                chart_state=chart_state,chart_observation=ob,sector_basis=basis,
                finance_reference=f,finance_reference_only=True,trade_approved=False,delivery_authorized=False))
    # A comparison rank is NOT a purchase priority: separate watch and formal scores.
    def rank(items,field,rankfield):
        ordered=sorted(items,key=lambda x:-x[field])
        for i,x in enumerate(ordered):
            x[rankfield]=ordered[i-1][rankfield] if i and x[field]==ordered[i-1][field] else i+1
        return len(ordered)
    n=rank((x for x in rows if x["bucket"]!="EXCLUDED" and x["total"] is not None),"total","formal_score_rank")
    w=rank((x for x in rows if x["watch_score_50"] is not None),"watch_score_50","watch_rank_50")
    return dict(**{k:snapshot[k] for k in keys},weights=dict(WEIGHTS),rows=rows,
         coverage={k:sum(x["points"][k] is not None for x in rows) for k in WEIGHTS},
         watch50=w,reference_count=sum(x["reference_total"] is not None for x in rows),
         ranked=n,decision=snapshot["decision"],top_count=len(snapshot["top"]),
         watch_with_chart_observation=sum(x["bucket"]=="WATCH" and bool(x["chart_observation"]) for x in rows),
         trade_approved=False,orders_enabled=False,delivery_authorized=False)
