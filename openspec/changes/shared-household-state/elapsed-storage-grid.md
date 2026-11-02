# Align calendar PV energy with elapsed load hours

The genuine private 17:55:15 opportunity on focused writer `e76baa1` retained
inputs before issue, published exact-replayable PV and admitted household demand,
and coalesced in a fresh process with zero traced forecast-kernel calls and
unchanged committed state/checkpoint bytes. Storage explicitly remained absent.

Observational exception tracing through its original immutable runtime identified
`complete matching elapsed-hour PV grid required` in profiled storage. The native
calendar uses fixed five-minute positions. A forecast origin at second 15 makes
some PV steps cross the load model's elapsed-hour boundaries. The strict existing
integrator must continue to refuse that grid rather than treating missing or
misaligned intervals as zero energy.

Reuse the existing multiday interval splitter from a shared location in
`household_profiled_storage.py`. The multiday adapter delegates to it; the selected
component graph aligns both calibrated and raw storage inputs through the same
helper. It preserves contiguous coverage, exact native totals when no split is
needed, proportional within-step energy where a boundary splits a step, and the
original 576-step bound. PV products retain their original native steps and values.
The selected constant/profiled/raw storage kernels themselves remain unchanged.

- [x] Reproduce the real second-15 calendar/elapsed-grid failure with a selected
  component and original admitted-load fixture.
- [x] Reuse one existing splitter while preserving original PV-step shape checks
  and independent raw/calibrated failure boundaries.
- [x] Verify changed-adapter counterfactuals from the genuine retained facts:
  289 original PV steps become 312 storage steps, with preserved PV energy and
  24 correctly timed points in constant, profiled and raw storage.
- [x] Complete 59 independent/cache/storage/horizon checks, including the real
  offset-grid reproduction and calibrated/raw closed-step failure boundaries.
- [ ] Complete cold-custody checks from the corrected immutable package.
- [ ] Package/profile the correction without modifying fitted models or the
  admitted 24-hour load kernel; qualify a new genuine energy opportunity.
- [ ] Complete actual weather/thermal, restart/capacity/ownership/retention,
  migration and remaining full revision-4 requirements.

Evidence: `artifacts/shared-independent-publisher-load-20261102.local/` retains
the original genuine inputs/results and fresh-process trace, observational
`RETAINED_STORAGE_DIAGNOSTIC.json`, the red grid/step-contract regressions, and
`STORAGE_GRID_CORRECTION_ACTUAL_INPUTS.json`. The actual-input correction is
explicitly counterfactual and does not rewrite old originals or claim a new
as-issued forecast. Production's temporary completed-input mode is unchanged.
`STORAGE_GRID_FINAL_FIXTURE.log` records all 59 passing checks. The preceding
fault-injection fixture shared calibrated/raw arrays in its baseline and was
corrected to damage only the selected branch; that failed run is preserved.
