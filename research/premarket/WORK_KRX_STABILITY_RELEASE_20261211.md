# Work KRX incremental stability — isolated release candidate

No main merge, Telegram credentials, delivery code path, operating receipt/ledger writes, or new cron. The separate branch runs its exact-date validation only on push or explicitly dispatched/rerun test. Before 08:00 KST on the next trading day it runs read-only archive preflight, performs zero KRX requests and exits 2 (WAIT, not a successful data run). Re-run after the cutoff, using the same validation job. KRX and DART keys are provided only to their respective steps. All selection code comes from the pinned main commit d61f0912dba95361e2ab8a04149a0114b6c8c1d9.

## Source contract

- Restore native archive IDs 16229652843 and 16346718648 for the first 20261210 test; validate repository, workflow, actual run ID, branch, digest, expiration, original per-file date/market/endpoint/time/hash/row integrity. Later runs start with the last six trusted Work validation runs and their authenticated attempt-scoped artifacts, including prior attempts of the current run. If historical slots are missing, consult existing native catalog; do not silently issue 120 queries.
- Retain all authenticated pairs before requesting any new slot, including partial failure. In a full previous-session panel, reuse 118 and request only the missing two target markets. If one market succeeds and the other fails, preserve 119 and request only the second on rerun. Record actual HTTP attempts separately from requested market/day slots.
- Preserve bytes and original metadata, never rewrite historical prices. Flag share changes, return discontinuities and unknown comparisons without claiming official corporate action or regular-session certification. A conflict or expired/missing historical source blocks collection rather than authorizing stale data.
- Share the artifact's original bytes, per-slot metadata, and shared_panel.json (when all 120 are complete) between NEXTGEN and ULTIMATE. ULTIMATE may consume it read-only, not create a second KRX request. The research artifact must not be labeled a native operating archive. Checkpoint retention 30 days, rolling daily publication renews the 60-session window; after a long outage/expiry, rebootstrap from authenticated native sources or hold. No paid infrastructure.

## Production integration proposal (review only)

1. Use the native workflow's existing `collect_source(plan['asof'], root)` boundary. Keep original analysis/financial/safety rules and default live collector untouched until validated. Transfer the audited checkpoint modules into an approved runtime source path; branch allowlisting and artifact attestation must be re-reviewed before accepting Work-derived source in main.
2. First expose an explicit no-send preview-only checkpoint option, use read-only Actions token and deny live/test-send flags. Preserve partial captures and publish the distinct source artifact on every preview even on failure. No production delivery stage can accept the research provenance as an authorization.
3. Test fresh pair and one-market retry, conflict/expiry/corruption, date and session policy, zero transport on analysis, and PNG consistency. Check independently confirmed rights/regular-session scope with the existing policy; don't infer from zero OHLC or share changes. In separate, user-approved changes only, enable checkpoint intake for the manual live path and remove automatic dispatch/recovery schedules; default live_delivery=false; retain explicit delivery approval and 20-session duplicate guard.
4. Do not merge main until the actual fresh-date no-send execution has finished, source integrity and scope are reviewed, existing main operating and regression tests pass, and the user explicitly approves. Rollback is the untouched main collector; no source artifact from this branch authorizes a live send.

## Verification

Local 20 source regression tests pass, including previous market reuse, corruption/scope, failed checkpoint preservation and before-08:00 gate. Calendar-dependent actual GitHub Actions validation is separate. No claim that actual 20261210 prices or DART evidence have been retrieved before the gate.
