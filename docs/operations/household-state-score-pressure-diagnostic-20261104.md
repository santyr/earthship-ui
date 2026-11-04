# Thermal scoring pressure diagnostic — 2026-11-04

At 01:39 UTC, the selected `thermal-provisional-score.service` had failed its
01:38:20–01:38:32 UTC scheduled invocation. Its managed child scope was
`earthship-job-9d050a611f674c36a20236636d1b248c.scope`. The child reported
`score_withheld`, `validation_refused`, with the failure site at
`household_forecast_score.py:41`, the already-refused pressure latch. The scope
recorded 512 MiB peak memory, 10.468 seconds CPU and 11.833 seconds wall time.
The peak is consistent with reaching the admitted cap but does not identify
the first pressure refusal by itself. No original exception was preserved in
that diagnostic; its precise cause remains unproven.

The selected scorer remains the immutable native stage
`shared-native-complete-7b57367-20261103T231134Z/final`, deployment
`54e9dfe7431d73949c95d10803676230b3bc2611f703a7a62f91669f92150826`.
The learner timer's next scheduled run was 01:50 UTC. This inspection did not
reset its exhausted activation retries, trigger fitting, or change any limit.

The source correction gives the sampled pressure latch a fixed failure category
captured from the first exception. Later callbacks report that category rather
than replacing it with generic validation refusal. The latch stores no original
exception or traceback and continues to refuse the entire invocation. Existing
fixed-category filtering keeps dynamic exception text out of diagnostics.

All 11 `test_household_score_pressure.py` tests passed in 0.77 seconds through
the existing 256–512 MiB, 24-task, 90-second test wrapper. Added checks cover
worker-limit refusal, RAM headroom refusal and I/O refusal across subsequent
callbacks, including omission of original exception text.

This change is not deployed. Qualify an immutable scorer package before
selection, then verify scheduled diagnostics. Memory usage and the underlying
runtime failure still require investigation; the source test does not establish
successful scoring or completion of S20/S22.

## Workload and startup isolation

The read-only `measure-selected-scorer-model.py` capture in
`artifacts/shared-learning-reader-audit-20261104.local/` loaded and verified the
same selected native model under the existing 512 MiB cap. Its retained
`SELECTED_SCORER_MODEL_MEMORY.json` records 17,240 KiB peak RSS at startup,
88,844 after imports, 94,308 after selection verification and 101,460 after
model verification, completing in 0.897 seconds. No forecast, score replay,
fit or production write occurred. This isolates model loading only; RSS is
not whole-cgroup memory and does not establish whole-job headroom.

Tracing the coordinator schedule identifies the failed 01:38 invocation as
the **battery slot** (`minute % 10 == 8`), not the shared thermal outcome slot
(`minute % 10 == 1`). `run_battery_slot` catches an inner scoring error and
then invokes its latched guard, explaining how the original category could
be hidden at line 41. The precise inner failure still requires qualified
reproduction or the corrected deployed diagnostic. Investigate battery/solar
slot replay next; the service description alone does not identify the workload.

## Battery-slot startup isolation

The retained `measure-battery-plan-replay*.py` probes and their
`BATTERY_PLAN_REPLAY_MEMORY*.json` results are in the same private evidence
directory. Attempts 1–3 stopped on an empty current-stage candidate list before
any replay (`max()` on no candidates). These are probe setup failures, not
production failure reproductions. Attempt 4 measured battery runtime manifest
construction at 85,896 KiB peak RSS, then encountered the same setup limitation.
The production battery scorer returns waiting when current candidates are absent.

Attempt 5 measured the actual coordinator startup boundaries under the original
512 MiB cap and pressure guard: battery runtime manifest 85,804 KiB, full stage
verification 93,788 KiB, and verification of all 59 historical dispatch references
98,148 KiB peak RSS, 7.259 seconds total. It executed no outcome replay, fit or
production write. Startup alone did not reproduce the production peak.

The slot also invokes solar-storage, profiled-energy and captured-PV scorers.
Their individual workload boundaries and the final verifier remain to be
measured before attributing the failure to battery numerical replay. The slot
name identifies a coordinator branch, not a proven failing inner scorer.

## Profiled workload reproduction and source repair

`measure-private-slot-workers.py` runs the inner scorers with private state
directories and database readers that refuse queries. Battery and solar return
waiting below 100 MiB RSS. The profiled worker reproduces the original fixed
`oom_or_worker_limit` refusal at 122,656 KiB peak RSS; the run then stops rather
than clearing the guard. Production reports and original receipts are unchanged.

A separate instrumented profiled run records function boundaries and actual
cgroup memory in `PRIVATE_PROFILED_WORKER.jsonl`. It makes 411 `read_forecast`
calls, reaches 410,181,632 bytes cgroup usage, including 321,404,928 bytes file
cache, at 131,212 KiB peak RSS, and ends on its unchanged deadline. Diagnostic
wrappers add overhead; this run is not a timing-parity or numerical qualification.
Together the runs identify profiled discovery as an actual failing workload and
show repeated original-plan reads contributing file-cache pressure.

