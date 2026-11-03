# Operational common capture integration

The full revision-4 scope remains S00–S22 / Q01–Q34 / G0–G7 / H01–H06.
Private complete graph, repeated acquisition headroom and real process recovery
are recorded in `full-writer-qualification-2026-11-02.md`. They do not migrate
the deployed component worker away from completed native predictions.

The first integration change replaces the qualification-only late physical
collector script with an entry point in the actual existing selected-stage
driver. `household_cycle.py --source-points PATH --source-issue TIMESTAMP`
requires the original config, forecast config, code revision, stage and external
deployment pin. It refuses mixed source-only and handoff-publication invocations
and does not enter `run_cycle`, forecast kernels, publication or Item commands.

The existing `household_cycle_sources.py` collector receives all three earlier
raw point packets under their original configured stream/policy/sensor epochs
and common assessment cutoff. Original packet replay remains mandatory. Every
role must be requested exactly once; altered requests, missing/duplicate roles,
wrong epochs/policies/cutoffs, future or over-skew sources and changed original
files refuse collection. The source point file is read privately and rebound
after the final callback. The actual original collector still acquires and
validates late power, owner context, weather and policy evidence; it never
requeries temperature history. It preserves measured versus latent mass.

The driver retains the original ten-second physical allowance, including its
dependency loading, stage admission and final checks. It verifies staged source
and model/configuration custody before and after collection, checks the current
aligned issue and original resource/headroom policy, bounds its reply to the
existing 1-MiB limit and preserves source clocks. The parent common coordinator
must additionally keep its original child-process timeout and opportunity.
This is an acquisition adapter, not permission to bypass common input/model
qualification or numerical publication gates.

Before implementation, 16 new collector-boundary tests failed because that
operation was absent. The first implementation exposed a UTC parsing error in
the actual collector case; it was corrected rather than weakening the fixture.
The combined new/existing collector/driver group passed 64 checks and the
separate existing cycle/deployment/resource/staged group passed 128. Additional
final checks cover consumed admission time and oversized replies. Keep these
source tests distinct from pending immutable staging, genuine CLI acquisition
and full operational integration.

Next, stage the same-model driver without selecting it, verify genuine source
acquisition/decoder replay, wire the original common raw preparation into the
existing coordinator, and qualify its actual execution/rollback before retiring
duplicate numerical producers. No permanent forecast service/timer or producer
registry entry is added by this source change. All original horizons, consumers,
learning, retention, monitoring and retirement gates remain required.

## Unselected native stage and genuine entry-point qualification

Primary source `b8575cf` was reconciled onto the existing native source authority
as signed source `f1ea6c67968ed2e9bcac585ce4d15eef498fc175`. Only the two existing
runtime files and their tests changed in that focused worktree. The final
producer-context suite passed 66 checks, including deadline consumption and
reply bounds. The packet fixture now uses original producer source fixtures,
so it does not depend on integration-only modules; the first focused attempt's
missing-fixture failure is retained. Its 16 cases also passed in integration.
Strict OpenSpec validation passed.

The existing staging workflow prepared a 479-source stage under the original
480 bound, preserving all protected and native scientific sources, fitted
artifact, model receipt, configuration bytes and 47 historical scoring stages.
Deployment pin is
`f53affa30abd66874fe633fa17f585c1c05aeabb0e7468c041f36e29c4d9241e`.
Original same-model family/interpreter metadata was prepared separately. Neither
source family nor service was selected or activated, and the numerical producer
registry was unchanged.

At the actual November 3 03:10:15 UTC opportunity, one original current-point
query was captured at 03:09:57.082984. The genuine staged driver CLI reused
those raw point packets and completed at 03:09:59.189456, exit 0. Driver work
took 1.535898 seconds within its original ten-second allowance; the enclosing
CLI observer took 1.548504 seconds. Local code-entry monitoring observed zero
native numerical, forecast publication, shared-temperature query and legacy
temperature query calls during the CLI, with one positive control. The original
inverter evidence expired at 03:10:23.374, after issue. The physical handoff was
sealed at its actual 03:09:59.234668 clock, before issue.

