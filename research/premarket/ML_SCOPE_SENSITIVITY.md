# Aggregate activity feature sensitivity (research only)

The public historical quote sample showed that displayed OHLC and activity
totals can represent different session scopes. Compare the frozen Random
Forest settings both with and without all five activity features (paid
average, close relative to that average, quantity, turnover multiple and
market share). The same universe, labels, priors and time boundary are used
in each arm. The original liquidity filter still uses total traded value
for both arms, so this is not a zero-activity universe or proof of certified
regular-only inputs.

| Decision window (2026) | All fields | Without activity fields | RS5 |
|---|---:|---:|---:|
| Nov 2–13 | 9/50 | 15/50 | 9/50 |
| Nov 16–19 | 5/20 | 5/20 | 9/20 |
| Nov 20–27 | 17/30 | 15/30 | 14/30 |

These count five-session +10% closing-price observations, not fills or
returns. Direction is inconsistent across time blocks, dates and outcomes
are not independent, and the comparison does not include issuer approval
or an actionable entry. Do not infer whether special session data help, or
re-rank operational candidates. Six tests passed. No operational changes.