The source repair checks each content-addressed profiled forecast's runtime and
load-runtime manifests before opening its larger energy/plan dependency chain
in historical compatibility searches and new-sample discovery. It preserves
the full original reader, energy runtime check, replay, cohort and unchanged-file
checks for admitted candidates. A wrong filename/digest still refuses the read.
The current selected-origin validation path is unchanged. This is source-only;
private repaired-workload qualification and immutable deployment remain open.

The header regression and existing profiled scorer suite passed all nine tests
in 58.86 seconds through the existing 256–512 MiB, 24-task, 90-second wrapper.

## Repaired retained-workload execution

`measure-private-repaired-profiled.py` loads the repaired operational scorer
alongside the selected immutable dependencies, with private outputs and denied
database queries. `PRIVATE_REPAIRED_PROFILED.jsonl` records successful private
performance refresh at 01:51:27 UTC, zero scored outcomes, 128,652 KiB peak RSS
and 161,640,448 bytes cgroup usage at completion (76,189,696 bytes file cache).
The profiled call took 11.193 seconds after dispatch verification. Its original
pressure guard and the same 512 MiB cap passed. This is an isolated operational
source exercise, not a fully closed release or new mature-outcome qualification.

The normal learner's 01:50 invocation deferred at admission with status 75 and
entered its configured automatic restart state. No manual restart, retry reset
or resource change was made. This is not evidence that retraining ran.

A minimal rollout checkout based exactly on selected source `7b57367` contains
only the two operational scorer changes and tests, signed as `8dc73a2`. Its
initial cold test run correctly refused group-writable source files created by
the host umask (eight setup failures, twelve passes). Permissions of tracked
files in that new isolated checkout were corrected without source-byte changes;
the runtime guard remains intact. Closed packaging and deployment remain open.

## Minimal immutable repair stage qualification

After correcting only the new checkout permissions, all 20 header, profiled
scoring and pressure regression tests passed in 58.99 seconds under the original
test limits. The same-model stage was then prepared and verified in 23.135
seconds with 585 sources and all 60 historical dispatch entries preserved.

Evidence is under `artifacts/shared-profiled-score-repair-20261104.local/`:
`stage-native.py`, `STAGING_REPORT.json`, `qualify-closed-profiled.py` and
`CLOSED_STAGE_PROFILED.jsonl`. The unselected stage is
`native-state/shared-native-complete-8dc73a2-20261104T015413Z/final` beneath the
existing native state directory, deployment
`4e8207c9c016ed4018bfea1309e5ff3d3463d0267b0844f8c575e37ccaeb32bb`.
Same-model verification confirms identical artifact, fitted runtime, receipt,
protected/native source sets and configuration bytes. No live units changed.

The closed stage's private profiled run completed at 01:55:16 UTC, refreshed a
private performance report with zero scored outcomes, and reached 128,168 KiB
peak RSS under the same 512 MiB cap. It blocked database queries and made no
production writes. This verifies the closed package's workload, not fresh
outcome scoring or numerical prediction improvement. Family preparation,
reversible activation and subsequent natural scoring remain open.

## Source-only activation and invariant readback

The service family was prepared using the previous selection's exact interpreter,
common-capture reference and shared store. `FAMILY_REPORT.json` records preparation
in 36.212 seconds with no live-unit changes at that point.

The first activation attempt reached a quiet window but its external owner
`4494f481605e4d3983ee1e2a67efba03` could not admit the verification job for RAM
headroom. Reservation cleanup finished with request `release`, status `restored`;
the previous selection remained intact. This was not a successful activation.

After that attempt was terminal and cleanup verified, orchestration was retried
with its cap reduced from the previously used 768 MiB preference to the existing
256 MiB minimum. Model/scorer/forecast limits and retry budgets were unchanged.
The existing guarded reservation/source-upgrade procedure completed successfully
and selected stage `8dc73a2`, deployment `4e8207c9...`. No manual fit, equipment
action or forced service execution occurred. `SOURCE_ACTIVATION_READBACK.json`
retains the exact selected stage and terminal activation result.

`POST_ACTIVATION_INVARIANTS.json` verifies exact equality of memory, swap, task,
CPU, nice, I/O-weight and service-timeout properties for forecast, scorer and
geometry services. Pending activation-retry file bytes remain identical and
attempts remain two. All three existing timers are active. The original stage
`7b57367` and its service family remain retained for guarded rollback.

The repair is deployed. Natural forecast publication and scheduled outcome
scoring, including the next battery-slot profiled workload, remain to be
observed separately before declaring this runtime repair qualified over time.

## First natural post-activation service results

The forecast preparation service naturally ran from 02:09:18 through 02:10:13
UTC and exited zero. The current thermal scoring slot naturally ran from
02:11:00 through 02:11:35 UTC and exited zero. These are terminal service
results, not proof of new mature outcomes or of the repaired battery-slot run.
`FIRST_NATURAL_SERVICE_RESULTS.json` retains their service properties and the
observed state's byte hash and original forecast clocks.