The first acquisition harness confused a retained file-backed handle, whose
in-memory chunk list is intentionally empty, with an in-memory source. It
refused before entering the CLI. Correct original-file decoding replayed that
retained query exactly without another acquisition or changed bytes. The fresh
03:10 attempt then passed the actual CLI, but its subsequent replay correctly
refused missing pinned-interpreter family metadata. After preparing that original
metadata, a separate retrospective replay verified all 71 original physical
runtime sources and the exact receipt at 03:12:25.965689 in 8.877745 seconds.
Every original attempt file stayed byte-identical. This explicit retrospective
receipt has no live handoff grant and does not renew its expired clocks. Neither
refusal was weakened or retroactively relabelled as a successful live replay.

Evidence is `artifacts/shared-physical-driver-20261103T0300.local/`, including
original failed attempts, `RETAINED_QUERY_REPLAY.json`, `FAMILY_REPORT.json`,
the actual source/CLI originals in `genuine-0310/`, and
`GENUINE_CLI_QUALIFICATION.json`. A copy of the last report is retained at
`reports/shared-household-state/PHYSICAL_CAPTURE_ENTRY_QUALIFICATION.json`.

This qualifies the existing physical entry point and retrospective decoder
custody. It does not select a producer, establish another full raw-history graph
or wire the operational common coordinator. The next required implementation
must replace that coordinator's completed-native-prediction dependency with its
common raw capture, preserve normal retraining/selection and publication gates,
qualify ordinary operation/rollback and retire duplicate numerical producers.
All original revision-4 requirements remain the objective.

## Existing coordinator raw-capture phase

The existing component worker now exposes an opt-in `--shared-common-capture`
phase together with its explicit `--shared-independent-capture` mode. It cannot
run numerical preparation in that same invocation. The existing worker lock,
fresh native selection reader, resource/headroom checks and 80-second opportunity
remain in force. This phase returns before reading completed native predictions.
It adds no timer, service, provider fetch, numerical fit or equipment command.

The common source adapter loads the original selected model/geometry and raw
backend under its original early lock. It acquires/detaches the shared thermal
history within ten seconds, releases that lock before the existing publisher
window, waits for late power, and invokes the qualified selected-stage physical
CLI through its original pinned interpreter under a separate ten-second bound.
That CLI gets the exact detached point packets in an owned temporary transport
file. The adapter verifies reply identity, original source/config/interpreter
custody and removes only its own transport inode. It preserves original query
files and reuses the actual raw forcing, selected weather/PV owners and native
calendar through the existing input-freezing function. Original optional thermal
weather selection is explicit; no source clock or runtime pin is rewritten.

The captured phase retains the original handoff and immutable input capsule,
then the existing durable captured checkpoint. Its later numerical invocation
restores that exact capsule through the existing original decoder/selection gates.
The two invocations share the existing coordinator implementation and retention
mechanisms; this is not a third publication owner. Actual installed entry points
and triggers have not yet been migrated.

A new regression first demonstrated that runtime drift during acquisition could
otherwise be recorded under a later source manifest. Capture now binds the
original numerical-owner runtime closure before acquisition and uses the existing
full-byte qualification plus fresh file identities throughout the phase. The
regression passed after that change. Seventy-one focused routing, process-boundary
and phase cases pass; a separate 29-case phase/raw/staged group passed before the
added runtime check. Genuine combined capture, cold publication/replay and
operational selection remain separate qualification gates.

This initial full raw path still requires the thermal serving inputs to construct.
Normal missing-specialist/geometry failure localization, preservation of selected
extended products/advice/projections, source-family/retraining integration,
sustained capacity/retention and complete operational rollback remain explicit
requirements before switching production. The implementation and private gates
must not be used to close those remaining full-plan criteria.

