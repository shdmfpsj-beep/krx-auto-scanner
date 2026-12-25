# GLOBAL CATALYST V2 independent operating connections

Only research/global-catalyst-v2-20261225 is changed. SWING and V1 operating
workflows, rankings, weights, trading rules, schedules and private originals
remain unchanged. No automatic orders or paid API. No private candidate data
in public CI.

## New connections

- `catalyst_v2_source_intake.py`: uses existing authenticated read-only GitHub
  Actions GET interface via gh. Finds exact existing macro and morning GDELT
  workflow artifacts for the intended KST date, and existing evening RSS
  within 72 hours. Requires completed run, repository/branch binding, immutable
  ZIP digest, actual artifact availability by 08:35 and internal timestamp.
  Source status is background only; DART still needs genuine private
  timestamped input. Does not rerun collectors. The 2026-12-25 holiday check
  verified RSS Artifact 17795916054 (99 observations, background only),
  GDELT Artifact 17819339521 after cutoff; macro missing and DART not supplied.
  Actions 51714567976, job 159866394984, new tests 5/5.
- `catalyst_v2_prepare_daily.py`: private single-day entrypoint:
  `python research/premarket/catalyst_v2_prepare_daily.py --archive /private/SWING_RESULTS_DAILY.zip --asof YYYYMMDD --trade-day YYYYMMDD --private-root /private/v2`.
  Requires existing archive + matching original receipt, current day and
  authenticated source reads. Writes date-keyed immutable freeze and
  catalyst_v2_YYYYMMDD.json once. If already frozen, no new collection.
  Check before 09:00 for prospective measurement; late freeze is not prospective.
- `catalyst_v2_day.py`: separate daily post/read/finalize and delivery callback
  coordinator. V1 must be independently DELIVERED before new V2 collaboration;
  20-minute reply window, original app identity/fingerprint, exact TOP5 code
  set, bounded V1 reader reuse, edited/missing replies remain unverified.
  Later V1 and V2 receipts and GPT local deterministic summary are kept
  separately from immutable preopen report and cannot change its score/tags.
  Requires proper authenticated external callbacks and separate actual send
  approval. Date-level durable exclusive claims block duplicate or ambiguous
  post/send even after process restart. Linux private persistent directory on
  ONE serialized writer, not a distributed atomic Drive synchronization proof.
  No default network or live external calls. Zero observations: no extra send.
- `catalyst_v2_source_proof.py`: independently authenticated reviewer binds
  exact original and official issuer content bytes/hashes, archived availability,
  publication and expiry, exact source excerpts, issuer code and business
  relationship. The independent reviewer must actually inspect original
  content; this code only proves input binding, not authenticity of an
  untrusted claim or independent semantic truth by itself. Unavailable evidence
  stays UNKNOWN. Successful bound rows use existing prepare(evidence=...) input
  contract; no later claim rewrites an already frozen report.
- `catalyst_v2_certified_closes.py`: original daily raw and regular-session ZIPs
  must match complete issuer OHLC/volume/value, receipt/time/market, panel
  archive SHA plus member hashes, and existing ordered sessions. Reuses
  c3_source_archive.check_rows. No new KRX fetch. Existing outcome ledger
  records only 1/3/5/10-session close-to-close measures, not realized returns.
  New producer proof required; legacy receipt lacking timestamps/source/count
  rejected rather than guessing. Requires a prospective freeze.
  `PYTHONPATH=scripts python research/premarket/catalyst_v2_certified_closes.py --freeze /private/v2/TRADE_DATE/freeze.json --panel /private/panel.zip --panel-sha256 VERIFIED_SHA256 --pairs /private/pairs.json --output /private/new-outcome.json`.
  Pairs maps basis-day strings to [original raw delta ZIP, regular-session ZIP].
  Supply prior ledger for immutable accumulation via --prior. Actual future
  prices and private source data not available in CI.

## Actual vs pending

Source intake exercised existing public archive records in the holiday-day
read-only run (not actual market analysis). New day/close adapter Actions
51715004823, job 159867831943, 9/9 new synthetic tests; prior 20 tests not
repeated. Actual live preopen freeze requires SWING archive/receipt; original
content and issuer review need genuine sources; external AI calls, durable
private production writer, Telegram callback and future certified outcomes
are NOT live-verified. No additional Slack post/Telegram send this work.
Keep V1 and SWING schedule unchanged. Any first V2 live test/operating schedule
or real Telegram sending requires separate user approval. A late-in-day report
is replay-only, not a prospective baseline.