The publisher's 02:10:10–02:10:34 UTC invocation exited zero and reported
`source_state_published`. Its OpenHAB projection readback confirmed state
`71a785efedd1f933ee6d9ce569fc2e26a499272aba9a1934d51d2ef80473ada3`
at 02:10:33 UTC. This source-only state retained forecast origin 02:00:15 and
expiry 02:15:15 UTC. It has no whole-root numerical emission confirmation.
The initial `verify-natural-publication.py` probe refused the missing marker;
that is not passing fresh-forecast qualification and no marker was manufactured.

Fresh numerical publication after activation and the next battery-slot profiled
execution remain open. Source-only projection confirmation and successful
thermal-slot exit do not satisfy those separate requirements.

## Capture refusal diagnostic gap

The actual publisher result for 02:10:33 UTC records
`independent_forecast_inputs.reason=preissue_capture_refused` and preparation
`preissue_inputs_unavailable`. The source-only fallback therefore explains why
that publication retained the earlier forecast. It does not identify the
underlying capture exception. Existing `last-score-result.json` separately
records natural shared energy scoring at 02:11:22 UTC, nine sampled origins and
two source queries; this belongs to the calibrated-energy outcome owner and
must not be conflated with the thermal-slot service result.

The source correction reuses `_preparation_failure` on the capture-refusal
branch. It preserves the fixed reason and source-only behavior and adds the
same bounded code/module/function/line metadata already used for later
preparation failures. It exposes no exception text, locals or absolute paths.
Both focused capture-miss tests pass in 1.29 seconds under the existing test
limits. This diagnostic change is not deployed; fresh numerical publication
and the precise capture failure remain unresolved.

## Writer/checkpoint revision mismatch and correction

Read-only checkpoint validation with the retained Python 3.12 interpreter
confirmed that the new capture snapshot carries revision
`8dc73a2c46fc2817ef7ba63c143acde0e2e42f3d`, whereas the installed writer still
supplied `7b57367be77c3b41cd52f54e298ab96eb336f53a`. `_restore_capture` requires
these to match. `WRITER_CHECKPOINT_REVISION_MISMATCH.json` binds the actual
handoff/checkpoint IDs and both revisions. An earlier probe using system Python
refused deterministic gzip validation; it was not evidence of corrupt originals
and did not change them. The original-interpreter probe passed.

At 02:18:44 UTC, `align-writer.py` aligned the writer's source path and revision
with the selected native stage. It verified exact equality of the old/new
component numerical runtime manifests before mutation, held the existing learner
and writer locks, paused and drained the path-triggered writer, preserved exact
override bytes, atomically replaced the override and reloaded definitions.
The existing path trigger was restored active, with no manual service start.
`WRITER_ALIGNMENT.json`, `writer-before.conf` and `writer-aligned.conf` retain
the result and rollback bytes. Model/profile/weather selections and original
checkpoint validation remain unchanged. Fresh publication still needs readback.

This exposed an incomplete source-upgrade integration: preserving the old writer
revision is incompatible with new-revision common capture. Future native source
upgrades must coordinate this writer revision or refuse an unpaired selection;
automatic enforcement and its regression test remain open.

## Natural repaired battery-slot result

The 02:18:20–02:18:33 UTC scheduled scorer invocation completed successfully.
`NATURAL_BATTERY_SLOT_RESULT.json` records its actual result: profiled production
performance refreshed with two matched outcomes; battery, solar-storage and
captured-PV each returned waiting for a current origin. This verifies natural
execution of the repaired profiled workload. Two is the report's matched count,
not a claim of two newly matured outcomes or improved skill. No limits were raised.

## Confirmed natural numerical recovery

The aligned writer's next natural cycle completed at 02:21:14 UTC. Its result
records `inputs_retained`, numerical originals retained and preparation
`published`. The independent read-only verifier then validated the committed
state and original preparation under the retained interpreter and original
resource limits. `NATURAL_PUBLICATION.json` records:

- State `50fbf50ae7c6790a6c9d0447031ffa45ec6680e8347353b7f5de464550bd8c8f`.
- Forecast origin 02:20:15 UTC and original expiry 02:35:15 UTC.
- Whole-root confirmation
  `7c5acec458e12380517ac1a1cc2992193e76b876b2b1cb9890c4a40d6b59ab0b`.
- Original preparation
  `b5d52934933a2697e7001fe75d4b0090b11f4a0b079b5aa82cdcf07f5eecb947`.
- Unchanged thermal artifact
  `fd31c55620427315286ce1fcf4fad7b6f286efe77d9c9e54477dd1e92edc2c7f`.

This proves post-alignment natural numerical publication and retained
preparation/confirmation correspondence. The verifier did not execute a cold
numerical replay, and this single cycle does not prove sustained performance
or close the full shared-state plan.

## Source-upgrade pairing guard

