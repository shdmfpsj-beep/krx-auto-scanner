# KRX raw-source recovery and direct manual retry

The operational workflow remains manually dispatched by the owner on main, with
blank `asof` and `operation_request_id`, `live_delivery=true`, `balanced`, and no
test send. No cron, automatic retry, order, signal math, financial threshold,
ledger or existing reservation is changed.

## Observed incident

- Main before this change: `a21f3b1b89cc205d076cf858c2d3a2cb115d2098`.
- Run `46145202937`, Artifact `15263223371`, SHA256
  `a81a83fbb31ce1cb2f50cc5c9b974799b4803d002062fc9345a15406678f63a5`:
  November 27 KOSPI 935 rows and KOSDAQ 1,836 rows, collected at
  2026-11-28 12:33:48/49 UTC. All 120 market/session raw responses and hashes
  are available for September 1 through November 27 (60 reference sessions).
- Run `46197645485`, Artifact `15284258434`, SHA256
  `e225ffc5af28c9e22a588307803f8b00ca102baceb27bbca85ba2b6eb38d7ff5`:
  both November 27 responses were `{"OutBlock_1":[]}` at
  2026-11-28 22:39:05/07 UTC. Their identical SHA256 is
  `82c0031bc13af348ac1e1304aca28f309632975110f2508534e93216791dfa90`.
- These captures do not contain HTTP status or API error fields. A successful
  urllib response path is known; an exact historical HTTP status and the KRX
  service's reason for returning empty data are not established. There is no
  evidence establishing Sunday maintenance, rate limiting, or a parser error.
- The old collector skipped the empty target and collected 60 older sessions.
  `TODAY_60_SESSION_SOURCE_INCOMPLETE` then failed correctly. Unconditional
  financial/delivery hooks read absent files and overwrote that first cause.

## Current behavior

1. The pinned reference calendar determines exactly 60 completed sessions ending
   on the requested target. KRX remains the first source. Both target markets
   are requested once; invalid/empty data is not retried. Only transient
   transport errors and temporary HTTP status codes get up to three attempts.
2. A source failure searches prior main operational artifacts. The whole ZIP
   must match GitHub's SHA256, and all 120 raw responses must match their
   per-response hashes, source URLs, markets, reported dates, row counts and
   required fields. Unsafe ZIP paths, duplicates and inconsistent prices fail.
   Only existing zero-turnover exclusions remain valid source rows.
3. Recovery reads raw responses only, into a new output directory. It never
   copies prior candidate/selection results or overwrites originals. The source
   manifest records `LIVE_KRX_API` or `VERIFIED_SAME_SESSION_ARCHIVE`, target,
   original run/Artifact/hash, exact sessions and validation details.
4. Without a verified source, the terminal state is `SOURCE_DATA_ERROR` with
   explicit unattempted receipts for all three channels. Selection, finance,
   chart and send steps are gated off. First error and diagnostics survive.
5. The direct owner manual retry path checks the same repository/main context,
   expiry, first attempt, complete run history, all channel reservations and
   completed prior jobs. It accepts only a verified financial zero-send HOLD,
   a source-stage failure with skipped send-step proof and blocked auxiliary
   channels, or a verified admission-only run. A generic ERROR does not qualify.
   Sent/partial/uncertain/expired/completed-CASH cases remain blocked.

Regular-session price certification and corporate-action certification remain
false. Coverage floors remain KOSPI >=500 and KOSDAQ >=800 for every session;
zero-turnover series and >35% discontinuities retain existing exclusions.

## Verification

`c3_source_recovery_regression.py` validates the actual success/failure ZIPs and
executes scenarios A-N. Normal-path transport is a replay of actual responses;
it is not described as a new live HTTP request. It recalculates the entire raw
market with the production collector, re-evaluates recorded official financial
responses and documents, renders current production cards, and exercises all
three delivery boundaries without network sends. Original expiry is retained.

Existing Balanced CI additionally runs the source/guard tests, the actual ZIP
regression, and a current KRX collection/archive-fallback probe. It retains
diagnostics even on failure. No operating receipt or ledger is written by CI.

The real main workflow and actual message IDs must still be checked after the
owner's direct dispatch. A dry run or green PR does not establish live delivery.