The original optional thermal weather-selection behavior is preserved: Google
forcing uses the original selected correction when available, with the original
raw fallback when that optional context is absent. Shared guard refusals are
sticky and cannot be absorbed by this optional path. Coherence between the
eventual selected common weather product and thermal conditioning remains a
separate full-graph migration requirement, not a claimed benefit of this adapter.

Three additional regressions reproduced reacquisition over an existing captured,
preparing or prepared same-issue checkpoint. Capture now returns the exact
validated original retention reference without acquisition, rewriting input
clocks or replacing unknown-started work. A newer checkpoint supersedes older
acquisition. One hundred final phase, process-boundary, worker and raw/staged
checks passed; fourteen affected numerical handoff/recovery cases passed in a
separate bounded job. The original failing tests remain retained.

The complete cold coordinator package `1e23d1d` passed original constructors,
sealed physical decoder replay and four cold coupled/publication cases. Its
genuine 03:50:15 UTC private acquisition reached late power and input freezing,
then refused the original issue deadline during segmented thermal validation.
There was no captured checkpoint, public state or numerical execution; the
positive monitoring control passed. Original sources and failed evidence remain
under `artifacts/shared-common-coordinator-capture-20261103T0340.local/`.

The follow-up keeps the original bounded publication temperature scope across
both early acquisition and later capsule freezing. Inner acquisition borrows
that same original frame with its own original guard/lease; after it exits,
later accesses use their fresh guard rather than the expired early lease. The
existing 16/8-MiB and entry limits are unchanged, all original files are reread,
and changed bytes still refuse a cache hit. The existing retained-input decoding
scope also surrounds capsule/checkpoint retention. Seventy-one original-scope,
phase, driver and staged cases passed, including an explicit expired-inner-guard
test. This is an efficiency change; original scientific functions, query budgets,
input lifetimes, issue deadline and retry policy remain unchanged. Fresh genuine
qualification remains required for the follow-up.

The next complete cold package `9ebc6b7` passed its original constructors and
four coupled/publication cases. Genuine 04:05:15 UTC capture progressed through
segmented binding and frozen thermal input construction, then refused the
unchanged issue boundary at final dependency validation (04:05:15.639063).
Again, no captured checkpoint, public state or numerical call was produced;
the positive control passed. Evidence remains under
`artifacts/shared-common-coordinator-reuse-20261103T0400.local/`.

Weather/PV constructors and native calendar selection were still happening
after late power. The source now resolves those original owners once before raw
acquisition and passes an immutable, argument-bound selection into late capture.
Original stage/cycle/configuration, archive/site, model/expiry and source checks
are unchanged. This avoids another selection or constructor pass while leaving
late physical collection and all original clocks/windows unchanged. Its binding
callback retains the original byte-custody semantics, so numerical preparation
can continue after issue; it does not acquire a capture-only time restriction.
The 100-case phase/process/worker group and 49 real intake/preparation cases pass,
including a real early-owner case that forbids reselection and another forcing
archive lookup. New cold/genuine qualification and the full remaining operational
and acceptance scope are still required.

Cold early-owner package `3ad26bc` passed original constructors and four coupled
cases. Its genuine 04:25:15 UTC capture selected owners in 2.563 seconds before
history acquisition; history took 5.650 seconds. Late physical collection still
took 9.905 seconds of ten. Thermal freezing completed at 04:25:13.708421, then
final input retention refused at the original issue boundary. No captured
checkpoint, public state or numerical execution resulted. Phase events and the
exact refusal are retained in
`artifacts/shared-common-coordinator-owners-20261103T0420.local/`.

The selected physical wrapper was unnecessarily reconstructing the complete live
native forecast family twice to obtain/check its interpreter, including current
geometry libraries and historical scoring dispatch. Actual read-only measurement
with the same fresh selection/runtime guard found 4.074152 seconds and 95 guard
calls for the live role, versus 0.194182 seconds and two calls for the existing
retained-serving ownership role. Both returned the exact same interpreter path
and SHA256. This is interpreter/source ownership for a physical-only operation;
it grants no live forecast/model or refreshed receipt authority.