The source-only upgrade path now checks the effective installed common-capture
writer before qualification and again immediately before selecting the new
family. Common capture requires both preparation/capture flags and exactly one
writer revision matching the proposed stage's code revision. Missing, duplicate,
different and equals-style overriding revision arguments refuse selection.
Legacy upgrades without common capture retain their existing behavior.

All 38 source-upgrade tests passed in 0.60 seconds under existing test limits.
The read-only `check-pairing-guard.py` additionally accepted the actual aligned
writer and refused the saved pre-repair override. It verified the effective
command remained unchanged; `PAIRING_GUARD_READONLY_CHECK.json` retains its hash.

The guard is source-only and not deployed. The authorized paired procedure must
prepare the writer consistently before source activation, keep its trigger
paused across the handoff and restore both sides on failure. This check does not
replace that transaction. Qualification of the next immutable package, inclusion
in selected source activation, and equivalent coverage for other model/family
transition entry points remain open.

## Common installation invariant

The common `_install_files` path now applies the same writer-revision check
whenever the verified target family has common capture. Its existing
`unchanged()` boundary checks pairing before any replacement and after each
owned replacement. Thus source upgrades, model-family installation and reverse
handoffs using this installer all require the target capture revision to match
the effective writer. Families without common capture retain their existing
behavior. The installer does not edit the writer or substitute a revision.

Two new transaction fixtures verify that a mismatch prevents all file changes
and that pairing drift after the first replacement restores the original unit
bytes. The combined handoff/source-upgrade suite passed 44 tests in 9.33 seconds;
the serving-upgrade suite passed 31 tests in 49.77 seconds under original test
limits. Existing model identity, partial-failure rollback, reload and timer
checks continue to pass.

This remains a source-level correction. A rollout must qualify the closed
package and coordinated writer selection, and verify that selected learner and
activation entry points actually use the guarded installer. Retained older
immutable runtimes are not retroactively modified or claimed to have this gate.

## Minimal guard rollout preparation

Minimal source `c73052e07545a0344a70cae14ff0764b97939ad5` is based on the actual
deployed `8dc73a2` source and changes only the two installer/source-upgrade
modules and their tests. All 75 pairing/handoff/serving-upgrade tests passed
in this isolated checkout in 57.42 seconds under original test limits.

`artifacts/shared-writer-pairing-20261104.local/` retains preparation scripts
and reports. Its unselected stage
`native-state/shared-native-complete-c73052e-20261104T023033Z/final` has deployment
`6870c9b2a5c5cd8d3cf5a8076c78a9da82e31c75ce78fb3ac08b328e5a5d121b`.
Staging verified the exact unchanged model/artifact/runtime/configuration,
585 sources and all 61 historical dispatch references in 24.082 seconds.
Service-family preparation preserved interpreter, shared store and common
capture and completed in 36.898 seconds. No live selection changed.

`PAIRED_WRITER_PLAN.json` binds the actual writer override and planned replacement
by SHA-256. It verifies equal component numerical manifests, refuses the current
writer for the proposed capture revision and accepts the planned paired writer.
The old override and replacement are retained as `writer-before.conf` and
`writer-planned.conf`; neither was applied by preparation.

`INSTALLED_GUARD_ENTRY_POINTS.json` records source hashes for the effective
learner and an actual external-owner instance. Both currently resolve to the
older `shared-admission-observability-20261103` checkout without the guard.
The initial template-only `systemctl show` request was refused; the audit used
an instantiated owner unit and completed. Full rollout must update and verify
these source bindings as well as the paired writer/native selection. Current
production remains on the recovered `8dc73a2` release; activation, normal runtime
verification and coverage closure are still open.

## Guard release activation attempts — restored, not selected

The paired operator procedure and each failure receipt are retained in the
guard-release evidence directory. No attempt selected `c73052e`:

- Attempt 1 refused the existing writer lock before replacing configuration.
- Attempt 2 restored the path after its 60-second drain expired. The established
  paired procedure's 120-second drain policy was restored for later attempts.
- Attempt 3 refused group-writable installer files restored by Git before
  publishing a reservation. Only isolated tracked-file permissions were corrected;
  bytes, commits and immutable stage contents stayed unchanged.
- Attempt 4 reached reservation but the combined controller/activation child
  exceeded its 256 MiB orchestration cap. The original pair was restored.
- Attempt 5 used 512 MiB orchestration memory, within the earlier activation
  profile's 768 MiB ceiling. Production forecast/scorer caps were unchanged.
  It reached quiesced handoff but refused `source geometry handoff window elapsed`.

The last private failure traceback identifies repeated family verification
inside `_install_files.unchanged()`: `family_api.verify` revalidates all 61
historical dispatch stages through `read_score_dispatch`, and its original
geometry deadline guard refuses the elapsed window. This is a measured
installation-latency blocker, not a reason to extend the original boundary.
Reduce duplicate verification work while preserving original custody before
retrying; do not suppress the guard or raise service budgets.

