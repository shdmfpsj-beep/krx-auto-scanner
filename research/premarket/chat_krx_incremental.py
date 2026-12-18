"""Isolated no-send incremental source experiment; pinned native archive only."""
import os, json
from pathlib import Path
from datetime import datetime, timezone
from c3_source_archive import ENDPOINTS, expected_sessions, LiveKRX, write
from recover_official_panel import inspect, continuity
from nextgen_resume_source import collect_resumed, approved_capture_start

def main():
    root=Path("evidence")
    day="20261217"
    prior="20261216"
    pin="8d434cb5aacc4dbc786b7dde86552e3fd63b73bc5d8993a1946924f08954f748"
    now=datetime.now(timezone.utc)
    if os.environ.get("GITHUB_REPOSITORY")!="shdmfpsj-beep/krx-auto-scanner" or os.environ.get("GITHUB_REF")!="refs/heads/work/chat-ultimate-handoff-20261214":
        raise ValueError("UNTRUSTED_EXECUTION")
    if now<approved_capture_start(day):
        raise ValueError("CAPTURE_TOO_EARLY")
    archive=Path("prior.zip")
    _, slots=inspect(archive,pin,"krx_source/",prior)
    old=expected_sessions(prior)
    days=expected_sessions(day)
    assert days[:-1]==old[1:]
    assert set(slots)=={(d,e) for d in old for e in ENDPOINTS.values()}
    assert all(v[4]<=now for v in slots.values())
    write(root/"preflight.json",dict(asof=day,reusable=118,missing=2,delivery_authorized=False))
    diagnostics={"requests":[]}
    def defer(_):
        raise ValueError("KRX_TRANSPORT_RETRY_DEFERRED")
    live=LiveKRX(os.environ.get("KRX_AUTH_KEY",""),root/"krx_live_attempt",diagnostics,pause=defer)
    complete=False
    try:
        payloads,proof=collect_resumed(day,root,[("complete",prior,pin,"17061928885",str(archive))],now,live)
        write(root/"continuity.json",{m:continuity(payloads[prior,e],payloads[day,e]) for m,e in ENDPOINTS.items()})
        complete=True
    finally:
        write(root/"transport.json",diagnostics)
        write(root/"receipt.json",dict(schema="C3_WORK_KRX_CHECKPOINT_V1",asof=day,status="COMPLETE" if complete else "PARTIAL",run_id=os.environ["GITHUB_RUN_ID"],run_attempt=os.environ["GITHUB_RUN_ATTEMPT"],delivery_authorized=False,regular_session_certified=False,corporate_actions_certified=False,trade_approved=False))
if __name__=="__main__":
    main()
