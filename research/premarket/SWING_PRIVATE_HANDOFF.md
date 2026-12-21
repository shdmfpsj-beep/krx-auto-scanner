# SWING private same-run handoff (review only)

This branch adds a narrowly scoped bridge, not a new strategy or public data
export. It is based on the approved SWING code at `7a6f8fb9b69ceb15553fec6eb0a56bf4bbb68f9f`.
The current operating workflow, source credentials, score formulas, price
rules, Telegram sender, reservations and main/WORK/integration refs are unchanged.

## Integration point

Call `run_new_session` in the authorized private runner after the original
KRX producer has captured both new market responses. Pass **actual** bytes and
their pinned SHA-256, no reconstructed substitute. For 20261221 the date gate
is 20261222 08:00 KST.

1. `stage_source` verifies the prior 60 sessions and both new responses. It
   persists the raw delta first, then deterministic private 120-member source
   archive (118 existing members + 2 new members). It does not issue a regular
   session certificate, approval or operational outcome.
2. `build_verified_request(source, day)` is the integration callback to the
   existing evidence producer. It must return a genuine dated request whose
   last delta pins the SHA of this exact source; the session/sector ZIPs and
   dated snapshot (including verified 20-session duplicate history and expiry)
   must already be available to `download(name)`. Do not use the old issuer
   snapshot, guess expiry, create fictitious artifact IDs or invent a certificate.
   Missing input stops here as DATA_PENDING; the source remains stored.
3. `build_private_market` invokes the existing native C3 normalize/build
   functions. It copies verified duplicate and expiry fields, and writes a
   technical-stage-only outcome (no trade approval, no delivery).
4. `complete_daily` checks all 120 raw members match; runs the existing
   official sector increment, SWING scan/pool, weekly extension and PNG preview;
   and privately saves the PNG ZIP plus HTML/JSON/receipt ZIP in the same
   invocation. No sender is invoked. Genuine zero eligible candidates yield
   zero PNGs, not a fabricated TOP5. Missing evidence is not CASH.
5. The optional private weekly input resolver accepts dated, hash-checked
   archived market ZIPs from the private store. Public historical artifact
   lookup retains the existing path and algorithm.

Public CI logs may show date, aggregate status and counts only. Do not publish
the raw archive, results, private IDs, tokens or receipt to the public repository.
For private input data, keep using the approved Drive reader. The optional
`PinnedDriveStore` only fills owner-precreated private slots after checking file
ID/hash, owner/writer ACL, an empty template hash, and read-back. It never
creates files or changes sharing. Callers must supply short-lived tokens,
private slot configuration and serial execution; this branch does not grant
or test live write permission. Separate approval is required for any changes
to authentication, operating workflow or actual Telegram sends.

Required date-specific slot names:
- SWING_RAW_YYYYMMDD.zip
- SWING_SOURCE_YYYYMMDD.zip
- SWING_MARKET_YYYYMMDD.zip
- SWING_PNG_YYYYMMDD.zip
- SWING_RESULT_YYYYMMDD.zip

If the existing approved raw slot is already populated, use precisely those
stored bytes. Different bytes are rejected, not overwritten. Result ZIP
includes a receipt and the actual HTML/JSON and checksum list. PNGs are
preserved before the temporary renderer directory is closed. A prior market
or resulting private archive can be read for subsequent dates; historic
artifact IDs are not fabricated.

Minimal call pattern in the private runner:

```python
from swing_private_handoff import run_new_session
receipt = run_new_session(
    prior=verified_prior_market_zip,
    prior_sha=known_prior_sha256,
    raw_delta=actual_captured_two_market_zip,
    delta_sha=actual_delta_sha256,
    day=expected_asof,
    build_verified_request=existing_verified_request_producer,
    private_baseline=existing_private_baseline_zip,
    download=existing_private_input_reader,
    fetch=existing_historical_artifact_reader,
    store=approved_private_store,
)
```

The writer, reader and official day-evidence producer are injected, not
provisioned by this code. In particular, successful raw-price collection alone
does NOT prove matching industry classification, regular-session status or
the current duplicate scope. Without those inputs the new-day preview remains
pending and cannot be presented as complete. This branch is a no-send review
implementation and is not the smartphone operating workflow.

## Reproduction

From repository root with Python scripts and research modules on PYTHONPATH:

```sh
PYTHONPATH=scripts:research/premarket python -m unittest discover \
  -s research/premarket -p test_swing_private_handoff.py -v
```

Synthetic market-sized fixtures exercise real C3 row validation, date and
source hashes, 118+2 exact-member preservation, no-write before 08:00, no
overwrite, ACL rejection, actual callback ordering, no-send and retention of
raw files when approval evidence is missing. External producers and renderer
are mocked in orchestration unit tests; a separate real native producer smoke
test passes 1,300 synthetic symbols with all 120 raw members byte-identical; no live source collection or real
Drive upload is performed. New trading-day acceptance still requires a real
authenticated producer, the authorized private slots and user-approved
operating integration. Telegram receipt is an independent milestone.
