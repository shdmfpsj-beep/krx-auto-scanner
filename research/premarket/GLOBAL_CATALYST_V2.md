# GLOBAL CATALYST V2 (research-only)

Independent overlay. SWING 40/20/15/15/10, TOP5, prices, stops, decision,
Telegram schedule and CROSS-CHECK V1 are unchanged. No paid API, network
calls, external package installation, broker calls, credentials, or sending.
TradingAgents ideas (macro, market, industry, filings, chart, risk) are
independently implemented; no TradingAgents program or source is executed.

## Existing repository inputs

| Source | Existing path | V2 adapter |
|---|---|---|
| KRX / Swing review | integration branch `research/premarket/swing_pool.py`, `swing_daily.py` | V1 `swing_crosscheck.build` validates exact saved review + PNG hashes + DELIVERED receipt; V2 reads full eligible audit, caps 20, preserves existing TOP5 |
| FRED / Yahoo | main `scripts/global_macro_risk_v618.py`, `krx_global_leadership_v97.py` | existing `v618_global_macro_status.json` |
| GDELT | main `scripts/global_sector_news.py`, `global_preopen_brief.py` | existing status JSON and optional articles CSV |
| RSS | main `scripts/c3_daily_20k_review_v1.py` | its status JSON + domestic news CSV |
| DART | integration branch `research/premarket/swing_official.py` | existing public-notes.json, with separately attested collection time; date-only filings do not prove intraday publication |
| Risk and AI response | V1 `swing_crosscheck.py`, `swing_crosscheck_collect.py` | local arithmetic distinguished from external verified-receipt claims; V2 packet ID is distinct, no live posting |

Only actual saved snapshots may be supplied; do not regenerate historic snapshots
with today's data. The FRED series date is not release time; Yahoo adjusted
history is not a certified historical vintage; GDELT seen time is not publication
time; RSS/DART headlines alone do not prove a catalyst. Existing legacy US
close timestamps do not independently establish actual early-closing sessions.
No direction is inferred from these sources. Missing/late/stale => UNKNOWN.

## Run privately after existing SWING delivery

```sh
python research/premarket/global_catalyst_v2.py \
  --archive /private/SWING_RESULTS_DAILY.zip --day YYYYMMDD \
  --macro /private/v618_global_macro_status.json \
  --gdelt /private/global_sector_news_status.json \
  --gdelt-csv /private/global_sector_articles.csv \
  --output /private/catalyst_v2_YYYYMMDD.json
```

Optional existing RSS status and CSV: `--rss STATUS --rss-csv NEWS`.
Optional DART notes: `--dart META --dart-notes PUBLIC_NOTES`; META contains
the genuine observed_at (offset-bearing timestamp). Do not infer it from
the file's download time. `--evidence` accepts a JSON array of manually
source-checked records; each includes code, source_kind (OFFICIAL or
ORIGINAL_PUBLISHER), source_url, event_id, published_at, available_at,
observed_at, valid_until, tag, priced_in, business_relation,
business_source_url, business_observed_at, original_content_verified and
business_link_verified. The caller is responsible for document authentication;
the module audits supplied attestations, dates and event deduplication and
labels them ATTESTED_INPUT_ONLY, not independently verified market facts.
Conflicting directions yield UNKNOWN. The module never fetches those URLs.
`--replies` (optional) holds private authenticated receipt records and
`--verified-apps` holds the private three-role app-ID mapping. No identifiers
or service keys are committed. Missing, edited, mismatched packet/cutoff
or duplicate replies are unverified. Even receipt-attested AI content
remains UNKNOWN until a separate source check. The collaboration packet
is prepared only; its actual transmission is not authorized by this module.

Report carries prior-close asof, intended trading date, 08:35 KST cutoff,
actual generation time, review SHA256, both original and distinct V2
packet IDs, coverage, each input's timestamp/status/digest, candidate tag,
source/business association and priced-in status, and local arithmetic.
The intended trade date is inferred from original SWING validity timestamp;
existing SWING determines the exchange calendar. Run after a delay uses the
same 08:35 information cutoff, not the wall clock of the delayed invocation.

## Separate 1/3/5/10 trading-day observations

```sh
python research/premarket/catalyst_v2_outcomes.py \
  --report /private/catalyst_v2_YYYYMMDD.json \
  --certified-closes /private/official_closes.json \
  --output /private/catalyst_outcomes_new.json
```

Input schema `catalyst-krx-official-closes-v1` requires the upstream
official regular-session certification flag, raw archive source SHA256,
observed_at, ordered certified exchange sessions and official close
mapping {code: {YYYYMMDD: close}}. This is an explicit handoff schema;
the upstream official-price exporter/identity is not activated here.
Use `--prior` for an append into a NEW ledger file. No outcome before the
session closes, no zero imputation, no replacement of a completed outcome.
The return is prior-close to later close, NOT an executed trade return.
Late post-open historical replays are not admitted as prospectively frozen
signals. No real 1/3/5/10 outcomes are claimed without future data.

## Tests / current limits

```sh
cd research/premarket
python -m unittest -v test_global_catalyst_v2
```

Tests use only invented fixtures and the existing V1 archive contract.
Real private archive replay is performed outside the public repository.
No production schedule, live collaboration, send, trading gate or source
collection is modified. The existing nightly/morning snapshots can be late;
if they miss 08:35, they must not be used for that date's directional tag.
