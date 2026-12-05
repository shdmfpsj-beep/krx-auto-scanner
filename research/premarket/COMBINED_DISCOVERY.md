# NEXTGEN combined candidate discovery (research)

This is a **selection prototype**, not an explanation overlay. It reads the
price/archive extracts and the whole-market NEXTGEN diagnostics, keeps
existing original TOP5 in the original order and evaluates only previously
unselected names *outside the original candidate pool*. It writes one
research list with distinct provenance. An alternative candidate, if any,
has **no production or independent financial approval** and is not fit
for trading. The live workflow, starting score, decisions, receipts and
Telegram are not called or changed.

For alternative selection we require the native opportunity scope, no
biotech exclusion, no native heat, no archived 20-day duplicate and a
comparable liquid market series. One turnover family accepts either
market-share pickup or the staged quiet-price-to-turnover sequence. A
separate price family requires positive 5-day strength in the top quartile
of comparable same-market names. Two turnover variants never get two
votes. A research band has to be separately confirmed: either reuse a
qualified original plan as-is, or use a more recent confirmed higher low
in an active native structure, observed quotes above its structural stop,
and the nearest previously confirmed swing-high reference. No original
stop is edited. New research band uses an exact 5% maximum at the upper
edge, the 2% near-entry gap, already reached resistance exclusion, and no
adjustment for a future session. The output uses a next-regular-session
research assumption without representing fills or trading instructions.
Relative strength is a research ranking signal, not a calibrated gain
forecast; resistance headroom is not expected return.

## Initial point-in-time technical runs

| As-of | Valid archived market rows | Additional native scope | Share / timed pickup* | Top-quartile price* | Additional intersection and bands |
|---|---:|---:|---:|---:|---:|
| 2026-12-01 | 2,507 | 161 | 3 / 0 | 30 | 0 |
| 2026-12-03 | 2,511 | 96 | 0 / 1 | 21 | 0 |

* Intermediate component counts, not approved candidates. Neither date
passed the conjunctive research gate. The native outcomes stayed TOP5 1
and CASH 0 respectively. On 12-03, a duplicate appears in the upstream
chart pool but not in its final decision array. The prototype requires
every decision to be present in the pool; it excludes **the whole pool**
from the alternative path, including the duplicate. Do not infer missing
finance to be PASS. The latest actual
[December 3 archive path](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/47223551444)
was externally generated and verified by published hash; this test did
not rerun it. The positive higher-low calculation is covered by a
constructed case, not asserted to have identified a new actual buy.
Two snapshots cannot establish actual improvements.

```sh
python combined_discovery.py --archive "$PINNED_PRICE_ZIP" "$PRICE_SHA" \
  --native "$PINNED_NEXTGEN_ZIP" --native-sha "$NATIVE_SHA" \
  --out "$NEW_PRIVATE_RESEARCH_JSON"
```

Next investigate the earlier price phase separately from the already
strong top-quartile phase, rather than relaxing thresholds on these same
examples. Preserve the finance, structure, heat, duplicate and position
gates and evaluate a few independent data slices before any approval.

## Complementary emerging-rank path

A new alternative path is evaluated only when the original five-day
top-quartile price requirement is false. Compare market percentile in two
consecutive three-return windows using the exact same seven-date
comparable cohort. Early emergence is prior rank at/below 50, recent
rank 60–under 85, gain at least 20 rank points, positive three-session
return no greater than 6%, and at least one percentage point over the
observed market median. The stock still needs independent share or timed
turnover evidence, the same native scope and protected band, and a recent
verified support-band retest followed by two rising closes. A retest
cannot precede the original setup's known usability. No additional
turnover score or skip of an existing gate.

Of the previously unselected native-scope names on December 1 and 3,
respectively 1 of 161 and 11 of 96 met the rank-change condition. No
name passed the combined research route on either day. No higher return,
future spread, fills or successful market candidate are implied. Unit
coverage includes comparable cohort changes, later data exclusion,
first support recovery, and rejection when no turnover evidence exists.

### First defended-zone retest: alternate research band

If there is no current valid NEXTGEN plan, the prototype may examine the
first actual retest of a prior confirmed, active support zone in a native
uptrend. It validates the zone's attached low pivot against raw OHLC and
freezes the stop there *before* observing the retest. No earlier or
same-confirmation retest, repeated retest, stale/non-comparable window,
or print at/below that stop is accepted. The retest must be followed by
a higher close without a lower session low. Entry edges are prices
already observed in those bars inside the zone, not guessed ticks;
resistance comes from an earlier usable raw-confirmed high pivot. The
whole-band 5% cap, no-chase band distance and existing admission rules
remain. A valid original plan refused by its current checks is not
replaced with a different stop to let it pass. A previously invalidated
thesis is not resurrected.

