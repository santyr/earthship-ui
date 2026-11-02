# Pre-issue forecast intake capture

The existing component writer has an opt-in capture phase for its source-handoff
path. It runs under the existing worker and intake lease before original decoder
qualification. It freezes inputs without executing models or publishing a new
forecast. The default source-only mode remains unchanged. This source is not
selected in production.

`--shared-independent-capture` requires the existing published shared-state owner
and source-handoff store. The phase reads the selected native deployment, cycle
and original forecast configuration, checks their literal deployment pins, and
uses that configured archive/site for the native near forecast. It neither calls
a provider nor introduces another source, timer or service. Selected weather and
PV owners are optional; explicit absence preserves available native and energy
originals instead of requiring a thermal plan or an unrelated specialist.

The private `earthship-frozen-forecast-intake/v1` capsule retains the entire
original source handoff, its typed forecast input snapshot, exact selected PV
profile/model/physical configuration bytes and runtime manifest, and optional
native calendar originals. When selected weather is available, its existing
pre-issue retained blob is referenced rather than duplicating its full archive
sources. Without that specialist, the original native forecast is retained
directly. Neither case grants numerical selection or publication authority.

Both kinds of input use the existing content-addressed `weather-blobs` storage,
publication lock, object count, disk reserve and configured shared quota. No new
bucket is added. The original native handoff remains within its existing 1-MiB
bound; the new private capsule uses the existing 16-MiB blob bound. Neither quota
nor any service/job resource limit is raised. Actual readback/signature clocks
must establish retention by the issue time. Late completion leaves immutable
orphan evidence and no successful reference or forecast pointer.

Retained native geometry can be decoded from the exact saved calendar bytes
without opening a current cache or invoking astronomy. The existing calendar
validator still checks source identity, site, native runtime and original
availability. The archive catalog records the input capsule's weather-blob
dependency and original producer references. This closes storage edges; it does
not claim original numerical replay or complete consumer/retention qualification.

After capture, the existing consumer still verifies the original producer/runtime,
replays the original power decoder, updates physical facts, retains the existing
forecast and its expiry, and closes the intake lease before OpenHAB projection.
The writer reports a bounded retention reference and input identity separately.
A capture miss leaves that established source-only behavior available. A shared
source/resource refusal remains fatal on the existing common guard's recheck.
Capture itself does not run or approve a forecast.

Software evidence under
`artifacts/shared-independent-coordinator-20261102.local/` includes:

- `INTAKE_CAPTURE_CORE_FINAL_2.log`: 78 capture/source/writer cases in 7.49 seconds.
- `INTAKE_CAPTURE_FINAL_3.log`: all 17 final capture cases in 5.49 seconds,
  including the additional real-clock backdating refusal.
- `INTAKE_LEGACY_PROVENANCE.log` and `INTAKE_LEGACY_RETENTION.log`: all 15 existing
  independent-weather custody cases, split into unchanged 90-second jobs.
- `INTAKE_LEGACY_CATALOG_GEOMETRY.log`: 28 archive/geometry/mutation cases.
- `INTAKE_LEGACY_ARCHIVE_WEATHER.log`: 15 legacy weather-archive cases.
- `INTAKE_ORIGINAL_DECODER.log`: the actual isolated original decoder still
  loads its pinned globals and does not execute the current decoder.
- `INTAKE_CAPTURE_RETAINED_FIXTURES.log` and `intake-capture-fixtures-final/`:
  retained final synthetic capture, source, model and geometry originals.

These represent 138 distinct checks; the final capture cases overlap the core
batch. Original failed iterations remain retained: one test initially tried to
catalog a store before creating its required physical-state pointer, and the
first geometry capture passed a string where the existing private-file reader
requires a Path. The fixture ordering and capture path type were corrected.

Tests use synthetic observations and declared model/geometry fixtures. A
separate case uses the real current UTC/filesystem clock to prove pre-issue
readback, and another proves that a newly born file cannot be backdated into a
historical issue. Actual native deployment admission is explicitly stubbed in
the writer integration fixture; actual archive selection, source decoding,
retention and physical-state publication are exercised. No genuine source,
deployment, physical forecast accuracy or action-effect claim follows from
those fixtures. All jobs retain 256–768 MiB, 24 tasks and 90 seconds.

The additional opt-in `--shared-independent-prepare` requires capture. After
the actual source consumer qualifies the decoder and commits physical facts, it
creates an immutable in-process qualification handle. Neither a caller boolean
nor a retained input hash can substitute for this gate. The same captured
weather/PV owners, model/configuration bytes and native calendar originals feed
the existing numerical kernels under one guarded issue/cache. Preparation waits
for the original issue and keeps the existing source and caller deadlines.
No archive selection, provider collection or thermal descendant is introduced.

