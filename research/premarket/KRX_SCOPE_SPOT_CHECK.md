# December 4 KRX scope spot check

The [KRX historical all-stock quote screen][quotes] distinguishes regular
session OHLC (09:00–15:30 on past dates) from volume and traded value, which
include all trades. Its wording is about that screen, not blanket evidence
about the different Open API data product.

On December 7 before open, the historical panel displayed December 4 and
the public KOSDAQ GLOBAL segment. The first ten visible symbols, selected
by screen order, all matched the existing December 4 source archive for
open, high, low, close, traded units and traded value. This bounded
agreement does not prove the origin archive's regular-only scope across
the market or across the full history. For the ten rows, the volume/value
agreement is specifically to the displayed all-trades totals, not proof of
regular-only turnover. Do not use the quotient as regular-session-only
average paid price unless both constituent fields independently qualify.

The public segment has no KOSPI rows. Looking up the KOSPI research candidate
on the full market portal brought up a normal sign-in page; no login was
attempted. Do not promote the candidate or revise the manifest flag from this
check. Keep source scope, issuer approval and later exact-session observation
separate. No raw market data, selection changes, chart or production changes.

[quotes]: https://data.krx.co.kr/contents/MDC/MDI/outerLoader/index.cmd?screenId=MDCSTAT015
