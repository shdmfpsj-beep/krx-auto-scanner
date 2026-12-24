"""Read-only collaboration packet. No orders, network calls or production writes."""
import hashlib
import json
import re
import zipfile
import argparse

def digest(data):
    return hashlib.sha256(data).hexdigest()

def build(archive, day):
    if not re.fullmatch(r"[0-9]{8}", day):
        raise ValueError("INVALID_DAY")
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("DUPLICATE_ARCHIVE_PATH")
        raw = z.read(day + "/review.json")
        review = json.loads(raw)
        if review["asof"] != day or review["orders_enabled"] is not False or review["trade_approved"] is not False:
            raise ValueError("INVALID_REVIEW")
        picks = sorted([r for r in review["candidates"] if r["technical_rank"] or r["selected"]],
                       key=lambda r: (not r["selected"], r["technical_rank"] or 999, r["code"]))
        if len(picks)>10 or len({r["code"] for r in picks})!=len(picks):
            raise ValueError("INVALID_PICKS")
        if sum(bool(r["selected"]) for r in picks)!=review["stats"]["top"] or sum(bool(r["technical_rank"]) for r in picks)!=review["stats"]["technical_top"]:
            raise ValueError("COUNT_MISMATCH")
        photos=[]
        for r in picks:
            if not re.fullmatch(r"[0-9]{6}",r["code"]):
                raise ValueError("INVALID_CODE")
            match=[n for n in names if n.startswith(day+"/") and n.endswith("_"+r["code"]+".png")]
            if len(match)!=1:
                raise ValueError("PNG_MISMATCH")
            photos.append(digest(z.read(match[0])))
        receipts=[]
        for n in names:
            if not re.fullmatch(r"delivery/swing-charts/"+day+r"-[0-9a-f]{16}/(?:reconciled-retry/)?outcome\.json",n):
                continue
            outcome=json.loads(z.read(n))
            if outcome.get("status")!="DELIVERED":
                continue
            claim=json.loads(z.read(n.removesuffix("outcome.json")+"claim.json"))
            if claim.get("asof")==day and claim.get("review_sha256")==digest(raw) and claim.get("photos")==photos and outcome.get("photos")==len(photos):
                ids=outcome.get("message_ids",[])
                if len(ids)==max(1,len(photos)) and all(type(i) is int and i>0 for i in ids) and len(set(ids))==len(ids):
                    receipts.append(n)
        if len(receipts)!=1:
            raise ValueError("DELIVERY_NOT_UNIQUELY_VERIFIED")
        rows=[]
        for r in picks:
            matches=[a for a in review["audit"] if a["code"]==r["code"]]
            if len(matches)!=1:
                raise ValueError("AUDIT_MISMATCH")
            a=matches[0]
            if any(a.get(k)!=r.get(k) for k in ("total","selected","technical_rank")):
                raise ValueError("AUDIT_VALUE_MISMATCH")
            rows.append({k:a.get(k) for k in ("code","name","technical_rank","total","parts","selected","confirmed_entry","state","low","high","stop","risk_pct","targets")})
        return dict(schema="swing-crosscheck-v1",asof=day,expiry=review["expiry"],
                    review_sha256=digest(raw),packet_id=day+"-"+digest(raw)[:16],
                    formal_count=review["stats"]["top"],candidates=rows,
                    status="PENDING_INDEPENDENT_REVIEW",orders_enabled=False)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("day")
    args=p.parse_args()
    print(json.dumps(build(args.archive,args.day),ensure_ascii=False,allow_nan=False))
