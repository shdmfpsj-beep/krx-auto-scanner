# Price compression before turnover pickup

The first shadow rule required compression and turnover pickup at the same
close. This alternative preserves the original component cutoffs but separates
**when** their evidence becomes available:

1. A quiet, compressed price window without its own turnover step is observed.
2. The same stock exhibits the two-step increase in its market share of traded
   value within the following three market sessions.
3. Later, within two sessions, a new closing high since the step plus a
   positive excess over the observed same-market daily median can confirm price
   follow-through. The stage is not recorded as known on the earlier dates.
   A close below the prior setup window or a close already over 3.5% above the
   setup/event close is flagged instead of labeled early. The most recent
   linked event in the monitoring window controls the one-record output.

The comparison uses only consecutive, price-comparable bars and instruments
with constant listed shares across the input window and the existing research
liquidity floor. The daily market median is calculated from comparable observed
stocks in KOSPI or KOSDAQ, not an official index, industry benchmark or fund
flow measurement. This is descriptive sequencing, not a breakout fill,
performance measure or standalone buy model.

## Technical checks

| KRX cutoff | Eligible liquid/comparable | Linked early | Linked awaiting confirmation | Linked already extended or lost | Confirmed follow-through |
|---|---:|---:|---:|---:|---:|
| 2026-11-30 | 434 | 0 | 1 | 8 | 0 |
| 2026-12-01 | 440 | 0 | 0 | 7 | 0 |
| 2026-12-02 | 440 | 1 | 0 | 4 | 0 |

November 30 and December 1 were joined to the pinned native CASH and TOP5
fixtures respectively. The November 30 waiting case was outside the existing
research rows. December 1 joined four compression-only observations, none
approved by this module. December 2 is market-only here, so its single early
observation has **no archived admission or entry plan verified by this check**.
No candidate, price, stop, ranking, original output or delivery changed. Adding
very large turnover values to sessions after a frozen cutoff did not change
the November 30 result. These three cases do not justify adopting or tuning
the thresholds. Counts differ from the first overlay because this sequence
requires a longer comparable window.

```sh
python staged_attention.py \
  --archive "$PRICE_ARCHIVE_1" "$PINNED_PRICE_SHA_1" \
  --archive "$PRICE_ARCHIVE_2" "$PINNED_PRICE_SHA_2" \
  --sidecar "$PRIVATE_REPLAY_DIR/integrated_sidecar.json" \
  --out "$PRIVATE_NEW_SHADOW_JSON"
```

The optional CLI writes a fresh private JSON only. It adds an explanatory
field to the same existing records; all other market-only results are counted
rather than appended to a list. No trading performance tests, images,
production files or actual sends are involved.
