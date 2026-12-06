# ULTIMATE AI Intelligence: offline price-only diagnostic

This module is separate from the rule-based ULTIMATE and NEXTGEN. It does not
produce candidate symbols, fills, orders, position sizes, or trade approval.
Run from this directory with the existing research directory on PYTHONPATH:

    python ml_intelligence.py --archive <verified-raw-KRX.zip> <SHA256>

The input is exchange daily records. Turnover/volume implies an aggregate paid
price, not buyer identity, a fill, or intraday sequence. The feature allowlist
contains trailing price/structure, market-relative returns (same-market
cross-sectional median), volume, traded amount and observations of paid price.
No forward values, ticker ID, or market ID are model features. Future labels
end only with continuous valid daily records; 1/3/5/10/20 all have separate
end dates. The rank target is a closing price at least 10% above the cutoff
close within the next five verified sessions, not a trading return.

Training label end dates must strictly precede the evaluation period. All
imputation is learned on training rows only. The untouched price-only
comparison uses a shallow CPU Random Forest versus raw five-session relative
strength on the same dates and same liquid cohort, at most five observations a
day. The locale is inherently biased toward securities with continuous
histories. Five evaluation days with overlapping outcomes are not independent
replications. This is an initial experiment, not a performance estimate.

The intended follow-up is to audit independent dated OpenDART filings and true
sector membership, verify newer disjoint untreated dates, then compare the
three routes on identical admissible securities and immutable entry plans.
Do not infer a missing financial verdict or classify a biotechnology exposure
from the price-only result. Never promote an ML score over any operational
rules, including sector exclusion, independent finance approval, a fixed
structural stop within 5% at the full band's upper edge, no chase, expiry/PASS,
and the native duplicate exclusion. Optional LightGBM or XGBoost can be tested
later in the same frozen evaluation method once available offline.