The physical wrapper now uses that existing retained-serving verifier before
and after the actual source CLI. Original stage/model/configuration/source,
family contract and interpreter custody checks remain; no geometry/scoring
calculation runs in that operation. Actual selected driver admission and receipt
freshness checks are unchanged. The numerical original-process qualification
continues to use its original live-family role, as do existing model/serving
gates. One hundred and two source/phase/worker checks passed after this targeted
role correction. Fresh genuine qualification is required before claiming that
the coordinator now meets its preissue deadline.

## Genuine coordinator capture and complete numerical publication

Complete cold source `6d5eccd4b778d93a26bb4bf0de037de442b8cf39` (integration
`1cb7452`) passed original weather/PV/native constructors, the original live-role
physical decoder and four cold coupled/publication cases. It preserved original
model/scientific bytes and gates. It retains the old weather timer only as
admission metadata; that historical timer was never installed.

For the genuine November 3 04:40:15 UTC private issue, the actual production
capture API selected owners at 04:39:27.329787–29.900970, acquired history in
5.625629 seconds and acquired late physical originals in 2.493004 seconds.
Thermal freezing completed at 04:40:06.293612; the complete input capsule was
retained at 04:40:08.251896 and the durable captured checkpoint completed at
04:40:08.933461. This is more than six seconds before issue, with original
ten-second phase allowances and 80/90-second opportunity/job limits unchanged.
The complete capture phase took 41.944334 seconds including its original wait.
It wrote no public state, made no monitored numerical calls and passed the
positive monitoring control. It called the actual selected driver's physical
entry point rather than the earlier private collector implementation.

The later existing numerical intake restored that exact capsule and published
all required weather/PV/load/storage/thermal domains. Preparation/publication
took 51.053341 seconds. State is
`7bb3cc15d16dfb610feef3ab6511223cddf905c75a919585a03f74b7d1855bd1`.
Exactly one original native numerical call was observed. Actual early thermal
handoff preceded all original initial receipt expiries. The sealed report keeps
that first availability, the root's declared publication clock, actual publish
return at 04:40:56.792496 and later verification at 04:41:01.449342 distinct.

Independent all-domain numerical replay completed in 27.992500 seconds with
identical values, original completion clocks, a separate numerical cache and
every private store byte preserved. The actual selected UI parser `de742965229b`
accepted the complete result at 04:42:52.771. Original model constructors and
full package file hashes were checked separately. The original checkout index,
source selectors, production configuration and numerical registry were preserved.

Exact capture phases, original data, checkpoints, numerical events, publication,
independent replay and UI readback are retained under
`artifacts/shared-common-coordinator-physical-role-20261103T0435.local/`.
`COORDINATOR_CAPTURE_QUALIFICATION.json` seals those original checks; its copy is
`reports/shared-household-state/COORDINATOR_CAPTURE_QUALIFICATION.json`.

This is a genuine private invocation of the production capture function plus
numerical intake, with actual worker routing separately source-tested. It is
not a live worker/service selection or normal installed operation. One successful
current-source issue is not sustained capacity or current-source process-kill
qualification. The earlier successful process kill remains evidence only for
its original source. Normal specialist/geometry absence, coherent common weather
conditioning, extended products/advice/projections, source-family/retraining and
trigger migration, operational retention, rollback and producer retirement remain
required before the full operational change and original plan can be complete.

## Localize an initially absent prepared thermal geometry

The production capture API previously required the prepared thermal geometry
before acquiring any common inputs. A focused failing test reproduced that one
normal thermal-domain gap preventing physical/energy/weather capture.

Initial absence of the exact issue geometry now omits thermal inputs while
retaining the original common history, measured points and weather forcing. An
existing geometry still passes the complete original reader. Unreadable or
invalid geometry, missing dependencies, a file disappearing during its read,
and sticky common/source/resource refusals remain fatal. Neither a new query nor
a new archive selection is used to compensate for missing geometry.