The 2026-11-30 and 2026-12-01 archived technical runs preserved native
TOP5 counts 0 and 1, and produced zero new bands or selections across
131 and 161 outside-pool names in native opportunity scope. The
successful numeric retest-and-reclaim path is proven only on controlled
input. No predictive or performance conclusion is warranted.

### Opportunity loss before geometry

The offline output now includes the first applicable gate for each observed
component combination, including rows outside the native opportunity scope.
Each row contributes to one combination and one gate; component totals alone
can overlap. Turnover variants are deduplicated. This census does not
change rankings or make thin, overheated or unreviewed names eligible.

Across the three pinned samples, turnover evidence appeared in 92, 129 and
84 rows (November 30, December 1 and December 3). Among them the first
native blocker was insufficient/unverified native liquidity for 61, 68
and 51, heat for 23, 43 and 22, and other hard gates for most of the rest.
In the permissible outside-pool scope, 0, 3 and 1 turnover rows reached the
research intersection check; none had both the required independent price
signal and the turnover signal. This attributes these empty shortlists to
early universe/overlap scarcity, not solely to entry-range strictness.
Native TOP5 counts remained 0, 1 and 0, and no new research band was selected.
Observed turnover is not buying flow. The 20-session point-in-time liquidity
requirement has not been relaxed.

### Earlier turnover and later price evidence

The research shortlist now tests a distinct sequential path if current
turnover and price evidence do not already qualify together. A raw,
market-normalized turnover pickup can be retained for 1–3 trading
sessions. Each intervening daily observation must match the stock, market
and close and retain valid comparable price and turnover data. The
intervening candles must not break the original low or move more than
3.5% above the original close by their highs. Earlier evidence is never
backdated as an eligible candidate or used in place of the current native
admission gates. Current relative strength and a fresh first support
recovery at or after the turnover event are required, with the same
fixed structural stop, whole-band 5% cap and finance review state.
Current market turnover is not investor flow.

In the three existing pinned technical checks (November 30, December 1
and December 3), retained turnover passed this raw screen for 0, 1 and 1
outside-pool native-scope names, respectively. None passed the current
independent price criterion. The research shortlist stayed empty and
native TOP5 remained 0, 1 and 0. This is not evidence of predictive
improvement and does not justify changing the limits.

### Early internal higher-low band before a major uptrend

A first defended retest can now also provide an offline research band
in the native UP_CANDIDATE state, without changing that state. It must
have a verified origin, an upward internal direction without degree
conflict, and a strictly higher confirmed internal low tied to the
active native zone. The floor must be usable before the recovery, and
it cannot be moved or used to replace an invalidated or refused valid
native plan. Use the first defended retest, actual quoted prices, a
confirmed higher resistance, whole-band 5% risk cap, and no chase. All
other research admission and financial requirements still apply.

In a separate December 2 snapshot (native run 47010922224), 137 names
were in additional native scope: 75 were UP_CANDIDATE, of which 13 had
verified origin and upward internal direction. One name passed the
independent turnover and price intersection, but no research band
qualified. The new path passes a controlled test, not an actual
candidate in that snapshot. Native TOP5 remained zero. This check
does not support a performance or deployability claim.

### Recaptured resistance as support

An additional, separately labelled research band uses a recent close
above a previously confirmed ceiling, followed by the first controlled
retest and a renewed higher close. The old ceiling and confirmed floor
must have been available before the crossing. The entry bounds are
observed retest quotes. The ceiling cannot stand in for upside:
a distinct, higher pre-existing resistance must be confirmed. Keep
the original risk, no-chase, approval and no-backdating guards.

The one December 2 row with independent turnover and price evidence
was rejected for no confirmed first resistance; its actively confirmed
support was materially below the close. The new route did not add a
candidate, and it did not fabricate an upside level for that case.
November 27 was examined as an independent archival date but is a
HOLD_DATA_INCOMPLETE outcome, not an eligible CASH/TOP5 replay. No
performance or deployment conclusion follows from the two controlled
tests or the single completed archive check.

### Repeated turnover-share displacement among liquidity peers

