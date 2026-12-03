# NEXTGEN: compressed price and rising turnover share (shadow only)

An early signal should not wait for a completed volume breakout. This first
research rule looks for **two consecutive steps** in the stock's share of its
own market's daily traded value before strong price expansion. The baseline
is the median from 20 earlier comparable sessions; the last three sessions
form the test window. Require the middle observation to exceed 1.10x, the
last to reach 1.25x but stay below 2x, and the median of the three to remain
under 1.35x. Liquidity, uninterrupted comparable history and unchanged
listed shares are required. The price has to remain below or equal to its
earlier 20-session high, with compressed median daily range and bounded
three-session movement. These are experimental cutoffs, not calibrated
probabilities, investor flows or evidence of future returns.

The feature adds one field to existing research records, not a second list
or selection score. Extra discoveries are counted, never promoted. Only an
original approved TOP5 row with independently passed finance and an
unchanged 5%-cap verified native band can receive a descriptive band
relationship. A close below or above the band is labeled separately; even
a close inside it is not a fill. No price is calculated for unapproved
observations and no target, stop or eligibility field changes.

## First checks

| As-of | Comparable liquid names | Turnover-only | Compression/price-only | Both |
|---|---:|---:|---:|---:|
| 2026-11-30 | 441 | 8 | 39 | 0 |
| 2026-12-01 | 452 | 4 | 33 | 0 |
| 2026-12-02 | 454 | 8 | 96 | 1 |

On the two days with a verified integrated native fixture, there were no
qualifying intersections. On Dec 2 there was one **market observation**
only; no native approval join was performed for this check. Do not treat
it as an opportunity fit for entry or tune the same dates into passes.
Next evaluate whether distinct, staged pressure and price states are more
useful than requiring both to occur simultaneously, with the existing
admission and risk checks untouched. No long backtest or simulated trading.

Run from this folder with the same pinned price inputs and verified sidecar
used in [the replay instructions](RESEARCH_REPLAY.md):

```sh
python early_attention.py \
  --archive "$PRICE_ARCHIVE_1" "$PINNED_PRICE_SHA_1" \
  --archive "$PRICE_ARCHIVE_2" "$PINNED_PRICE_SHA_2" \
  --sidecar "$PRIVATE_REPLAY_DIR/integrated_sidecar.json" \
  --out "$PRIVATE_NEW_JSON"
```

Offline only. This command is not used by production, does not render images
or send any output, and refuses to overwrite an existing result file.
