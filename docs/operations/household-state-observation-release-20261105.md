# Complete observation release preparation

## Measured source closure and guard corrections

A bounded read-only census of source `24ade3e` against the actually selected
native stage found **616 staged sources**, a **13,946,880-byte** Git archive and
an **88,472-byte** largest production source. All protected fitted-model and
native runtime source hashes matched the selected stage. The selected stage had
588 production sources. These are measured source facts, not activation proof.

The packager's finite source-count bound is now **640**, allowing the complete
closure with modest count headroom. The 32-MiB archive bound, per-file byte
bounds, private configuration checks and protected/native model checks remain
unchanged. Tests accept complete 616- and 640-source packages and reject 641
before staging; the older 600-source package and byte-custody checks remain.
The old fixed 601-rejection case was updated to test one above the new bound.

The component runtime descriptor now explicitly binds all eight observation
modules, the original collector/deadline and configuration acquisition module.
Changing any of those eleven execution dependencies invalidates a selected
component profile while leaving its model/profile bytes untouched. Runtime
descriptor refresh is separate from numerical or scientific qualification.

The first manifest checks refused eight candidate-checkout observation files
whose group-write mode came from checkout creation. Only those candidate source
files were normalized to 0644. No immutable-source check was weakened and no
retained capsule, stage, private configuration or live checkout was chmodded.
**53 packager/runtime checks pass**, including 14 new cases, under unchanged
512-MiB minimum/1-GiB preferred audit admission, 24 tasks and 90 seconds. Initial
refusal/failure logs are retained separately from the final passing run.

Private census, source hashes and qualification logs are retained under
`artifacts/shared-observation-release-20261105.local` in the main workspace.

## Actual unselected package

Committed source `a8101cf23256c64c6dd2e44a6f3f936ec968ba40` was staged at
`candidate-a8101cf/final` in the private release artifact directory. Deployment
digest is `4a74d82cd69bde27911a46ae162a17d47d53cc6647ec1426003d44e7205b8901`.
All 616 sources are present and verified. The source-mode preflight found no
additional production files needing normalization after the eight-file fix.

The actual incumbent had advanced independently through normal training since
the earlier census. Staging preserved that incumbent's fitted artifact
`f99742c2a15f46908678d533375afa7c6b3928fcb1bd40254b6c2f740ed61fcd`,
model runtime, receipt, protected/native source maps and forecast configuration
bytes. All 62 historical dispatch references plus that incumbent are retained
within the original 63-reference bound. No reference was retired, no source was
selected, and no live unit changed. These are same-model/source-package checks,
not model-skill or activation acceptance.

## Closed-stage qualification

**305 distinct closed-stage checks pass**: 172 metadata/catalog/request/packager,
102 original worker/observation lifecycle, 18 component runtime, and 13 exact
recovery cases. Critical modules load from the staged namespace, no production
imports leak back to the checkout, and every one of its 616 source hashes is
rechecked afterward. Test fixtures remain outside the package. Cold CLI tests
derive their implementation path from the staged module, not the test file.

The first runtime audit rejected pytest's checkout package initializer, despite
its 18 passing tests. The harness now explicitly loads that parent initializer
from the package, and the strict import audit passes; the guard was not relaxed.
Maximum recorded test-scope memory peak across the four passing groups was
172,560,384 bytes. Memory/task limit events were zero. Original audit limits and
pool deferrals were retained. Source/earlier overlapping tests are not added to
the 305-case count.

## Descriptor integration refusal

A component profile with only `runtime_sha256` refreshed was prepared and its
model/profile fields verified unchanged. The next guard correctly refused the
paired weather descriptor: the candidate differs from the reviewed weather
runtime in `deploy/weathernext-publish.timer`,
`openhab/scripts/household_job_run.py`, and
`openhab/scripts/weather_learning/site_calibration.py`. The admission runner
matches the separately qualified admission worktree, but that fact alone cannot
reidentify the reviewed weather runtime. No weather release/profile or trained
model was rewritten to make the guard pass.