`RESTORED_AFTER_WINDOW_REFUSAL.json` confirms selected stage `8dc73a2`, exact
original writer bytes restored, reservation `restored` and writer path active.
The prepared learner/owner source overrides were not applied. Thus the
recovered production pair is preserved, but the new installer guard remains
unselected. There was no manual fit or activation-retry reset. The next work
is bounded verification reuse and renewed qualification, followed by the
coordinated rollout and effective entry-point checks.

## Transaction-local historical verification reuse

`household_dispatch_validation.py` now scopes historical dispatch validation
to one `_install_files` transaction. First use fully validates each historical
stage. Subsequent dispatch reads retain fresh deployment-pin, cycle/configuration,
current-stage and deadline checks, while reusing only the already verified
historical schema result. No numerical output or model execution is cached.

Before installation returns, every reused historical root receives another
full stage verification and stable manifest readback. This final pass runs
inside the existing file transaction's exception boundary, before reload or
timer restoration; refusal restores the original unit bytes. Scope exit and
exceptions discard the bounded metadata. Outside this scope the normal full
verification path remains active. The caller's existing quiesced-timer and
admission contract remains required.

The 48 scope/handoff/source-upgrade tests pass in 10.99 seconds, including
changed-original final refusal, isolated nested scopes, distinct pins, and
rollback of all changed unit bytes on a failed final pass. Another 13 existing
dispatch/capacity tests pass in 1.28 seconds.

`DISPATCH_REUSE_READONLY_MEASUREMENT.json` records four reads of the actual
61-root staged graph: 5.631 seconds for first validation, 0.216/0.214/0.214 for
reused reads, and 4.971 for the final cold pass. All returned identical dispatch
content; exactly 122 full historical-stage verifications occurred (first plus
final), with 101,888 KiB peak RSS and 11.245 seconds total under the existing
512 MiB cap. This read-only benchmark changed no production state and executed
no installation or numerical replay. Closed packaging, full-install latency
qualification and paired rollout remain open; the original handoff deadline
and production limits have not been extended.

## Closed optimized release qualification

Minimal source `933649c7d444ff80f0965cadbfa8b4cc3e5f2780` combines the unselected
pairing guards with transaction-local historical verification reuse. Its
isolated checkout passed all 92 scope, pairing, handoff, serving-upgrade,
dispatch and capacity tests in 59.72 seconds under original limits. Tracked
source permissions were normalized before qualification; no source bytes or
guards were changed for that normalization.

The unselected immutable stage
`native-state/shared-native-complete-933649c-20261104T025849Z/final` has deployment
`60f406930724f88eb0effa9a0a6ecfe45a95ef95570cf707ad527cc857f5b4b9`.
`artifacts/shared-install-reuse-20261104.local/STAGING_REPORT.json` records
586 sources, 61 historical dispatch roots, preserved fitted model/runtime,
protected sources, configuration bytes and original receipt, and preparation
in 22.240 seconds. Its service family preserves the actual interpreter,
common-capture reference and shared store and was prepared in 36.367 seconds.

The benchmark executed the new closed stage's own modules against its real
61-root graph. It retained identical dispatch content across four reads,
validated 61 roots initially and all 61 again at final cold verification, and
completed in 11.181 seconds at 102,320 KiB peak RSS under the existing 512 MiB
cap. First validation took 5.552 seconds, reused reads 0.213–0.236 seconds,
and final verification 4.965 seconds. No installation or numerical replay was
executed by this measurement.

`PAIRED_WRITER_PLAN.json` preserves the actual override and prepared replacement
hashes, verifies equal component numerical runtime manifests and checks that
the proposed revision accepts only the matching planned writer. No production
selection changed. Full-install window qualification, coordinated activation,
learner/external-owner source binding and natural-operation checks remain open.

## Optimized paired guard activation

The optimized `933649c` release completed the existing guarded handoff without
extending its geometry deadline or service limits. Terminal paired readback at
03:09:43 UTC confirms deployment `60f40693...`, matching native/writer revision,
unchanged model and active writer path. `PAIRED_ACTIVATION.json` and
`SOURCE_ACTIVATION_READBACK.json` retain exact selections. The transaction uses
the established 120-second drain policy and 512 MiB orchestration cap within
the prior 768 MiB ceiling. No manual fit or learner invocation occurred.

`ENTRY_POINTS_ACTIVATED.json` records binding of the idle learner and actual
external-owner instance to the clean signed checkout. The learner override and
owner template drop-in were applied under the learner lock, with prior bytes
retained, no active PID and unchanged resource properties. Config, timer, retry
and model parameters were preserved.

`POST_ACTIVATION_GUARD_COVERAGE.json` verifies effective entry-point paths and
installer/source-upgrade/dispatch-validation module bytes against the immutable
stage. It verifies matching writer revision/source and unchanged native service
resource properties. Retry file bytes remain identical, attempts two. Older
immutable runtimes remain untouched and are not claimed to contain this guard.

This proves paired selection and effective entry-point coverage; the full
handoff completed under its original guard. Subsequent natural publication,
scoring and the learner's pending lifecycle remain separate open requirements.

