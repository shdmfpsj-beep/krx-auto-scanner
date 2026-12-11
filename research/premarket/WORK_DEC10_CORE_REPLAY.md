# ULTIMATE core-risk replay, 2026-12-10

Research only. Existing NEXTGEN collection, workflow, ledger and live delivery retain
their unchanged defaults. The ULTIMATE evidence producer explicitly opts in via
`collect_research_core`; its output is non-authorizing. Missing lease-adjusted debt,
detailed interest or related checks cannot trigger a research hold, reject, or note
request. The research-only unresolved-audit path verifies the exact annual filing
document and does not fetch note XBRL or parse lease/debt/interest notes. Ordinary
leverage or operating losses are not standalone vetoes. An old veto is cleared
only on authenticated exact retired factors, and never overrides an official
restriction, severe capital impairment, adverse audit, binding credit evidence,
or missing required evidence. Unverified scores and unavailable sectors are not
substituted; growth, profitability and verified sector results remain supplementary.

Reproduction uses the unchanged pin-checked whole-market Work comparator on
`work-final-raw.zip` and `work-final-48733916118.zip` (run 48733916118); set that
comparator's raw ZIP pin to `af487699da521d40f6aa5ff6e7cc94bacdafe4aa7ef5a1451cd5321462888f50`
for the final artifact. Run `work_dec10_core_replay.py PROOF_ZIP COMPARISON_JSON OUTPUT_JSON`.
The chart renderer runs on the authenticated exact pool and renderer manifest;
research labels are overlaid separately, without changing any chart price levels.

- 120 matched archived raw slots across 60 days; 2,770 symbols, including 2,521
  with exact full structural history; 19 technical candidates, 2 duplicates.
- Native 16 REVIEW plus one leverage veto. Revised 17 REVIEW, no TOP A/B.
  The old 16 no longer hold on missing lease-adjusted debt (14) or detailed
  interest (8); all still lack the required date-specific KRX restriction
  evidence and source-verifiable issued capital. Six of those 16 additionally
  require liquidity evidence. The old leverage-only hard veto (079160) becomes a
  separate review with unresolved audit/capital/liquidity/listing evidence.
- 19 fresh research PNGs; no market or filing request, orders or Telegram;
  64 focused tests passed. Core evidence remains pending: not an approved CASH
  result. A timed run against live providers was not performed or needed.
