# ULTIMATE follow-up: offline trial tools

These commands are research only. They do not alter selection, adjudicate
issuers, authorize trades, call Telegram, or trigger any workflow. Keep source
archives, stock-level trial JSON, and generated previews out of the repository.

## Mobile preview

Run from the repository root with the research dependencies and Pillow:

```sh
python research/premarket/mobile_trial_preview.py --asof YYYYMMDD \
  --native SOURCE.zip SOURCE_SHA256 --trial TRIAL.json TRIAL_SHA256 --out preview.html
```

The preview reconciles the native image and symbol against the archived
receipt, manifest, and KRX names. It shows one verified historical TOP5
chart per native TOP5, with PNG metadata stripped from the display copy.
Native WATCH/REVIEW and research-only WATCH/REVIEW are marked separately.
A technical research match is not a new approved TOP5. A missing matching
archive is not CASH. For field matching, the hash for the trial JSON must come
from the verified run, not a modified copy regenerated from scratch.

## Common-policy CPU model audit

```sh
python research/premarket/ml_multi_model_gate.py --asof YYYYMMDD \
  --archive SOURCE.zip SOURCE_SHA256
```

Random Forest requires scikit-learn. LightGBM and XGBoost are separately
optional CPU backends and are skipped if unavailable. Models use the same
feature columns, same pre-date training rows and same eligible evaluation
cohort. An outcome label must end strictly before the comparison date.
The baseline is five-session market relative strength. The tool abstains
when fewer than two eligible rows can be scored and never claims outperformance
from rank agreement. A genuine effectiveness comparison requires multiple
new common cohorts and subsequent observed outcomes; a frozen ranking does
not replace NEXTGEN.

## D−5 to D−1 case audit

```sh
python research/premarket/pit_case_factors.py --archive SOURCE.zip \
  --sha256 SOURCE_SHA256 --case 000001 KOSPI YYYYMMDD
```

For each anchor, inspect the preceding five observations. Volume and turnover,
within-board turnover share, relative strength, range compression and higher
lows are calculated from each row's own close and trailing comparable history.
The anchor date selects a window; the anchor's price and later data are not
inputs. Use a separate matched archived plan for entry/risk eligibility.
This is directional evidence, not performance or new selection.

## December 4 replay

An actual pinned same-date native artifact gave one original TOP5 and no
new research approval, with one independent technical REVIEW and one additional
research WATCH. Only one archived name clears the common policy: no model
rank comparison is meaningful for this snapshot. The existing TOP5 did not
change. Do not infer that a December 7 bar reached the research band before
the actual session is complete and the source is verified.