## Natural operation and learner admission defect

`FIRST_NATURAL_THERMAL_SCORE.json` retains the actual 03:11 result: one mature
one-hour outcome scored for original state
`988adb5c1195091bd958f76663f9c0e365bfdf18a4b1823fc51e1af99096e362`,
with performance published and ten sampled origins. This is a retained outcome,
not a count inferred from a successful service exit.

The naturally committed 03:15 bundle has a whole-root confirmation but no
available thermal component. The first verifier refused its thermal-presence
assertion. `NATURAL_PUBLICATION_PARTIAL_DOMAINS.json` records the validated
original preparation, origin 03:15:15 UTC, expiry 03:30:15 UTC, state
`1270b5166c6c01fd293ea57ea1f502f269e762347f93f42de7de001279cf4bdc`,
and confirmation `cbb70975a1cb0dbf8d1dd85c4be769519a45fce45a8f0d67725fb4a1e0dd5664`.
Thermal status is `selected_thermal_numerical_preparation_unavailable`.
No cold numerical replay ran; whole-bundle publication is not all-domain success.

The learner's last failure ended during measurement capture in 1.177 seconds,
before fitting, with a generic RuntimeError. `CAPTURE_PREFLIGHT.json` verifies
the retained attempt's present configuration/resource preflight under the exact
collection profile and system Python 3.14.4, with no data query, capture or fit.
It does not prove the configuration's historical state at failure time.

`NESTED_ADMISSION_PROBE.json` reproduces a current scheduling defect with no-data
processes and original budgets. The 512–2048 MiB parent was admitted at
1,260,388,352 bytes while using 17,170,432 bytes; its child then refused the
unchanged 268,435,456-byte collection minimum with exit 75. The report binds
host availability, sibling commitments, pool usage and the unchanged 3 GiB
reserve. The parent can consume remaining admission headroom before requesting
its required child. This is consistent with the generic earlier capture failure,
but does not prove that failure's exact cause: child stderr was discarded.

Phase/child budget coordination and bounded child-defer diagnostics remain to
be fixed and qualified. Do not raise caps, remove reserves, silently lower child
minima or reset activation retries. Normal learner execution and full thermal
publication remain open requirements; no production data or model changed in
these diagnostic probes.

## Conservative planned-child admission repair

The job launcher now accepts an optional `--child-minimum-mib` requirement.
Without it, allocation is unchanged. With it, the pool calculation leaves the
child minimum unallocated and the host calculation budgets both the parent's
full possible growth and its committed cap before leaving the child minimum.
The parent minimum is never lowered, neither cap can grow beyond the original
request, and the host reserve remains unchanged. This is conservative planning,
not a lease: sibling growth or new jobs can still cause a legitimate deferral.
The fixed collection profile cannot itself request extra child headroom.

The canonical six-hourly service template declares a 256 MiB child requirement
alongside its unchanged 512–2048 MiB parent range. Collection exit 75 now raises
the typed admission deferral; normal learner CLI results preserve it as
`daily_native_refresh_deferred`, exit 75, with a fixed reason and no private
worker text. Other worker failures and explicit activation error paths retain
their existing failure behavior. No activation attempt budget is reset.

All 85 budget, launcher, worker-admission and learner regressions passed in
3.75 seconds under original test limits. Tests cover a parent growing to its
entire cap before child admission, pool commitment accounting, parent minimum
refusal, malformed hints, unchanged default allocation, and retained CLI
deferral output.

`PLANNED_CHILD_ADMISSION_PROBE.json` records a no-data parent/child run under the
same original learner and collection limits: the child was admitted and exited
zero. It executed no acquisition, fitting or production writes. This qualifies
the resource path, not model fitting or all contention conditions.

The repair is not deployed. The next immutable rollout must preserve original
service limits and add the child requirement to the **effective installed**
learner command, not merely change its source checkout or template. Verify the
next normal scheduled workflow and retain any legitimate deferral separately
from model/activation failure. Thermal numerical unavailability remains a
separate unresolved issue.

## Bounded thermal preparation diagnostics

The thermal preparation fallback now retains a bounded operator diagnostic:
phase, a fixed recognized error code (or `unclassified`), and the last four
module-basename/function/line frames. Exception text, locals and absolute paths
are excluded. It accompanies the worker result, not the numerical original,
ForecastBundle or thermal status schema. Original source rechecks, sticky
failure behavior, independent-domain publication and all clocks remain intact.

Seven focused regressions passed in 76.27 seconds through the managed test
launcher with the supported Python 3.12 environment and original 90-second
budget. They exercise real preparation kernels with synthetic thermal faults,
coupled weather/thermal availability, and transport of the diagnostic through
successful independent publication without contaminating numerical receipts.
This is source qualification only; no diagnostic has yet been observed from
the selected production worker, and the actual thermal cause remains unknown.

