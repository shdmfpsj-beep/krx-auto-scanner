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

## Research CPU environment and November evidence

On Linux x86_64 (glibc 2.28 or later), with NumPy, SciPy, pandas and
scikit-learn already available, install the optional pinned CPU wheels into
an isolated directory. This is not used by production or the mobile preview.

```sh
python -m pip install --no-deps --require-hashes --target /tmp/ultimate-cpu \\
  -r research/premarket/ml_cpu_optional.txt
PYTHONPATH=/tmp/ultimate-cpu python research/premarket/november_cpu_benchmark.py \\
  --archive SOURCE.zip --sha256 SOURCE_SHA256
```

Training label endpoints exclude November (latest label October 30). The
21-date benchmark ranks the same price-only technical cohort. It does not
certify independent financial review, issuer exclusion, the operational
20-session duplicate record, execution, or regular-session data scope.
The 5-session +10% closing-price endpoint is not a fill or realized return.
Unobserved outcomes are censored and denominators are reported per model.

A separate all-November check of the existing compression signal on the
[pinned KRX artifact](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/47645104668/artifacts/15986295322)
found 79 symbol-day observations; 76 failed the fixed 5% geometry check,
2 of the remaining 3 never reached their band on the next session and 1
opened below the band with ambiguous access. No R1 or issuer eligibility
is inferred. The complete same-date archived operational comparison was
available on November 30 only; November 27 was a separate later replay.

Independently gated technical routes now rank an observed in-band snapshot
before a pullback waiting case. They remain unapproved research rows.
The compressed-repair route no longer revives a previously invalidated
structure. Existing native selection and approval gates are unchanged.

For a standalone PNG of an archived original TOP5, repeat
`--chart CODE CHART.png` up to five times on the mobile preview command.
This exports only candidate pixels already verified for the HTML preview;
WATCH, REVIEW and unapproved experimental charts are not exported.
