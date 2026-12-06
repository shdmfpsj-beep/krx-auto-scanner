# Freeze methods before observing the next session (research only)

The first price-only comparison depended on completed five-session labels.
This read-only entry point can instead lock rankings on the last available
session. Training outcomes must end strictly before the scoring date; the
scoring input includes no outcomes or later price rows. Tie-breaking is fixed.
The private output includes the whole ranking but no labels; its fingerprint
can be compared with a later observation run. Do not commit the private output.

For December 4, 13,613 training rows had observed outcomes through December 3,
and 454 price-only rows were scored. Top-five RF and relative-strength sets
shared one code. The one existing NEXTGEN TOP5 was covered by the scoring
universe, but was in neither price-only top-five list. This is a coverage/
agreement check, not evidence of superiority or underperformance. In
particular neither list passed the same financial, structural-risk, anti-chase,
or duplicate gates; they are not candidate lists. Latest source has no formal
regular-session-only certification. Nothing changed in TOP5 or operations.

The frozen next-session inputs can now be checked against later actual
evidence without reordering retrospectively. No future outcome claim is made.
Seven unit tests passed across the base feature and new freeze code.