The changed worker belongs to the component runtime manifest. The next paired
rollout must rebind its component profile and common-capture configuration to
the new immutable runtime, preserving model/config semantics and original
freshness. Reusing the old profile would correctly refuse preparation. The
pending learner child-headroom flag also needs an effective installed binding.

## Closed diagnostic release and actual owner topology defect

Minimal signed release `a81a8ba` extends selected `933649c` with the capture and
thermal diagnostics and planned-child admission repair. Closed-source tests:
85 admission regressions passed in 3.46 seconds; nine actual-kernel/capture and
publication cases passed in 76.12 seconds. Original managed budgets were used.

The unselected stage `47f3398b...` retains the same fitted artifact, original
model receipt, configuration bytes, protected/native runtime sources and 62
historical stage references. Its 586 sources passed full staging verification.
Runtime-only component/weather descriptors were verified against the closed
package, preserving model profile fields, scientific gates and the literal
conditioning descriptor. A matching family, paired writer plan and learner
child-flag plan are retained in
`artifacts/shared-thermal-diagnostic-20261104.local/`.

The first activation invocation imported lifecycle code from the immutable
stage, which correctly refused its missing Git checkout before reservation.
Original selection, writer bytes, active path and retry bytes were verified.

The corrected invocation exposed a prior deployment defect: the owner source
binding drop-in conflicts with `verify_manager_domain`'s explicit no-drop-in
contract. Prior source-path/byte verification did not exercise this actual
manager guard and did not prove functional owner readiness. The owner refused
before status creation or any timer pause. Its terminal journal, pinned source,
dead owner, unchanged family targets, active timers/path and unchanged retries
were checked. Explicit operator reconciliation records that no-arm case; it is
not represented as an original manager restoration receipt.

`OWNER_CONSOLIDATION.json` records moving the same effective source binding into
the full template and removing the retained redundant drop-in under the daily
lock. Effective commands, source and resource properties are byte-for-byte
equivalent; no service was started. The next actual owner passed its topology
guard, reserved successfully, and later produced its own restored receipt after
the source handoff was cancelled by the memory-pressure guard during imports.
The original writer and selection were again restored and retries unchanged.
That refusal did not retain enough counter detail to distinguish host OOM from
worker memory-limit events. The orchestration lacked its established one-thread
environment. A subsequent guarded attempt restores that environment, keeps the
same 512 MiB cap, and retains before/after resource events. Its outcome remains
unproven until the actual terminal result is inspected.

No new model was fitted or selected in these attempts. The learner/owner V2
entry-point plan uses the full owner template, preserving the no-drop-in guard.
It remains uninstalled pending successful paired source selection.

## Measured orchestration repair and full reload verification scope

The single-thread attempt's retained cgroup counters show the actual 512 MiB
limit was reached: `max` rose from zero to five, peak was 536,870,912 bytes,
and OOM/task counters stayed zero. Its manager restored the original family.
This establishes a worker memory-limit event for that attempt, rather than
attributing it to host OOM or assuming thread settings alone fixed memory use.

The next controller keeps only the existing lightweight NativeSelectionReader
in the outer process. The **original** quiet-window function and all its guards
run in a short-lived helper which exits before activation imports. The resource
cap remains 512 MiB/24 tasks/600 seconds. Measured memory fell to 15,478,784 bytes
during writer drain, and the complete attempt peaked at 325,906,432 bytes with
zero memory/task-limit events. No cap or reserve was raised.

That attempt reached actual file installation/reload but refused the unchanged
geometry deadline in the final effective-family history read. The exact failure
is retained in `source-upgrade-failure-2944958f410848c2914c7a9d58053ede.json`.
`DEADLINE_REFUSAL_CLEANUP.json` verifies the original family, exact writer bytes,
active timers/path and unchanged retry bytes. The new source remains unselected;
the learner child flag and V2 source bindings remain uninstalled.

The remaining redundant reads were outside the previous file-only verification
scope. The pending source repair spans the whole coordinated reload: it reuses
historical verification across file installation and effective checks, retains
the original cold pass before reload, and adds a mandatory cold pass after
effective checks/preparer enablement inside the existing rollback boundary.
Standalone file installation retains its original scope. Current stage,
manifest, configuration, writer pairing and geometry guards remain fresh.

All 53 installer/lifecycle/dispatch regressions passed in 52.89 seconds, followed
by 91 source-upgrade/serving-upgrade/handoff checks in 68.74 seconds under the
original managed budgets. New composition cases prove warm reuse spans reload,
cold checks occur before reload and before completion, changed history after
reload restores original files, an enabled preparer lease is undone, schedules
restore only after rollback, and cache admission ends with the invocation.
This qualifies source behavior, not a successful live handoff or its timing.
Closed packaging, measured full-family verification and the guarded rollout
remain the next required work. All S00–S22/G0–G7 closure requirements remain in
scope; these fixes do not complete the shared-state plan.

## Complete reload-scope release selected

Signed minimal release `9effd7b` carries the diagnostic/admission package plus
the complete reload verification scope. Closed-package checks passed: 53
installer/lifecycle/dispatch cases in 52.61 seconds and 91 source/serving/handoff
cases in 71.68 seconds. Both retained cgroup reports have zero limit events.

