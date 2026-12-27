# Pre-open TEST reply repair (research only)
Base: a277f26a528a16fbb278b06dca9763c191905a46.
No production workflows, schedules, scoring, private data or delivery claims change.

## Integration handoff
- Load ops/preopen_slack_wire.py and ops/preopen_reply_contract.py with immutable refs.
- Reuse pinned V1 collector 61551cfa61430d25c152a51fa7c62340a1a46178 and V2 bridge/global engine b5c271bf268988a8170199031c486b4278c50146.
- Generate a distinct fresh test request for each V1/V2. Use build_strict_post(req, mode="TEST") verbatim; the exact ID, fingerprint, cutoff and code list precede the canonical request. Never reserialize through a JS object.
- Publish only with a fresh specific user approval, confirmed private destination, and isolated test ledger/claim. Do not reuse the prior completed test claim or send again.
- Reply once in raw JSON; use JSON Unicode escape sequences for URL punctuation, not backticks or Slack link formatting. Preserve original JSON decoded URL. Actual Slack behavior still needs verification.
- Confirm actual independent automatic trigger separately from a claimed AUTO field. The collector cannot cause Muse to start or certify its execution. No new paid API or arbitrary impersonation.
- Verify root against original request and full authenticated thread pages. Run diagnose and collect_unchanged. Keep malformed, edited, late, wrong-ID or missing replies unverified; no rewriting. V2 source proof remains separate.
- At the deadline report precisely what arrived. No automatic resends. Do not count a partial test Telegram delivery as successful all-AI completion. Any new actual send requires explicit approval.

## No-send result
8 new synthetic tests passed (contract and root binding, escaped-URL round-trip,
malformed wrapper, late/wrong ID/manual, edit, manual status, missing/partial,
and V2 receipt/content separation). Read-only replay of the actual two historical
test threads reproduced rejected responses: malformed Slack URL/wrapper,
edited V2 reply, missing/late wrong-ID response, and manual GPT.
No additional collaboration or Telegram delivery performed.
