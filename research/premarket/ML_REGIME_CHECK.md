# CPU ranking check by date block (research only)

Frozen Random Forest settings and the existing 13 price/volume features were
compared with five-session same-market relative strength. Each block refits using
only observations whose five-session outcomes ended strictly before the block.
Both rank exactly five from the same eligible, non-censored universe per date.
No choices about parameters or thresholds were made from these outputs.
Observed success means a close at least 10% above the signal day's close within
five sessions, not a fill or trade return.

| Decision dates (2026) | RF | RS5 | Latest training outcome |
|---|---:|---:|---|
| November 9–13 | 8/25 | 2/25 | November 6 |
| November 16–19 | 3/20 | 9/20 | November 13 |
| November 20–26 | 16/25 | 13/25 | November 19 |

The first two windows together are tied (11/45 each), and the middle block
favored simple relative strength on all four days. The last block reproduced
the initial experiment. This does not establish when one should use either
ranking. Blocks have disjoint signal dates but some outcomes overlap. The
sample is short, retrospective and restricted to the liquid price-only
universe. Exact native rankings, entry reach, issuer eligibility and financial
evidence were not used. Do not use this ML ranking to reorder TOP5 or upgrade a
WATCH mechanically. Next useful comparison is against authenticated same-date
eligibility and prospective, independently anchored entry evidence.

Local check: unittest test_ml_intelligence and test_ml_regime_check, seven
tests. The late-November source was read from the existing digest-verified
December 3 archive. Shared November 16–30 raw OHLC, traded units and traded
value also matched in the other three stored archives; these may share the
same upstream source and are not independent market observations.
