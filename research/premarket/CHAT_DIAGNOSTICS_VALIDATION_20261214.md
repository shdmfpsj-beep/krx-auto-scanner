# Diagnostic validation 2026-12-14

Code under test: 9eeba440276325380d12c8533d28b8152595fd60. Compared full source against ba8fb1b5ecf44ae214bf462cf9214c92c6db2f53: removing exactly the two added output lines yields byte-identical source text.

Local Python frozen-output projection used SHA256-verified artifacts 16614474159 (native pool), 16652973229 (plans), 16724199953 (WORK output). 31 unique plan/result codes matched; 29 native codes; 2 absent (005380, 012200). Seven nonempty bands and stops matched native values, upper-bound risk 2.892960462873674–4.986876640419948 percent. Adding the two fields and stripping them restored the original JSON exactly. WATCH 15, REVIEW 12, EXCLUDED 4, TOP 0. Existing delivery/trade/live/production/orders false and sends zero.

Missing-band diagnostic counts: RECOVERY_PENDING 17; NO_FRESH_CONFIRMED_PATTERN 9; NO_CONFIRMED_R1 6; PLAN_HYPOTHESIS_INVALIDATED_AFTER_TRIGGER 3; SUPPORT_ZONE_CLOSED_BELOW_AFTER_TRIGGER 3; EMPTY_EXECUTABLE_INTERSECTION 2; TOO_FAR_ABOVE 2; SUPPORT_EVIDENCE_OUTSIDE_CONFIRMED_WINDOW 1; STOP_STRUCTURE_INVALID 1. Counts overlap.

Scope: frozen-output projection only, not actual replay or new discovery; no new Actions run, no new official prices, no performance claim. Full replay with original inputs and comparison of all pre-existing output fields remains required. Do not loosen entry/stop/risk rules based on these counts alone.