The selected-input adapter accepts only an actual detached
`RetainedThermalCollection` for this forcing reuse, rechecks its original custody
and selected site, and checks equality with any complete thermal forcing. The
existing v2 intake represents absent thermal inputs explicitly. This also fixes
its binding method's erroneous object-only JSON decode of a null reference.

The real energy kernels publish PV/load/storage while the thermal status names
`selected_thermal_inputs_unavailable`; no thermal trajectory is invented.
Independent cold-cache numerical replay reproduces that partial graph exactly.
Weather retention also supports this explicit absent-thermal representation.
These checks use synthetic source/model admission fixtures; they are not physical
or deployed qualification. The previous full genuine graph report remains tied
to its original source and has not been relabelled as evidence for this change.

Retained development evidence is under
`artifacts/shared-common-geometry-localization-20261103T0509.local/`.
The first 48-case capture/publication group and 112-case boundary/worker group
passed, plus the independent partial numerical replay. Preserve the initial
failures, combined-group managed timeout and correctly refused concurrent source
edit separately; final frozen-source checks are recorded after their terminal
results. Source, model, runtime selection, timers and physical equipment were not
changed in production. General missing-specialist localization, coherent common
conditioning and every remaining operational/release/full-plan gate stay open.

### Next operational integration boundary

Read-only inspection confirms that the installed
`household-calibrated-energy.path` still watches the original observation and
source-handoff pointers. Common capture writes the physical handoff before the
complete frozen capsule/checkpoint, and its current worker branch returns from
inside the existing worker lock. This is not a qualified ready-checkpoint trigger.
Integrate completed-input dispatch after lock release through the existing
services/path, retaining crash recovery without treating the changing numerical
phase head as a new capture request. Reproduce startup/coalescing/lock races
before selecting this path; the source review alone is not their runtime proof.

The independent intake also still needs the selected extended-PV, multiday and
advice capabilities currently assembled in the old completed-native branch.
Those flags must become effective common-graph inputs/outputs with original
custody and matched consumer contracts, not merely be accepted by the CLI.
Do not select a narrower writer that silently loses these existing surfaces.
Complete coherent same-common-weather thermal conditioning and original
source-family/retraining ownership together with this migration. The previous
full-plan gates remain authoritative and unchecked where not yet proven.

### Final frozen-source results

Signed source `507003530cfdfeb84eae47baab4fb422b81a91f6` passed the final
122-case custody/worker/checkpoint group. Its separate cold checkout passed
50 capture/publication checks in 52.63 seconds, 15 thermal/recovery checks in
57.33 seconds and four coupled/publication checks in 52.28 seconds. The latter
two groups cover the actual original native kernel, independent replay, durable
prepared-result recovery and weather/thermal domain failures. All original job
limits remain unchanged. Counts overlap and are not a unique-test total.

The first cold run refused inherited group-writable source modes. Only the
disposable checkout's modes were corrected; all 3,100 file bytes were preserved,
the signed checkout stayed clean, and original source guards were unchanged.
The sealer verified the completed test logs, clean signed source, original main
index and unchanged native/writer/UI selections. The installed writer separately
completed its ordinary 05:11:29 UTC run successfully.

`SOURCE_QUALIFICATION.json` in the private evidence root records exact hashes and
limitations; its tracked copy is
`reports/shared-household-state/COMMON_GEOMETRY_LOCALIZATION_QUALIFICATION.json`.
This is source/test qualification. It grants no live selection, new model
admission, physical qualification or full-plan completion.

## Durable completed-input dispatch

The existing worker now signals completed inputs only after releasing its
actual capture lock. `forecast-capture-ready.json` uses the existing checkpoint
pointer schema and references the original captured phase, independently of
later preparing/prepared phases. Readback verifies original preissue checkpoint
and input custody. The signal shares the existing archive quota, dependency
catalog, publication lock and source-expiry budget. It introduces no inference,
new deadline, permanent scheduler or device action.