The combined runtime descriptor and serving family are therefore **not ready**.
Reconcile the separate weather, resource-controller and observation authorities
while preserving the original scope and qualified admission behavior. Retain the
current candidate and failure evidence unchanged; build a fresh source/package
if reconciliation changes its bytes. Complete the paired descriptor proof and
storage-aware rollback before selecting anything.

## Exact weather runtime review preparation

The complete source remains the candidate; none of its three changes was
discarded to match an old approval. Read-only assessment against the retained
incumbent used at staging establishes:

- The site-calibration module's existing AST is unchanged after removing only
  the added `predict_retrospective` function. The addition retains an explicitly
  retrospective receipt and is used by the required thermal experiments.
- The admission runner is byte-identical to the separately qualified launcher
  worktree. Its default path still selects immediate admission; bounded waiting
  remains opt-in and cannot retry after a spawn attempt.
- The publication timer changes only its explicit UTC qualifier. The hourly
  phase remains 47 minutes; local DST semantics deliberately change. The actual
  systemd calendar evaluator passes both Denver clock-transition cases.
- All **25 production numerical source hashes** match the original reviewed
  manifest. All **eight selected weather model/admission pairs** pass the
  original retained-artifact loader and admission validator at their original
  admission clocks. These checks establish preserved original custody, not
  renewed serving validity, predictive skill or a new runtime approval.
- All **ten original gate evidence files** and every assessed original input
  hash are rechecked unchanged. All **616 staged source hashes** are rechecked.

**71 staged-source checks pass** across admission, cold launcher startup,
calibration, thermal residual experiments, weather selection and weather custody.
No production imports come from the external test checkout. Recorded scope peak
was 146,837,504 bytes with zero memory/task limit events. Two additional timer
checks pass. The earlier 305-case qualification is recorded separately.

The initial review harness lacked a fixture import path and its policy working
directory; its failures are retained. A stale cold-start stub also omitted
`start_scope`. The test now stubs both imports and obtains the implementation
from the imported module, so it checks the actual staged launcher. No production
admission, bytecode or immutable-source guard was relaxed.

Private drafts pin the candidate runtime, unchanged selected models, original
authorization and original gate references. Their release decision is
`PENDING_RUNTIME_REVIEW`, with no reviewer or review clock. The actual
`CycleWeather` constructor refuses them with
`original selected weather release identity required`. The original release,
profile, configuration, models and evidence remain unchanged. The original gate
results do not certify the changed runtime. No approved descriptor was authored,
and no combined descriptor, rollback or cutover qualification follows.

Evidence under the private release directory:

- `WEATHER_REVIEW_PREPARATION.private.json`, SHA-256
  `e3ea92a9dcac7853d093ae3bf011910ab35bb82c51127c338959b60b7c9dde95`.
- `WEATHER_DESCRIPTOR_DRAFTS.private.json`, SHA-256
  `c40f57e3c5dc5b378dba65b65c0ca91cdbf3d7a4671817e73173a000f2d5810e`.
- `WEATHER_REVIEW_VERIFIED.log`, `REVIEW_VERIFIED_WEATHER_REVIEW_V2_RESULT.private.json`
  and `WEATHER_TIMER_REVIEW.log` retain the final checks.
- `assess-weather-review.py`, `prepare-weather-drafts.py` and
  `test-weather-review-verified.py` retain the exact read-only/private procedures.

## Remaining operational requirements

The actual same-model stage and closed-source checks above are complete; combined
runtime descriptors, compatible rollback and operational qualification remain.

No package selection, unit mutation or new model admission follows from this
source correction. Compatible storage-aware rollback, paired operational
selection, startup/launcher qualification, coupled observation/forecast cadence,
actual consumer continuity and all full-plan acceptance gates remain open. An
older monitoring package/rollback is not observation-storage compatible merely
because it uses the same native fitted model.

The subsequent source-only handoff correction and executed negative old-writer
probe are recorded in `household-state-observation-storage-rollback-20261105.md`.
They do not modify this immutable package or qualify a complete rollback release.
