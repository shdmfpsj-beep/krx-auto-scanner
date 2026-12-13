"""No-network DOTS audit. Pass the exact WORK research/premarket directory."""
import ast
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

def functions(path, names, scope):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    bodies = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in names]
    assert {f.name for f in bodies} == set(names)
    exec(compile(ast.Module(body=bodies, type_ignores=[]), str(path), "exec"), scope)

def audit(folder):
    pscope = dict(datetime=datetime, re=re)
    functions(folder / "work_krx_provenance.py", {"reuse_annual"}, pscope)
    field_name = next(x for x in ast.parse((folder / "work_krx_provenance.py").read_text()).body
                      if isinstance(x, ast.Assign) and any(getattr(t,"id","") == "FIELDS" for t in x.targets))
    provenance = ModuleType("work_krx_provenance")
    provenance.FIELDS = ast.literal_eval(field_name.value)
    prior_module = sys.modules.get(provenance.__name__)
    sys.modules[provenance.__name__] = provenance
    scope = dict(datetime=datetime, KST=KST, sha256=sha256, json=json, re=re)
    try:
        functions(folder / "work_krx_evidence.py",
                  {"check", "original", "historical_prices", "market_documents"}, scope)
        dates = ["20261210", "20261211"]
        dates_claim = None
        with TemporaryDirectory() as td:
            p=Path(td)
            pin="b"*64
            day=dates[-1]
            obs="2026-12-12T08:30:00+09:00"
            cutoff=datetime.fromisoformat("2026-12-14T08:01:00+09:00")
            csv=("종목코드,시장구분,시가,고가,저가,종가,거래량,거래대금\n"
                 "000001,KOSPI,9,11,8,10,3,30\n"
                 "0126Z0,KOSDAQ,9,11,8,10,4,40\n").encode()
            (p/"session.csv").write_bytes(csv)
            ticket=dict(screenId="MDCSTAT015",trdDd=day,mktId="ALL",share="1",money="1",
                        observed_at=obs,sha256=sha256(csv).hexdigest())
            ticket_bytes=json.dumps(ticket).encode()
            ticket_hash=sha256(ticket_bytes).hexdigest()
            (p/ticket_hash).write_bytes(ticket_bytes)
            manifest=dict(asof=day,price_set=pin,session=dict(
                format="MDCSTAT015_CSV",asof=day,market_scope=["KOSPI","KOSDAQ"],complete=True,
                observed_at=obs,sha256=ticket["sha256"],download_receipt_sha256=ticket_hash,
                url="https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015"))
            (p/"manifest.json").write_text(json.dumps(manifest))
            raw={"000001":("KOSPI",10),"0126Z0":("KOSDAQ",10)}
            ohlc={c:dict(ISU_CD=c,BAS_DD=day,MKT_NM=m,TDD_OPNPRC="9",TDD_HGPRC="11",
                         TDD_LWPRC="8",TDD_CLSPRC="10",ACC_TRDVOL=q,ACC_TRDVAL=v)
                  for (c,(m,_)),q,v in zip(raw.items(), ("3","4"), ("30","40"))}
            got=scope["market_documents"](p,day,pin,raw,cutoff,ohlc=ohlc,dates=dates)
            assert got["session"] is True and got["export"]["day"]==day and not got["rights"]
            dates_claim=got["export"]["day"]
        # Distinct stale year check; the archived table is only a past observation.
        code, corp = "000001", "00000001"
        annual_id, interim_id = "20250324000001", "20261114000001"
        archive={code:dict(receipt=annual_id,corp_code=corp,division="CFS",fiscal_year=2024,
                           observed_at="2025-03-24T09:00:00+09:00")}
        meta=dict(corp_code=corp,statement_division="CFS",fiscal_year="2026",receipt=interim_id,source_sha256="f"*64)
        index={"dart_"+code:(dict(corp_code=corp,bgn_de="20250101",last_reprt_at="N",pblntf_ty="A"),
                dict(status="000",total_page=1,page_no=1,total_count=1,list=[dict(rcept_no=annual_id,
                rcept_dt="20250324",stock_code=code,corp_code=corp,report_nm="사업보고서 (2024.12)")]),
                "2026-12-14T08:00:00+09:00")}
        chain=dict(eligible=True,receipt=interim_id,statement_hash=meta["source_sha256"])
        assert pscope["reuse_annual"](archive,code,meta,chain,index,cutoff) is None
        return dict(csv_scope_actual=dates_claim,csv_session_boolean=got["session"],
                    older_window_sessions_not_compared=dates[:-1], stale_annual_rejected=True,
                    actual_approval_or_fill=False, fixtures="SYNTHETIC_ONLY")
    finally:
        if prior_module is None:
            sys.modules.pop(provenance.__name__,None)
        else:
            sys.modules[provenance.__name__]=prior_module

if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])),ensure_ascii=False,indent=2))
