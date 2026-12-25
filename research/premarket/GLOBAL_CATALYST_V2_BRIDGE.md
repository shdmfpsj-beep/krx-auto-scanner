# GLOBAL CATALYST V2 private bridge

This isolated research entry point reuses the saved SWING archive, prior V2
snapshot adapters and existing V1 packet/Slack-reader contracts. It does not
change SWING, V1, schedule, scores, ranking, or live chat settings. No paid API,
additional package, network call or credential is needed for the no-send CLI.

## Run on private storage

```sh
python research/premarket/catalyst_v2_bridge.py \
  --archive /private/SWING_RESULTS_DAILY.zip --day YYYYMMDD \
  --input-dir /private/snapshots --output-dir /private/new-catalyst-dir
```

Inputs: existing v618_global_macro_status.json, global_sector_news_status.json
and optional global_sector_articles.csv; rss_status.json + rss_news.csv
(existing RSS schema); public-notes.json + dart_metadata.json with genuine
observed_at; optional separately source-checked evidence.json; optional
crosscheck_daily.json (existing V1 private ledger, read-only).
Missing source files and late/expired/unverified observations stay UNKNOWN.
Do not use file creation/download time as evidence publication time. Do not
recollect the historical source, write private data into the public repository,
or pretend a date-only input is timestamped. Output directory must be new.

Outputs: catalyst_v2_YYYYMMDD.json, v2_request.json, telegram_preview.txt.
The report date is prior-close date; the separate trade_date gives intended
market session. TOP20 is screened, actual TOP5 preserved, roles carry explicit
macro/US, chart/priced-in/RR, industry/news/filings and synthesis skills.
No role is called by the CLI. V1 receipt statuses are advisory, not V2 claims.
New V2 replies require a distinct authenticated request/thread, complete
Slack read, source cutoff, fingerprint and independent app identities.
Use existing V1 page_messages adapter; collect_v2 validates metadata and
finalize renders receipt status. It never promotes a tag from an AI claim.
Only separately checked and attested evidence can drive a tag.

The optional delivery callback is intentionally not wired to a network.
It requires explicit V2 approval and verified destination, current date,
V1 DELIVERED, a private separate serial read/write ledger and a durable
claim before send. Timeout/malformed reply blocks automatic resend.
Zero observations return NO_CANDIDATES. No new live collaboration or delivery
was attempted. The earlier one-time V1 trial is not a V1 daily ledger entry.
For outcomes use the existing catalyst_v2_outcomes.py with certified closes.
Neither retrospective nor fabricated observations become prospective returns.

## Tests

```sh
cd research/premarket
python -m unittest -v test_catalyst_v2_bridge
```

Tests cover new bridge behavior and fake transport only. Actual private replay
runs outside GitHub. No external paid service or production job is called.
