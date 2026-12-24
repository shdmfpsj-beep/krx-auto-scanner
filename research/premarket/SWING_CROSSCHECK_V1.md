# SWING CROSS-CHECK V1 — independent post-delivery review

Research-only. The approved morning workflow, source collection, scoring (40/20/15/15/10), risk gates, entry prices, PNGs and Telegram morning delivery are unchanged.

## Order and scope

1. Only after the original SWING delivery receipt is DELIVERED, read the private results ZIP. Run `python swing_crosscheck.py PRIVATE_RESULTS.zip YYYYMMDD` to obtain a packet. This validates the review digest, ordered PNG digests and exact successful receipt. Never publish the private ZIP, actual packet, private source OHLC, credentials or results in GitHub.
2. Run `python swing_crosscheck_collect.py PRIVATE_PACKET.json` to prepare the minimal review request. Post once to the already authorized private Slack channel for the three assigned reviewers; no new apps, paid APIs or expanded permissions by default. The original SWING workflow never waits for this step.
3. Agent-side scheduler/connector support must be confirmed for the particular accounts. Posting a Slack message is not proof that an AI was automatically invoked. Require a distinct provider-authenticated identity per role; a shared human user_id, pasted labels and manual forwarding alone cannot establish independent automated authorship. Slack's provider-issued app_id can distinguish installed agent applications even when the user_id is shared. Require exact preverified app IDs per role; app identity alone does not prove an unattended trigger. A role without verified identity is UNVERIFIED. User-reported contributions may be cited as manual reference, not counted as independent automatic review.
4. Each reviewer returns the exact request packet_id and fingerprint, role, and one structured finding per code, in the same Slack thread. Read replies via authenticated connector or Slack conversations.replies, bounded paging, deadline at most one hour after post. Missing, wrong-thread, stale, edited, conflicting or unauthenticated replies remain UNVERIFIED. Evidence is a reviewer claim, not proof of source correctness. No response controls original selection.
5. Use render(result) for one separate Korean Telegram text, not a new selection. No missing reply is silently marked verified. post_once and deliver_once use distinct private claims before their callback; uncertain outcome blocks automatic retry.
6. The callback interface requires explicit approved recipient/channel and a persistent private ledger with atomic exclusive claim writes. Local temporary files on a fresh Actions runner are **not** a persistent production ledger. The existing Drive/Telegram writer must be connected only via separately approved, verified private transport; never add secret tokens to this branch. No live send or scheduled production changes are included.

## No-cost path

ChatGPT Plus UI/Dot task allowance is distinct from paid OpenAI API usage; do not use a metered key. Muse and Pickle may support person-authorized scheduled tasks/Slack connectors, but account allowances, automatic invocation and distinct reply identities are not established in this project. Confirm one minimal synthetic challenge per role, positive provider response and actual identity before enabling (do not repeat completed tasks). Slack and GitHub Free plan limits apply; no extra costs authorized. If a role is unavailable, report UNVERIFIED without blocking morning delivery.

## Verification

`python -m unittest -v test_swing_crosscheck_collect.py` exercises synthetic full/missing/shared identity, wrong thread/date/fingerprint, conflict, bounded page retrieval, no-send, duplicate and uncertain delivery. The separate smoke workflow has contents:read only, and never calls a service. Local replay mode produces a preview only, not a real review or send.