The stage contains 586 sources and 62 historical references. Staging verifies
the same fitted artifact `fd31c556...`, original model receipt, configuration,
protected/native source identities and original history. Existing component,
weather and conditioning descriptors from the previous reviewed runtime are
reused literally after verification against the new package. No scientific
gate or model selection was changed.

`REAL_FAMILY_SCOPE_BENCHMARK.json` verifies real old/new families through six
reads and both cold passes in 18.390 seconds. Repeated reports match. Initial
verification took 5.945 seconds, warm reads about 0.46 seconds, and the two cold
passes 5.057 and 5.081 seconds. Peak was 78,729,216 bytes with zero limit events.
This read-only test performed no numerical replay or installed-file mutation.

The same guarded paired activation then completed under the original geometry
deadline. At 04:27:42 UTC, effective native selection and writer revision both
advanced to `9effd7ba81c8541f1a8166c3ed712338fa08b977`, stage
`shared-native-complete-9effd7b-20261104T041538Z/final`, deployment
`d298a7111952634ad902ec9e51eec4fcc103c2f123edaadc37449c4f0aa62860`.
The external owner recorded `restored`, and the writer path resumed. The
orchestration peak was 288,083,968 bytes under the unchanged 512 MiB cap, with
zero memory/task-limit events. No service or learner was manually started.

At 04:28:12, the idle learner and full-template external owner were bound to
the clean signed release under the daily lock. The effective learner command
now includes `--child-minimum-mib 256`; parent range, collection minimum, caps,
reserve, timers and retry file are preserved. The owner has no drop-ins.
`POST_ACTIVATION_VERIFICATION.json` at 04:28:32 verifies actual selected paths,
critical source bytes, matching writer/common-capture context, original config,
resource properties and exact unchanged retry bytes (attempts two).

Evidence is retained in `artifacts/shared-reload-scope-20261104.local/`, including
original/planned binding bytes, tests, staging, descriptor review, benchmark,
activation, resource events, external restoration and postconditions. The
writer's first postactivation result was `awaiting_completed_common_capture`;
that is not numerical publication or thermal recovery. Observe the next normal
capture/preparation and learner workflow before claiming those requirements.
The broader shared-state plan, retention lifecycle, coupled qualification and
remaining consumer migration are still open.

## First natural complete publication and pending learner

The first scheduled capture from `9effd7b` completed at 04:30:14 UTC. Its writer
finished at 04:31:27 with numerical originals retained and forecast published.
`FIRST_NATURAL_PREPARATION.json` independently reads the exact confirmed root
and validates its retained original preparation without inference/replay:

- State `019bb19e8c1bf702885cb4f18f5f5bf9b037faa15e6b118356e9667399537cc3`.
- Bundle `03e2059950cd05755bc885e28566afff8a5a9dba971bebe6f4d97ff043054b64`.
- Origin 04:30:15, original expiry 04:45:15, publication 04:31:14 UTC.
- Confirmation `f8db8458e4ee72697b939d3be9959b7c3d25cfc8249aba13d77939d686bc6f68`.
- Preparation `8c4085e4a11f124305393164b17f8c6862f7fa534d5043a10c10593051953c25`.

`FIRST_NATURAL_COMPONENTS.json` verifies all nine products are present: potential
and remaining-day PV, household demand, reported SoC, captured PV, outdoor
temperature, solar radiation, hallway air temperature and mass-proxy temperature.
All eight component statuses are available, including thermal/weather/detail.
Products retain **conditional** quality; availability does not establish new
scientific qualification. The thermal artifact is still `fd31c556...` and no
thermal failure diagnostic was emitted in this cycle. This does not determine
the cause of earlier intermittent thermal refusals; the diagnostic remains
installed for subsequent failures.

The supplemental inspection first deferred before execution under the existing
RAM admission rule while a natural writer was active. After that writer ended,
its first execution refused a formatting error in the inspection script (a
product list was treated as a map). The corrected V2 inspection validated the
same immutable root. Neither attempt recomputed predictions or mutated
production, and no resource limit was lowered or bypassed.

`LIVE_UI_READBACK.json` at 04:39:57 records HTTP 200 for five SPA route responses,
the shared-state API and the calibrated-energy performance API. The state API
served producer revision `9effd7b`, schema v1, 400,631 uncompressed bytes, below
the 512 KiB bound. This is API/route delivery evidence, not browser rendering or
a viewport audit.

`NEXT_NORMAL_LEARNER.json` reads the installed
`thermal-native-six-hourly.timer` directly from the manager: next trigger is
2026-11-04 07:50:00 UTC (00:50 America/Denver). Its service remains the original
terminal failure from 02:20 UTC; no manual start or failure-counter reset
occurred. Effective admission/source fixes are installed, but normal capture,
fitting and activation remain unverified until that scheduled workflow runs.
All broader plan acceptance and sustained-operation requirements remain open.