The candidate retains original numerical completion clocks across repeat calls.
Local weather calculation failure can leave capable energy products available;
source, selected-owner and runtime verification failures latch for that owner
and refuse preparation even when the immediate cause disappears. Both the
registered weather-model owner and its common-cycle wrapper preserve the first
verification refusal. A fresh verified owner is required for recovery.

Preparation returns a private identified result, partial-bundle candidate and
optional existing weather-original v2 evidence. With the existing published
writer and `--shared-independent-prepare`, a capable result is now retained and
committed as a second state after physical facts. A result with no capable
product/weather stays a private preparation. A post-publication preparation
failure preserves the confirmed physical-state result. The default source-only
and capture-only paths still execute no models. Neither opt-in is enabled in
the selected production writer.
An attempted weather preparation without a returned product does not by itself
prove numerical execution; the result reports that execution as unknown unless
another actual kernel result/failure establishes it.

The numerical original uses the existing content-addressed `weather-blobs`
bucket, common lock, count/disk/quota admission and interrupted-link recovery.
The selected bundle's `selection_id` identifies those exact original bytes;
`component_status.forecast_original` declares the registered custody edge.
The archive catalog links state to numerical original, original to pre-issue
intake, and optional weather custody. Numerical and weather blobs are retained
and read back before the pointer swap. Publication or later physical-state
updates refuse missing/mismatched originals. Retained orphans survive a refused
or interrupted commit; an in-process retry reuses identical bytes without inference. A newer
predecessor wins rather than being silently rebased. A confirmed atomic swap
survives a later exception; an unconfirmed publication attempt reports unknown
forecast publication instead of claiming it never happened.

`household.forecast_originals.replay_original` is an explicit cold numerical
path, never invoked by publication, the catalog or serving. It requires the
original executing runtime, original input/model/configuration/geometry bytes
and a fresh cache. `ComponentOwner.for_replay` reads the retained selections;
ordinary live construction still reads and verifies actual selected files.
Replay compares every energy field except the recorded completion-clock map
and its enclosing receipt hash. The original clock map is independently
validated; replay does not fabricate new observations of those past execution
times. All nested numerical values and identities, original assessment clock,
availability statuses and optional registered-weather production must match
exactly. A transient numerical failure that does not reproduce refuses exact
replay rather than fabricating the old exception. Raw PV fallback remains raw;
no physical calibration or causal/action qualification follows from replay.

Coordinator runtime pins are captured before issue, checked throughout inference
and retained in the numerical original, including opportunities without a PV
specialist. Failure to capture that runtime is local to numerical preparation
and does not suppress qualified physical facts. No new service, provider call,
source collection, model fit, reader inference, resource increase or equipment
authority is introduced.

Preparation evidence in the same local artifact directory includes
`INTAKE_PREPARATION_CORE_FINAL_2.log` (76 writer/intake/owner cases),
`INTAKE_PREPARATION_FROZEN_FINAL.log` (30 frozen-weather cases),
`INTAKE_PREPARATION_CUSTODY_A_FINAL.log` and
`INTAKE_PREPARATION_CUSTODY_B.log` (all 15 existing custody cases), and
`INTAKE_PREPARATION_ENERGY_FINAL.log` (55 energy/PV/preparation cases;
four preparation cases overlap the core batch). The latter also proves that
an actually admitted demand model cannot enter a capture predating its original
availability. Fixtures use original identities and the actual selected kernels;
native admission and historical filesystem clocks remain explicitly synthetic.
The initial run refused group-writable checkout source files after they were
added to the component manifest; their modes were corrected without weakening
the source reader. Other retained failed iterations document a fixture's
mismatched original snapshot identity and the retired same-owner recovery
assertion. The source-only and original-decoder regressions remain separate
from genuine production admission and deployment qualification.
`INTAKE_PREPARATION_SOURCE_FINAL.log` passes all 33 source-only/original-child
cases. Together these final batches cover 205 distinct checks under the
unchanged 256–768 MiB, 24-task, 90-second job limits.

The later numerical-publication checkpoint adds these scoped records in the
same directory:

- `NUMERICAL_ORIGINALS_COMPLETE_FINAL.log`: all 26 preparation, retained-output,
  cold-replay, independent-domain and in-process recovery cases. Retained
  synthetic originals are in `numerical-original-fixtures-complete/`.
- `NUMERICAL_ORIGINALS_REGRESSION_COMPLETE.log`: 179 existing writer, original
  decoder, state/archive, selected PV owner and independent-energy parity checks.
  Counts include imported unittest cases; no combined distinct-count claim is made.