Explicit `--shared-common-prepare` requires the existing independent preparation
mode. It restores retained inputs, refuses reacquisition without a checkpoint,
and returns explicit waiting outcomes for absent/mismatched/expired requests.
It cannot fall through to completed native predictions. After a handled result,
conditional acknowledgement removes only that operational signal. A different
checkpoint signal survives; all immutable input/checkpoint/result bytes remain.
Guard failures and signal mutation before removal remain refusals.

The installed-systemd experiment found an actual edge-trigger race:
`PathChanged` lost a readiness change during an active oneshot service. The
original private report retains the timeout, one successful first invocation and
terminal inactive service. The corrected experiment uses `PathExists` and a
consumer that acknowledges only its own signal. Both requests execute, including
the one arriving while the first service is active, and the service becomes
inactive without a third activation. Raw input/numerical-phase changes do not
trigger it; both consumer invocations obtain the released lock. Temporary units
were stopped and observed inactive. These are real systemd mechanics over
synthetic private files and a lock-only consumer, not actual model/service
qualification. Reports and exact scripts are retained in
`artifacts/shared-capture-dispatch-20261103.local/`.

The new path drop-in is an **uninstalled opt-in template**. It must be paired
with the qualified common capture/common prepare services. In particular,
ordinary admission refusal before worker entry, abrupt failure before signal
acknowledgement and original start-limit behaviour still need qualification;
do not introduce uncontrolled pending-signal activations or expand retry limits.
Production native/writer/UI selectors and the installed path remain unchanged.
Source checks passed 103 custody/worker/archive cases and 31 actual numerical
preparation/capture cases. Final frozen-source checks and genuine whole-worker
execution remain separate, as do coherent conditioning, extended products,
advice/projections, family/retraining migration, capacity/retention, rollback,
retirement and every original full-plan gate.

### Frozen dispatch source qualification

Signed source `a795617116042008d392db605b86c0c596d0f471` passed all 134
dispatch/capture/custody/archive/numerical checks in 37.27 seconds. Five separate
original thermal checkpoint-restore and coupled-publication cases passed in
57.44 seconds, using the actual kernel over synthetic source/admission fixtures.
Both jobs retained their original 90-second and resource limits. Strict OpenSpec
validation passed. No inference source was edited during these frozen checks.

The sealer verified the clean signed checkout, 3,102 literal source-file hashes,
both installed-systemd experiment reports and their stopped temporary units,
original main index and unchanged native/writer/UI selectors. Exact original
failure logs are retained. `DISPATCH_SOURCE_QUALIFICATION.json` in the private
evidence root is copied to
`reports/shared-household-state/CAPTURE_DISPATCH_SOURCE_QUALIFICATION.json`.

This qualifies committed source and the observed private path mechanics only.
It explicitly does not qualify a real installed common worker, admission-refusal
retry behaviour, normal crash recovery or the original full revision-4 release.
The installed path and services remain unchanged; the new path template remains
uninstalled. Preserve the original retry/start-limit/resource settings while
completing those migration gates and every remaining full-plan requirement.

## One claimed request per admission attempt

Real installed-systemd testing reproduced the admission gap: a synthetic
exit-75 consumer left its ready signal present and started five times before
the existing start limit stopped the path. Nothing was changed in production;
the temporary units and exact negative report are retained under
`artifacts/shared-capture-admission-20261103.local/`.

The existing coordinator now has an early
`--shared-dispatch-common-prepare` lifecycle entry. Before numerical imports or
admission, it atomically moves the operational ready pointer to
`forecast-capture-request.json` under the publication lock. The pointer still
names the original immutable captured checkpoint. The last request remains for
explicit restart/recovery; later signals remain independent. It calls the
unchanged resource launcher's main exactly once with the installed writer's
original 256–768 MiB / 24-task / 90-second production profile. It adds no timer,
daemon, retry budget, source acquisition, fitting or equipment operation.

