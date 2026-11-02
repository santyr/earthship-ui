# Preserve the original admitted load kernel

The first genuine independent PV opportunity retained a real available load
source, but its admission correctly refused the candidate runtime. The sole
difference was `household_ac_load_model.py`: adding the conditional 72-hour
projection had changed the original admitted 24-hour kernel's file identity.
The selected native producer still uses the original file and original model.

Restore the original 24-hour file byte for byte, SHA-256
`4d317f5f70c3d72acf77f556382dc2ae05e942ebaf738fba981d2e69c324c5b4`.
Place the conditional 72-hour projection in `household_ac_load_extension.py`.
Its 24-hour entry delegates to the admitted kernel; multiday evaluation invokes
the separate extension and retains its source through the candidate, outcome and
dispatch manifests. It preserves the original model clock, cutoff, expiry,
profile, 24-hour output and unvalidated multiday qualification. No new admission,
fit, selection, physical calibration or action-effect claim follows.

- [x] Reproduce the actual strict admission refusal from genuine retained inputs.
- [x] Restore the original admitted kernel bytes and separate the extension.
- [x] Verify real original load admission and all 24 demand points using the
  genuinely retained 17:35:15 input packet, as counterfactual replay.
- [x] Pass 46 load-model/artifact/horizon checks and 36 custody/cold-replay checks.
- [x] Verify affected outcome/dispatch runtime binding and old-source replay.
- [ ] Refresh the focused independent writer and actual selected profile without
  modifying fitted model or admission bytes; complete cold source checks.
- [ ] Observe a new genuine preissue opportunity with PV, load and storage
  preparation, retaining numerical originals and independent replay.
- [ ] Complete weather/thermal, recovery/capacity, ownership/retention, scenarios,
  consumer migration and every remaining revision-4 requirement.

Evidence is under `artifacts/shared-independent-publisher-20261102.local/`:
`GENUINE_LOAD_ADMISSION_INSPECTION.json`, `ORIGINAL_ADMITTED_LOAD_KERNEL.json`,
`ADMITTED_LOAD_EXTENSION_REGRESSION.log`, and `ADMITTED_LOAD_CUSTODY_FINAL.log`.
The first custody run (35 passed, one cold-replay failure) is retained separately:
the literal household package walker deliberately omits loose script imports, so
the new extension needed explicit roots in all three multiday runtime manifests.
The successful cold child proves it now uses its retained extension source.
An additional 21 outcome/dispatch checks pass in
`ADMITTED_LOAD_OUTCOME_REGRESSION.log`, for 103 affected checks across the three
bounded runs. The actual admitted kernel replay emits 24 projected demand points
with no refusal and preserves the exact original admission identity and clock.

The native release and its learner remain on signed `d2d5ca4`; no deployed model
or source path changes in this load repair. Production currently retains the
temporary completed-input writer mode documented in `healthy-preissue-handoff.md`.
Do not mark the final independent migration complete from these source checks.