Use a fixed cohort of continuous, comparable bars on the same exchange
and in one of two prior-median-turnover bands. Compare each of the last
three observed daily shares to its prior, disjoint 20-session median.
A pickup needs at least 1.25 times its own baseline and a top-decile
ratio among liquidity peers on at least two days, including the latest.
An exchange-wide rise in won turnover with unchanged stock shares
cannot generate this signal. It is a fallback within the same candidate
pipeline, not a score bonus for names already qualified by another
turnover route. Current price confirmation, first reliable support
recovery and all current native gates are still required; this is not
evidence of investor net buying.

On completed December 2 and December 3 archives, the new signal added
an observation worth checking for 1 and 0 names in additional native
scope. No new signal intersection or research shortlist was added.
Native TOP5 remained zero on both dates. Neither forecast quality nor
production usefulness has yet been established.

### Point-in-time independence check for the turnover routes

The separate `discovery_coverage.py` tool supports up to six explicit
dates and counts mutually exclusive overlaps of the three turnover
routes with their price-confirmation requirements, using KRX prices
and turnover only. It intentionally cannot assert industry exclusions,
native approval, valid entry prices, or financial decisions where a
full native receipt is unavailable. It never measures later returns.

On three earlier fixed snapshots, the same-session route produced
18, 18 and 9 observations (September 23, October 21 and November 18).
Earlier retained turnover and liquidity-peer persistence together
added **7, 6 and 3** otherwise unobserved signals. Across the snapshots,
6 of those 16 stock-date observations came from prior turnover alone
and 10 came from liquidity-peer persistence alone. The 16 are not
new actionable candidates. The observed complementarity is grounds
for a limited independent admissibility check, not wider production
admission or an expected return claim.

### Read-only handoff when the current market receipt is missing

`discovery_handoff.py` takes the intended regular-session date and
checksum-pinned archives. It never rebrands the previous market date
as today's data. With no exact-date raw prices it returns
`HOLD_RESEARCH_INPUT`, not CASH. With valid prices but no complete,
same-date native receipt it returns an aggregate observation only, no
symbol list, entry price, or shortlist count. A verified same-date
native archive can use the existing combined runner, which applies
all normal historical identity, native-scope, and finance protections.
The wrapper has no delivery or production write hooks.

Against the retained December 3 archive, a December 4 request correctly
held for missing raw data. A December 3 request supplying only prices
produced aggregate observations, while a December 3 request with the
matching native archive produced the same unchanged zero native TOP5
and no additional technical shortlist.

### Research shortlist priority, after admission only

Among already-admitted research bands, treat exact first-resistance
headroom of at least 10% as a priority, not an exclusion. Within that
group and the remaining group separately, rank bands in tiers by
planned risk at the existing upper entry price and headroom to the
old resistance. A band that is worse in both, or no better in one and
worse in the other, cannot outrank the band that dominates it.
When risks and headroom trade off, relative price strength breaks
the tie. No weighted score, changed prices, admission or live order
is created. The native sequence is untouched.

Three controlled tests cover precedence, a real trade-off, exact
rather than rounded headroom, and rejecting an already unsafe row.
The December 3 archived check still produces no research bands and
zero native TOP5, so it cannot demonstrate live ranking improvement.

### Offline pilot comparison

`pilot_compare.py` applies the exact-date handoff directly to pinned
archives and exports separate counts for existing TOP5, additional
technical-only observations and additional approvals. A missing input
prints a limitation and null counts, not a misleading zero. Duplicate
or wrongly labelled rows fail. No price plans or operational records
are exported by this compact comparison; no production or delivery
hook is created.

On the completed December 2 receipt, native TOP5 was zero. One new
name passed the turnover and price evidence screen; it failed the
confirmed entry geometry check. The additional technical shortlist
and approvals were both zero. This is an archived comparison, not
a live deployment or evidence of improved realized outcome.

The pilot passes one checksum-validated, in-memory KRX panel from its
exact-date handoff to combined selection instead of reading the same
raw archive twice. The public CLI still requires raw archive paths
and expected digests; an externally supplied parsed panel is not
accepted. Exact-date checks and native archive validation still run.
The archived December 2 pilot output was byte-for-byte unchanged.

`finance_review_prep.py` can prepare a local, unsent request for each
research band included in the same-date pilot. The identifier is
bound to the issuer code, target date, verified native artifact and
exact fixed price geometry. A change to those inputs requires a new
request. This is not financial review: it makes no API calls, accepts
no purported verdict and cannot promote a row. On the December 2
archive it correctly produced an empty queue.

### Raw-data and native-universe coverage

The combined output distinguishes valid current KRX rows from names
actually evaluated by the native scanner. A valid raw-only row does
not establish an eligible instrument, independent finance, or a valid
entry; only aggregate counts can appear for such names. A different
market identity for the same code fails rather than silently joining.