The admitted child receives `--shared-common-request-checkpoint` and independently
validates original preissue input custody, current selected source, model gates,
expiry and unknown-started phase rules. Claiming a signal grants no numerical
or publication authority. Launcher results retain unknown model/publication
status: exit 75 can represent a post-start pressure cancellation as well as an
initial refusal. Neither case starts another attempt here. A same-checkpoint
explicit restart can reuse its retained request; expired or mismatched inputs
cannot fall back to completed native predictions.

The first prototype still imported NumPy indirectly through the legacy file
reader and hit its unchanged task limit before claiming. The existing storage
owner now provides equivalent strict file/directory primitives without loading
the numerical owner. The historical household_observation reader remains
unchanged. Compatibility tests preserve ownership, 0600/0700 modes, single-link,
resolved path, size and before/after metadata semantics. Both lifecycle and
storage modules are explicit current runtime dependencies. Writable source
modes were correctly refused, then corrected only in the isolated checkout;
source guards and limits were not weakened.

The 123-case lifecycle/worker/custody group passes. A separate real systemd
test of the actual claim function and an injected exit-75 launcher observed
exactly two attempts for two signals, no duplicate refusal activation and a path
that remained waiting. Both original checkpoint/input bytes and original
start-limit/restart settings were preserved; temporary units were stopped.
Its captures, clocks and refusal are synthetic fixtures, not actual RAM pressure
or physical/numerical qualification. Frozen source, forced supervisor death,
original numerical recovery and whole real-worker qualification remain separate.

The new path template must invoke the lifecycle entry **before** its resource
launcher; pairing it with the old outer launcher would reintroduce the gap.
The template is still uninstalled. Family/retraining integration, coherent common
conditioning, selected extended products/advice/projections, remaining domain
availability, capacity/retention, rollback, retirement and every original full-plan
gate remain required before operational cutover or full completion.

### Frozen admission lifecycle results

Signed source `520c68a7c4441615ccf1d9e49debccd44094b2d3` passed 166
lifecycle, launcher/cancellation, storage/custody and numerical checks in
40.39 seconds. Five original thermal restore/coupled-publication cases passed
in 57.24 seconds. Two real installed-systemd lifecycle cases passed in
2.78 seconds, over synthetic source clocks/capsules and injected launcher
behaviour. All original managed-job limits remain unchanged.

The first frozen systemd case verified two signals/two injected exit-75 attempts,
no duplicate activation, a still-waiting path and preservation of source bytes
and original five-per-ten-seconds/no-restart settings. The second killed the
actual temporary claim supervisor with SIGKILL, observed status 9, verified
no automatic reactivation after the claim, then explicitly restarted it and
recovered the exact original checkpoint without reacquisition. This is a real
supervisor interruption, not a kill of a running numerical kernel or proof of
real host-memory refusal. Existing numerical tests separately cover original
completed-checkpoint restoration and unknown-started refusal.

The sealer verified all 3,105 signed source-file hashes, exact unchanged bytes
for the original admission/launch code, original thermal kernels, original
weather production code and historical household_observation reader, plus the
main index and unchanged native/writer/UI selections. All temporary units were
stopped and observed inactive. Initial failures and source-mode refusals remain
retained; neither task limits nor source guards were weakened. Pytest's `current`
directory aliases are resolved before counting the two distinct experiments.

Exact evidence and `ADMISSION_SOURCE_QUALIFICATION.json` are under
`artifacts/shared-capture-admission-20261103.local/`; its tracked copy is
`reports/shared-household-state/CAPTURE_ADMISSION_SOURCE_QUALIFICATION.json`.
The report explicitly keeps whole real-worker operation, actual host-pressure
refusal, numerical-worker interruption and full revision-4 completion unproven.
Production remains on its existing services/path. Complete those gates along
with coherent common conditioning, domain localization, selected extended
products/advice/projections, family/retraining migration, retention, rollback,
retirement and every original acceptance requirement before final cutover.