- `NUMERICAL_ORIGINALS_WEATHER_LEGACY_A.log` and
  `NUMERICAL_ORIGINALS_WEATHER_LEGACY_B.log`: all 15 unchanged weather custody
  cases. Their weather execution closure is unchanged by the final coordinator
  execution-report adjustment.
- `NUMERICAL_ORIGINAL_UI_VERIFICATION_COMPLETE.json`: the previously selected
  UI source parser/selectors accept literal canonical Python energy and weather
  states (76,472 and 125,752 bytes), retain all interval values, and honor original
  product expiry. This is parser compatibility, not a browser/production rollout.

All runs retain the original job limits. Native producer admission and historical
filesystem clocks in these examples are synthetic; actual numerical kernels,
decoder, private publication, lossless storage and explicit cold replay execute.
The first replay counter incorrectly assumed calibrated PV: the retained fixture
uses its named raw-component fallback. The counter now measures actual selected
window execution and proves a fresh independent call on each replay. Both that
failed assertion and the original passing fixture set remain preserved.

With independent preparation enabled, `forecast-opportunity.json` is now one
private operational head over immutable phase records in `weather-blobs`. It is
not served as household state and introduces no collector, timer, queue or model
selection policy. The head and records use the existing publication lock, byte
and object budgets, disk reserve and private file rules. The catalog records
their input, predecessor, physical-state, candidate-state and numerical-original
dependencies; the fixed head is also charged to the existing archive budget.

The phases are `captured`, `preparing` and `prepared`. Capture records the actual
pre-issue input-retention receipt and writer runtime. Its file must exist before
the original issue; a late write cannot manufacture a historical receipt.
`preparing` is persisted after source qualification/physical publication and
before numerical execution. `prepared` is persisted under the same publisher
lock after numerical/weather originals and the immutable candidate exist, before
the public pointer swap. Interrupted originals and old pointers are preserved.

A new writer process recovers only the exact original handoff and runtime. It
rechecks the native deployment/cycle/configuration pins, reconstructs the
original selected owners from their unchanged current files, and uses retained
forcing/geometry instead of selecting archive inputs again. Before a new
publication it requalifies the original decoder and preserves the original
source/caller deadlines. A newer input state, changed model/profile/configuration,
missing original or expired opportunity cannot be replaced by the old job.

If capture completed before the interruption but inference had not begun, the
new process can compute within the remaining original opportunity. If numerical
execution began without a durable completed result, its outcome is explicitly
unknown and operational recomputation is refused. If outputs were retained,
the new process publishes those exact outputs without inference; it uses a new
state publication clock while keeping original product clocks/expiry. An already
committed bundle is coalesced without rewriting the state or rerunning models.
Recovery restores used PV-calibration and registered-weather admission-expiry
verification context, rather than treating cached products as unused models.

`DURABLE_RECOVERY_COMPLETE.log` passes 38 checkpoint, restart, original common
opportunity and selected-weather-owner cases. This includes an actual interpreter
exit after output retention and a second interpreter completing publication with
PV/load inference and archive/geometry selection forbidden. Two original-decoder
calls and exactly one PV/load call are recorded. Native/release admission and
historical filesystem clocks in that scenario remain synthetic; source-only
interpretation is deliberately requalified, not mistaken for model inference.
`DURABLE_STORAGE_AND_WEATHER_A.log` reruns all nine final storage cases, including
real current UTC/filesystem acceptance and backdating refusal, plus eight existing
weather custody cases. `DURABLE_UI_VERIFICATION.json` verifies both recovered
energy and weather states with the previously selected UI parser/selectors,
including unchanged earlier forecast availability and independent expiry.

`DURABLE_LEGACY_REGRESSION.log` passes 179 existing writer/source/decoder/archive
and energy cases; `DURABLE_ORIGINALS_REGRESSION.log` passes all 16 numerical
custody/replay cases. The original shared-opportunity tests were restored
byte-for-byte after a new-test filename collision was caught during diff review;
new receipt tests live in `test_household_forecast_opportunity_storage.py` and both
suites are verified separately. All runs keep the original 256–768 MiB, 24-task,
90-second limits. None of these tests establishes production activation, genuine
as-issued custody, scientific qualification, global consumer/retention closure,
or an increased retry budget.

Remaining work includes genuine as-issued input/output/replay qualification,
measured storage/deadline capacity, full retention/lease/consumer lifecycle,
genuine process-restart/coalescing and ordinary recovery observations,
compatible cold source/profile/weather configurations, paired recovery and
ordinary partial-domain runtime observations. Neither flag is enabled in production. The
full revision-4 S00–S22/Q01–Q34/G0–G7 plan remains incomplete.