December 3 contained 909 valid KOSPI price rows and 1,749 KOSDAQ rows.
The native receipt covered 869 and 1,642 respectively, all with a
matching raw row. The other 40 and 107 were not adjudicated by native
admission; 21 and 66 had enough comparable history, and none met the
same-session research intersection. This difference is a coverage
measurement, not evidence that an eligible security was excluded.

### Rejected for integration: quiet pullback and stronger close

`quiet_reclaim.py` tests a separate observation, not an admission
rule: two negative, market-relative sessions on reduced turnover
share, followed by a higher close in the upper part of its range
and a return of turnover share. It uses continuous as-of observations
and does not infer order flow. The idea passes a controlled positive
fixture but produced **zero** observations on both December 2 and
December 3 before native gating. Do not add this branch to the
candidate selector or fit its thresholds to those two dates.

### Narrow trade-value-floor check (no rule change)

`liquidity_boundary_study.py` counts an observational KRW 1–2 billion
prior-median band against the existing KRW 2 billion research floor.
It requires existing native opportunity scope, ordinary comparable
raw data, the same current share pickup and top-quartile relative
price rules, all from the same exact close. It emits aggregate counts
only and preserves the production and research floors. On December 2
and 3, neither bucket contained a matched same-session signal in the
extra native scope. The lower bucket would not uncover a confirmed
entry in those samples. This does not evaluate retained or staged
routes or support lowering a threshold.

### Independent November 27 completed replay

The completed [November 27 operational receipt](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/46425907536)
contains the full native market snapshot and its own 60-session raw
panel. It is distinct from earlier November 27 HOLD and older CASH
receipts that should not be reused as comparable full-market inputs.
The exact-date pilot preserves native TOP5 at zero. Of 183 names
meeting additional native scope, one met the research turnover and
price intersection; it did not have a confirmed, approachable price
band. Additional technical shortlist and approvals both remained
zero. This separate date confirms the value of distinguishing a
technical signal from valid entry, not a case for relaxing entry.

### Two actual signal intersections did not share an entry failure

The final chosen route (not unused fallback attempts) on November 27
was same-session turnover pickup and relative price strength. It was
still in native DOWNTREND with no active protected low. The closest
confirmed active support zone was 2.57% below the close and its linked
raw low 3.98% below the close. Distance alone therefore did not justify
an entry without confirmation of a reversal.

On December 2 the final route was retained turnover followed by
emerging relative rank, with a protected native uptrend. The closest
confirmed active support-zone ceiling was 7.71% below the close and its
linked raw low 8.80% below it. Native recorded `NO_CONFIRMED_R1` for
its representative geometry. Raw older overhead pivots did exist
but cannot be substituted for that plan's confirmed first resistance.
The current research route found no valid approach to the fixed
support. Neither case justifies raising the risk cap, recutting a
stop, or counting a previous price touch as an entry after discovery.

### Native P5 break-of-structure evidence

The shadow research reader recognizes the existing native `BOS_UP:<index>`
source only for P5. It verifies the dated trace, prior phase and new epoch,
mature linked major pivots, raw breakout close and protected higher low,
and reconstructs the original support band from the source's 14-session
true ranges. It never changes the original stop or its fixed entry bounds.
Expiry, approachability, resistance and the 5% planned-risk cap continue
to apply. No other native source format is accepted through this path.
Three archived December 1–3 P5 support records can be verified this way;
all three were still too far above their valid bands, so this created no
new entry or finance approval.

### New on the cutoff vs new over the preceding three sessions

The 16 alternative-only price/turnover observations across September 23,
October 21, and November 18 mean "not detected by the same-session route
on that date," not "first discovered." Applying the unchanged routes
independently to each of the three earlier trading sessions:

| Cutoff | Alternative only on cutoff | Not seen by any route over prior 3 sessions | Seen by same-session route | Seen by earlier alternative only |
| --- | ---: | ---: | ---: | ---: |
| 2026-09-23 | 7 | 3 | 4 | 0 |
| 2026-10-21 | 6 | 2 | 3 | 1 |
| 2026-11-18 | 3 | 1 | 1 | 1 |
| Combined | 16 | 6 | 8 | 2 |

These are stock-date counts with comparable prior observations. The six
temporally distinct observations neither prove a lead over the live
NEXTGEN selection nor imply a subsequent entry, return, or finance approval.
No rule or threshold was fitted to these three cutoffs.
