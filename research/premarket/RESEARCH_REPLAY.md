# NEXTGEN research overlay: one-command offline replay

This is a companion to the archived scanner output, not a scanner run.
It adds observed market-relative turnover, whether attention was sustained,
whether the relative price direction agrees, and when native structure evidence
was available. It neither admits new candidates nor changes their ranking,
selection, financial decisions, fixed stops or entry bands. Extra observations
carry no native price plan or approval. No expected return or net flow is inferred.

## Run

From this research directory, with pandas, Pillow and a Korean-capable font:

```sh
python research_replay.py
# DISABLED_NO_FILES_TOUCHED (default)

python research_replay.py --enable-replay --asof "$ASOF" \
  --archive "$PRICE_ARCHIVE_1" "$PINNED_PRICE_SHA_1" \
  --archive "$PRICE_ARCHIVE_2" "$PINNED_PRICE_SHA_2" \
  --native "$AUTHORIZED_NEXTGEN_ZIP" --native-sha "$PINNED_NATIVE_SHA" \
  --code "$ARCHIVED_CODE" --font "$KOREAN_FONT" \
  --out "$PRIVATE_OUTPUT_DIR/research-preview-replay"
```

Use a trusted digest from the original data receipt rather than accepting the
digest of an unverified replacement. Use only authorized archival inputs. Order
the overlapping KRX archives with oldest coverage first; the shared KRX loader
checks exact equality on overlapping session/market keys. Select one to five
distinct original candidate codes via repeatable `--code`. The target must be
new and its parent must already exist outside the production directories.
Missing inputs, wrong digests, a wrong session, failed native execution, or
incompatible PNG evidence fail closed; do not substitute sources or approval
states. Nothing is sent or written to the archive. Disable by omitting
`--enable-replay`; no production rollback is needed.

## Evidence and cutoff

The original archive must be completed and in its direct recorded
`CASH_NO_ELIGIBLE` or `TOP5_READY` state. As-of is the original completed KRX
price session (YYYYMMDD), not the replay clock time. The verified raw panel may
contain later sessions for other replays. They are removed from the research
frame, calendar **and** structure lookup before any calculation. Source
coverage dates printed in the manifest describe the original files, not inputs
to a particular signal. No subsequent-bar, trade outcome or later-plan fields
are exported to the integrated sidecar. This establishes the bar-date boundary,
not proof that an independently provided archive was published by any
particular wall-clock time.

The output contains `replay_manifest.json` (stages, cutoff, archive and result
hashes, original native counts), `integrated_sidecar.json`,
`research_manifest.json` and watermarked-by-metadata research-only PNGs.
Native inputs and production-format delivery receipts are checked offline;
previews are not eligible as original production charts. PNG pixel bytes may
differ with a different font or Pillow version. Treat the sidecar and images as
private research artifacts, not material to commit into the repository.

## Integration evidence

| Archived session | Verified action | Used KRX sessions | Native rows | Native TOP5 | Research-only observations | Preview PNGs |
|---|---|---:|---:|---:|---:|---:|
| 2026-11-30 | [CASH run](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/46532888376) | 130 | 11 | 0 | 8 | 1 |
| 2026-12-01 | [TOP5 run](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/46778830197) | 131 | 11 | 1 | 30 | 3 |

Both were replayed with the same source ZIPs (132 total verified source
sessions through 12-02) and no delivery. Original image, decision and price
field verification passed; cutoff, mutated decisions, mismatched digests and
atomic staging failure have dedicated regression coverage. No trading
performance conclusion follows from this technical exercise.
