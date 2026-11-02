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
- [x] Verify cold worker/publication (74), numerical-original (16), checkpoint/
  recovery (21), and storage/independence/horizon (59) groups from the corrected
  immutable package.
- [x] Package/profile the correction without modifying fitted models or the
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

The final focused writer is signed `1439eb6a9a030a3af62a9edb8b94743c082a6af5`:
2,953 pinned files, five changes from the preceding load-qualified package.
Actual PV artifact bytes remain
`05b611406b1c4043f437084699e89bdc2c9114bb4d6fe5efe12b413fb3ac4224`;
only the private component profile's runtime pin changed. No registry slot or
operational source selection was consumed.

`artifacts/shared-independent-storage-20261102.local/` retains the genuine
18:10:15 opportunity: inputs retained at 18:10:09.268326, private forecast published
at 18:10:21.582596, all five PV/demand/storage products available, and exact
original numerical replay. A separate real process returned
`independent_forecast_already_published` with zero traced PV, demand, constant/
profiled-storage or weather forecast-kernel calls and byte-identical committed
state/checkpoint head. The deployed `de742965229b` UI parser accepted those actual
wire bytes and all 24 demand/SoC/captured-PV intervals. This does not establish a
genuine interrupted-before-commit recovery, weather/thermal independence,
scientific skill, physical calibration or operational selection.
