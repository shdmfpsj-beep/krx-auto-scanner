# Minimal NEXTGEN presentation review

This is an **opt-in research-only reader**, not a production change. It
contributes one explanation per already-approved TOP5 record: the preceding
close's distance from the unchanged entry band and the planned loss at that
band's upper edge. It emits no WATCH plan, new candidate, alternative
price, chart, caption, or delivery manifest.

## Existing source seam

The pinned current production workflow produces
`qualified_chart_pool.json`, `financial_selection_research.json` and
`candidate_decisions.json` before creating
`all_candidate_report/manifest.json`. The latter freezes the candidate
display identity and PNG hash. The proposed separate **read-only review**
seam is after that manifest exists; all four reports are available
without an archive, new KRX download, or Telegram outcome. Never place a
review write inside the renderer, validator, delivery steps or the
directory collected by the production artifact uploader.

- [Workflow source: rendering then delivery manifest](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/62ea9bbcd502b2d61218e56215225d3446eb719d/.github/workflows/c3_top5_daily_telegram.yml#L825-L843)
- [What the production renderer writes](https://github.com/shdmfpsj-beep/krx-auto-scanner/blob/62ea9bbcd502b2d61218e56215225d3446eb719d/scripts/c3_all_candidate_report.py#L203-L242)

For review, use a private copy of the four original upstream JSONs and a
separate output directory. Do not execute the production workflow:

```sh
python entry_context_review.py  # disabled; no I/O
python entry_context_review.py --enable-review --root "$PRIVATE_INPUT_COPY" \
  --out "$PRIVATE_REVIEW_DIR/research-entry-context-check.json"
```

The standalone reader needs only Python standard library. It independently
matches schema/date, membership, finance and geometry, plan identity,
fixed band, closing price and KST expiry across existing reports. It
refuses changed inputs during review, unsafe output locations and
overwrites. This checks cross-report agreement, not the public release
time or provenance of a replacement untrusted source. Use the original
hash-pinned archive when extracting review fixtures.

## Approval boundary

The smallest review patch is this standalone reader and its tests/docs;
the historical explainer reuses its pure band-relation helper. No
changes to a scanner, chart renderer, workflow, Telegram or ledger are
needed to review. Rollback: stop invoking the optional reader; no
operational state or migration exists. Any wiring into a release
artifact or publication channel belongs to a separate approval and
design review. There is no change to selection rules or evidence of
future performance.

Both hash-verified archived fixtures were exercised as independent
unpacked JSON inputs: November 30 preserved CASH and yielded zero
explanations. December 1 yielded a single annotation for the already
approved TOP5 item, matching the offline historical output (1.0791%
close gap; 4.9455% planned risk). This is not fill confirmation and is
not a live run.
