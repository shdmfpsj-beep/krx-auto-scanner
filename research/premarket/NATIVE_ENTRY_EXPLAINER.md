# Explain an archived entry without creating an entry

This research overlay reads the digest-pinned completed NEXTGEN ZIP and its
digest-pinned offline replay. It checks archive status, identity, financial
verdict, original price fields and the preserved 20-session duplicate audit.
A replay that substitutes price or finance data is rejected even if it
has been hashed again. The original row set, ranking, finance decisions,
and plans are not changed.

The label distinguishes:
- Close below or above the original band, inside it, or at/below the fixed
  stop. These are observations of the archive's closing price, not claims
  about intraday reach, order fills or a later session.
- Recorded blockers such as unconfirmed resistance, invalidated support,
  no executable band, distance outside the existing near-entry rule,
  financial non-clearance and the archived duplicate list. No duplicate is
  inferred from absence; the count refers to the original audit.
- Optional expiry at an explicit KST review timestamp, only when an actual
  validated band exists. Changing the timestamp never introduces new
  market data. It does not refresh the plan.

A numeric gap is shown in the new explanation only for a qualifying
original TOP5 record. The gap is the absolute distance to the nearest
edge as a percentage of the snapshot close. Planned loss at the band
upper price is separately computed as (upper − fixed stop) / upper, using
integer arithmetic to decide the 5% boundary before rounding. This is
not a maximum realized loss; opening gaps and delayed execution can
increase loss. No new stop, band or target is created.

| Archived case | Original TOP5 | Original validated bands | Duplicate audit blocks | Additional numeric detail |
|---|---:|---:|---:|---:|
| 2026-11-30 CASH | 0 | 2 | 1 | 0 |
| 2026-12-01 TOP5_READY | 1 | 5 | 1 | 1 |

For the sole December 1 approved original, the snapshot close was still
1.0791% away from the upper band edge, while the already archived plan's
risk at that edge was 4.9455%. Those two figures answer different
questions; neither confirms a fill. At an explicitly simulated
December 2 15:31 KST review time, only the two and five validated bands
were labeled expired. No retrospective return or trading was evaluated.

```sh
python native_entry_explainer.py --native "$ARCHIVED_ZIP" --native-sha "$NATIVE_SHA" \
  --sidecar "$PRIVATE_REPLAY_DIR/integrated_sidecar.json" --sidecar-sha "$SIDECAR_SHA" \
  --out "$PRIVATE_NEW_EXPLANATION_JSON"
```

No plot, message, production dependency, retained out-of-band price or
replacement operational instructions are created by this optional replay.
