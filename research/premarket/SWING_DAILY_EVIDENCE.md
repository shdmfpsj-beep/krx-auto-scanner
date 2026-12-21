# SWING pre-market daily evidence adapter (research branch)

This is the missing dated evidence producer for the private same-run bridge.
It does not alter C3, ranking, entry ranges, risk policy, weights or the sender.

* The authorized current KRX regular-market export (MDCSTAT015, historical
  date, whole market) and its actual browser download receipt are compared
  against all KOSPI/KOSDAQ raw OHLC, volume and turnover fields. Normalize
  KOSDAQ GLOBAL to KOSDAQ; exclude the out-of-scope KONEX market only.
* The authorized current KRX 12025 two-market sector ZIP is checked against
  every code, market, close and nonempty industry before use. The optional
  sector_pack() accepts authorized CSVs and recorded receipt metadata,
  preserving their hashes and receipt records. Do not fabricate provenance.
* The same-run current main commit must be pinned by the authorized caller.
  Read complete reservation inventory and ledger from that commit with git
  show; use existing recent_signals() to enforce the prior 20 sessions.
  Do not replace a missing ledger with an empty one or use a stale snapshot.
* Use the existing session_plan() for expiry. Build a dated technical-reference
  classification snapshot, retaining any supplied current veto observations;
  no assumed issuer clearance, no extra issuer research, no formal approval.
  Official roster verification is separate from reviewed sector leadership.
* DailyEvidence stores private evidence ZIP before returning the current
  request; all hashes link to the exact newly staged source. The previous
  result ZIP now includes the finalized request for the next session.

## Wire into approved private runner, not public workflow artifacts

```python
from swing_daily_evidence import DailyEvidence, history_from_checkout, restore_request
from swing_private_handoff import run_new_session
from c3_top5_session_policy import session_plan

producer = DailyEvidence(
    previous_request=verified_previous_request,
    read_previous=read_verified_private_input,
    store=approved_private_store,
    session_csv=actual_regular_export_bytes,
    session_receipt=actual_regular_receipt_bytes,
    sector_zip=actual_two_market_sector_zip,
    history_reader=lambda dates, day, now: history_from_checkout(
        main_readonly_checkout, current_verified_main_sha, dates, day, now),
    session_plan=session_plan,
    now=runner_kst_clock,
    disposition=existing_current_dated_disposition_or_none,
)
receipt = run_new_session(
    prior=verified_prior_market_zip, prior_sha=verified_prior_hash,
    raw_delta=two_new_market_raw_responses_zip, delta_sha=delta_hash,
    day=expected_asof, build_verified_request=producer,
    private_baseline=trusted_baseline,
    download=producer.download, fetch=read_verified_historical_artifact,
    store=approved_private_store, now=runner_kst_clock)
```

Add date-specific private SWING_EVIDENCE and SWING_RESULT slots (plus existing
RAW, SOURCE, MARKET and PNG slots) only through separately approved storage
configuration. No actual credential permission, network collection or
Telegram sending was performed in this development task. A successful
local private-store simulation is not a live Google Drive write receipt.
The exact next date must be collected by the existing authorized source
and evidence producers; missing evidence is DATA_PENDING, not CASH.

## Tests

```sh
PYTHONPATH=scripts:research/premarket python -m unittest discover \
 -s research/premarket -p test_swing_daily_evidence.py -v
```

Three tests exercise wrong-date/hash denial, genuine duplicate-history function,
daily request and native producer, and one full same-run synthetic execution
through real C3, official-session/sector join, SWING pool, renderer and
private-local storage/readback. Only the synthetic calendar and fixture
trust-anchor digest are patched in the full test; the release pin remains
unchanged. Synthetic no-pattern universe yields no forced candidates.

Independent saved-data replay (20261218, simulated 20261221 08:00) used
original raw SHA deeca45fc255e3997669fd2f1b697a9346b28d449d5a3e12c49b8a2a0a2e1988
and genuine archived session/industry evidence: 2,772 regular-market rows
and 2,772 industry rows matched. Genuine native producer and existing SWING
pool yielded 2,536 valid series, 16 technical eligible, 5 technical cards,
0 formal approvals, 0 sends. The existing weekly function produced 16 weeks;
the 5 PNGs survived private-local ZIP readback. This was a historical replay,
not fresh 20261221 data or a production send.
