# Plain-text pre-open collaboration request — TEST-only handoff
2026-12-27 KST. Presentation adapter; no changes to operating workflow, scores,
decision rules, schedules, credentials, response signature or Slack-link logic.

## Entry point
```sh
PYTHONPATH=ops:research/premarket python ops/preopen_plain_request.py V1.json NEW_PRIVATE_DIR
PYTHONPATH=ops:research/premarket python ops/preopen_plain_request.py V2.json NEW_PRIVATE_DIR_V2 --swing-request V1.json
PYTHONPATH=ops:research/premarket python -m unittest discover -s ops -p test_preopen_plain_request.py -v
```
Private destination directories must not exist. The CLI only generates and
locally reads back an exclusive private bundle, not a network request. Keep
the authoritative originals on existing private storage; do not publish the
generated request text, manifest, original JSON, or historical receipts.

- The original canonical request and fingerprint remain unchanged. The plain
  request includes the original request SHA-256; a private manifest binds the
  plain text and canonical JSON.
- V2 requires the actual V1 context; it inherits its trade date, expiry and
  full formal count, not just the V2 subset. Each V2 row must exactly match
  the V1 row; the original review digest, cutoff and background source
  status are displayed. Existing full archive and source authentication
  must still be performed by the caller. A historical isolated TEST ID
  additionally requires the original source V1 request via
  `--source-swing-request ORIGINAL.json`; that alias is forbidden for LIVE.
- Prices, stops, R1/R2, signs, selected/entry state, score components and
  precision are retained; null values display as unknown. No price or
  approval is invented. CASH may include observation candidates; a zero-row
  request must not be posted.
- After an authorized future post, independently read the provider root and
  use `verify_plain_root` against the exact previously saved request
  and known app/channel identity. Do not reconstruct the original from
  plain text. Only then pass the saved request and complete thread to the
  existing collector and existing single-writer ledger/deduplication path.
  Reply JSON and its parsing, provenance, signature, URL handling, deadlines
  and source verification are unchanged. WORK owns GPT signatures and
  Pickle-link updates; this adapter must not replace those parts.
- The next live collaboration test requires separate approval. This branch
  does not activate any live or historical send.

## Actual offline verification
Eleven new local unit tests passed, including wrong ID/hash, changed prices,
false CASH, wrong source and cutoff preservation, missing fields, edited roots,
duplicate/missing replies, and exclusive private bundle checks. Old tests
were not rerun. A previously stored official historical archive (2026-12-23
basis) and its existing V1/V2 TEST requests were reused, not recollected.
The original authority matched all candidate rows; the already existing
isolated test IDs and v2 source digest were preserved, and the original
actual source request was separately bound as required for alias validation.
Both CLI outputs matched the generated offline bundle by byte comparison.

| Request | Earlier request chars | New plain chars | Rows | Formal |
| --- | ---: | ---: | ---: | --- |
| V1 | 3699 | 1970 | 5 | CASH |
| V2 | 4929 | 2350 | 5 | CASH |

The earlier authenticated root was validated with its original wire format.
Replacing only its text on an **offline copy** checked the new plain-root
verifier; replay of the existing real replies through unchanged strict
collectors returned byte-equivalent result objects: both V1 GPT and Pickle
RECEIVED, both V2 receipts content-UNVERIFIED, Muse missing in both. This
does not demonstrate a new Muse run, source proof, or a live transmission.
No Slack or Telegram requests were made for this development. Existing
production schedule and ownership untouched.
