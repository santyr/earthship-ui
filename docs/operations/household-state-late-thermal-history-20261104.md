# Later initial-temperature acquisition in the common owner

The retained 06:20 issue exposed an initial mass-temperature receipt expiring
23.608 seconds after issue, while an earlier successful thermal handoff took
27.067 seconds. The existing common owner acquired its history/initial points
about 47 seconds before issue and then waited for late power. Original receipt
expiry correctly refused the result. The diagnosis and immutable comparison
are recorded in `household-state-scorer-conditioning-dispatch-20261104.md`.

The source repair moves the same single raw history/point query to **25 seconds
before issue**, using the existing idle interval. It keeps the ten-second query
lease and releases the native source lock before the power phase at **15
seconds before issue**. The actual later query assessment and its original
receipt clocks enter both physical and thermal inputs. No query is repeated,
no old capsule is changed, and no receipt validity or model clock is extended.
The whole preissue deadline and existing warm timer remain unchanged. The
source lock's release boundary changes from issue minus 32 to issue minus 15;
this phase change still requires actual complete-owner timing qualification.

Two regressions first reproduced the old early cutoff and acquisition before a
wait-time guard failure. The repair passes **112** affected collection, raw
custody, physical driver and phase checks in **22.85 seconds**, under the
original managed 256–512 MiB/24-task/90-second request profile. Cases include
one query, actual cutoff after a boundary-crossing callback, nonnegative sleep,
release before power, configuration/runtime drift and original partial-domain
handling. The existing native read budget starts its tighter ten-second lease
at acquisition; no expired detached lease is renewed.

Recovery/dispatch qualification then passed **155** checks in **12.21 seconds**,
with **120,647,680-byte** peak and zero memory/task limit events. The first run
preserved a stale fixture refusal: its simulated writer lacked the now-required
paired flags/revision. The fixture was corrected to supply that real contract;
production validation was unchanged. Both results remain in
`artifacts/shared-thermal-late-history-20261104.local/` as the original and v2
recovery reports/logs.

## Bounded historical scoring inventory

The selected release has 63 historical stages. A new package must preserve the
existing dispatch bound and prove any removal from operational rotation using
actual consumers. A byte-pinned census of the 64 historical/current manifests
found two older stages with every retention-policy source equal except the
scorer coordinator from before the conditioning dispatch repair. The reviewed
`9effd7b` to `264805d` source diff changes compatibility checks only; no consumer
window, index interpretation, issue clock or cutoff changed.

Retirement assessment recognizes only this exact full-source pair:

- Prior scorer: `6b52035c222e986513f1f5f74981610bec1adb2d0934498d185bcd97349a0f5e`.
- Current scorer: `cec36311ba9faadab0c3e79768fb66651f6bbf86d86876667524d2abc0d79c0b`.

Every other policy source must match. Unknown policy sources and future current
coordinators remain protected. This equivalence applies only to eligibility for
the complete dependency assessment; it grants no numerical interchangeability,
retirement without original evidence or archive deletion. **71** retirement,
consumer-boundary and scorer-lifetime checks passed in **56.02 seconds**,
including changed/missing dependencies, future current sources and unknown
policy rejection. The original seven-day and native-origin boundaries remain.

The actual assessment then inspected all **64** references and **2,722**
original files in **13.10 seconds** under the original thirty-second inventory
bound. It retained 61 and found `933649c`, `9effd7b` and the current `264805d`
eligible for retirement from rotation. Packaging must still append the current
incumbent, giving 62 historical selections. Peak was **521,224,192 bytes**, with
zero limit events under the requested 512 MiB ceiling. The specific sibling
scope responsible for the first admission deferral was confirmed inactive
before retry. No archived record or selected service changed.

Evidence: `HISTORY_POLICY_GROUPS.json`, `ACTUAL_HISTORY_ASSESSMENT.json` and
`ACTUAL_HISTORY_ASSESSMENT_RESULT.json`. This is a dated inventory; fresh
dependency revalidation remains required at packaging and handoff. Source-only
activation now forwards the optional original `score-history-window.json` to
the existing handoff validator, as normal learner activation already does.
The validator still binds the exact previous dispatch, retains the incumbent
and refuses any retired selection with a new dependency. An absent proof keeps
the original full-backlog requirement.

All **91** source-upgrade, handoff and rollback regressions passed in **70.23
seconds** under the unchanged managed request profile. Actual cold preparation
of the filtered source-only handoff remains required; fixture success is not a
production retirement or selection receipt.

## Proof freshness after staging

Normal scoring advances the four mutable indexes between staging and an
attended handoff. Source-only activation now refreshes the staged history proof
after its reservation has drained/paused scoring. It writes a separate
`source-score-history-<nonce>.json`; the original `score-history-window.json`
remains byte-identical. The handoff independently revalidates the derived proof.
The ordinary refresher preserves all immutable dependencies and refuses any new
dependency on a previously retired stage. No expiry policy or resource bound
changes.

Six tests passed in 1.33 seconds using actual index advancement and the real
history refresher. They cover normal advancement, immutable-file drift, a new
dependency on a retired stage, staged-proof drift during refresh, initial guard
failure and the original absent-proof/full-backlog contract. The initial
regression failed because source-only activation had no refresh boundary.
This refinement requires a new immutable source package; the earlier unselected
`a91bb61` package and all its cold evidence remain preserved.

The phase repair and retirement-policy recognition are source-qualified only.
Production still selects `264805d` with the earlier acquisition phase. A complete
bounded real history proof, signed same-model package, runtime descriptor
binding, cold qualification, guarded handoff and natural full-domain operation
remain required. The full S00–S22/Q01–Q34/G0–G7 plan remains active; scientific,
physical, lifecycle and collection gates are unchanged.

## Sealed refresher package

The preserved `a91bb61` stage was superseded by an unselected same-model
`fb08935fdd09a3f673465213c31feb5d1bd2c361` package, prepared at
2026-11-04T07:37:02.611331Z. Its deployment digest is
`1766e2c461b7d6400da6b5c2cea1e2666189f6631358869952bb5cb39d64b6f1`.
It contains 586 pinned sources and 62 history selections, retaining the
incumbent. The original dated history proof remains separate from derivatives.

An exhaustive manifest comparison found exactly one changed production file
against the already cold-tested parent: `household_native_source_upgrade.py`.
AST comparison confines its change to `activate_source` and the added
`refresh_source_history`; all other definitions and top-level statements match.
Every other 585 source files is byte-identical. Therefore the parent's
112 phase, 71 history and 155 recovery results apply to unchanged code; these
are inherited results, not additional executions against the new package.

Fresh cold qualification loaded the three critical modules directly from the
new sealed stage and passed all **97** handoff/refresher/rollback tests in
**70.86 seconds**, with **222,642,176-byte** peak, zero memory/task limit events,
and every source pin unchanged. Evidence is in
`artifacts/shared-thermal-late-history-20261104-v2.local/`:
`STAGING_REPORT.json`, `SOURCE_DELTA_REVIEW.json`,
`CLOSED_HANDOFF_TESTS.xml`, and `CLOSED_HANDOFF_RESULT.json`.

The component/weather/conditioning descriptors are byte-identical to the
reviewed unselected parent and their pins are checked. Real staged-owner
verification, family preparation, paired writer validation, real filtered
handoff preparation and guarded activation are recorded separately as they
complete. This package is not selected by the staging or test results.

The new package subsequently passed real staged `ComponentOwner`, `CycleWeather`
and conditioning-runtime verification. Its service family prepared in **37.95
seconds**, preserving interpreter and shared store. The original writer is
refused by the new family revision check, and the exact planned paired writer
is accepted. `FAMILY_REPORT.json`, `RUNTIME_CONTEXT_COLD_CHECK.json` and
`PAIRED_WRITER_PLAN.json` retain these results. `PRE_ACTIVATION_INVARIANTS.json`
confirms original configuration pins, installed unit resource properties and
retry-counter bytes (attempts 2). Exact learner/full-owner rollback definitions
are prepared; no installed definitions changed. The full-owner template remains
free of drop-ins. A read-only real family benchmark and filtered-history
handoff preview remain separate preactivation checks.

## Real preparation deadline and scoped repair

The fb08935 real family benchmark completed its original eight verification
steps and two cold passes in **18.93 seconds**, with equal repeated reports,
**78,393,344-byte** peak and zero limit events. The kernel deadline was tightened
to 45 seconds; the existing 512 MiB/24-task ceiling was preserved. Evidence:
`REAL_FAMILY_SCOPE_BENCHMARK.json` in the v2 evidence directory.

The subsequent real filtered-history preview **failed** at its original
80-second preparation deadline (90-second kernel ceiling), during private
readback's second `_assemble`/`read_score_dispatch`. Its derived proof and
unverified private preview are preserved. No installation was attempted.
`PRIVATE_HANDOFF_PREVIEW_FAILURE.json` records the boundary. Unlike the
installer, private preparation had no transaction-local historical validation
scope and repeatedly cold-verified the same historical source roots.

`household_native_handoff.prepare` now uses the existing bounded installation
validation context across assembly and private readback, then performs a final
cold history pass before returning. The installer starts its own independent
scope and retains both original cold commit checks. Current/family/configuration
reads, history-proof reassessment, deadline guards and resource ceilings remain
unchanged; no validation result survives the call. This change also covers the
existing normal learner's use of the same preparation API.

Three new cases first failed on repeated verification during readback. The
repair passes **92** preparation, dispatch-scope, source-upgrade, proof-refresh,
installer composition/rollback and serving-handoff checks in **50.24 seconds**.
`PREPARATION_SCOPE_TESTS.xml` preserves the first affected run's five fixture
import failures (missing analytics path; 67 checks passed); the corrected full
command uses the existing analytics source path and is retained as
`PREPARATION_SCOPE_TESTS_V2.xml`. These are source checks, not qualification of
an amended immutable package. fb08935 remains preserved and unselected; this
repair needs a fresh signed package and a successful real private preview.

The genuine **07:50 UTC / 00:50 MST** learner attempt exited 75 at admission
before fitting. Its existing `Restart=on-failure`, 15-minute restart policy
remains active, with no manual start/reset or retry-counter change.
`NORMAL_LEARNER_0750_ADMISSION.json` retains the actual service/journal evidence.
Qualification-window checks now include any pending automatic-restart deadline
as well as timer deadlines; this changes only private operator tooling.

## Cold preparation-scope package

A distinct same-model package, signed source
`6eb3f0028fbabab2ba4cb3b1373778dd1473d07f`, staged at
2026-11-04T08:02:05Z. Its deployment digest is
`62ad345d1fe506759af714b2235cc70d0e5546f4bec231b586734e7da76933b1`.
It retains the original model/receipt/configuration and 62 historical selections,
including the incumbent. All 586 source pins were independently compared to
fb08935: only `household_native_handoff.py` differs, confined by AST comparison
to `prepare`. Unchanged phase/history results are inherited; handoff/recovery
were freshly executed against the sealed new source.

All **100 cold handoff checks passed in 71.21 seconds**, peak **265,572,352
bytes**. All **155 cold recovery checks passed in 11.91 seconds**, peak
**216,838,144 bytes**. Both had zero memory/task limit events and unchanged
source pins. Real component/weather/conditioning validation and family
preparation (**38.14 seconds**) passed; the exact paired writer plan and original
config/retry/resource invariants remain proven. These results and the complete
source comparison are in
`artifacts/shared-thermal-late-history-20261104-v3.local/`.

Operator setup corrections remain distinct: the first staging launcher stopped
at import before a package was created; its corrected invocation used the clean
release worktree. A later unadmitted private test waiter was explicitly stopped
before a managed child began so it could use that same verified launcher source.
The completed cold runs load the critical modules from the sealed package and
use the clean release's test fixtures/resource launcher, preserving main.

The existing automatic learner retry at **08:05 UTC / 01:05 MST** also deferred
at admission before fitting. Current scoring at 08:01 completed a performance
refresh; its actual report has two pending one-hour attempts and zero scored
outcomes. Neither service success nor refreshed report time establishes model
accuracy or complete feedback. The report is retained as
`NATURAL_CURRENT_SCORE_0801.json`. Real filtered preflight and guarded activation
remain separate pending gates for this package.

## Real filtered preflight and pressure qualification

The scoped real filtered-history preview completed in **60.28 seconds** and the
original eight-step/two-cold-pass family benchmark completed in **21.15 seconds**
within one original 90-second/512 MiB/24-task managed job. Both reports match
retained originals; the staging proof remains unchanged and each refresh writes
a distinct derived proof. The combined job reached the 512 MiB ceiling and
recorded **6,150 memory.max events**, without OOM or task-limit events. This is
a successful custody rehearsal, **not a zero-pressure activation qualification**.

Inspection confirmed the unchanged `PublicationHeadroom` used by activation
refuses any new worker `max`, `oom` or `oom_kill` event. A separate private
rehearsal therefore used that same `RamGuard`, the original 80-second preparation
and 90-second kernel bounds, and a bounded 64-sample own-cgroup ring. It completed
in **51.72 seconds**, peak **381,001,728 bytes**, with zero memory/task limit
events. Retained samples show up to 101,912,576 anonymous bytes and 271,855,616
file-backed bytes; they describe this invocation, not the unsampled earlier
peak. No guard was relaxed and no ceiling increased.

Evidence: `PRIVATE_HANDOFF_PREVIEW.json`, `REAL_FAMILY_SCOPE_BENCHMARK.json`,
`PRIVATE_HANDOFF_PRESSURE_PREVIEW.json`, and
`PRIVATE_HANDOFF_PRESSURE_SAMPLES.json`. The first combined job remains retained.
Only after the production-pressure rehearsal passed did the attended source-only
paired activation begin through the existing original 512 MiB/600-second
lifecycle. Installation and natural publication are separate pending results.

## Actual activation refusal and verified recovery

The attended paired attempt reached the original quiet window, drained the
writer, prepared its paired definition and started the existing external owner
`b86d88f2f0634190ac3b7b32ce09baba`. The staged child completed geometry preparation
and entered history-proof refresh. The **unchanged parent pressure guard** then
refused the job after **25 new memory.max events** at the original **536,870,912
byte** ceiling. No OOM or task-limit event occurred. The child was cancelled
while decoding an original auxiliary outcome in `Inventory.read`; no handoff
package or source activation result was completed. This is not a successful
activation, despite the separately successful private pressure rehearsal.

At **2026-11-04T08:33:59.329420Z**, actual readback verified selection `264805d`
and deployment `57ebf44d420115c96a7af6120a9afa39acd4206518a902f5abc68572ce0cd23a`,
exact original writer bytes, active publication path, external owner restored
and MainPID zero, unchanged learner/full-owner definitions and original
config/retry/resource bytes. All three forecast/score/preparer timers are active.
No model changed and no manual learner start occurred. Evidence:
`PAIRED.log`, `PAIRED_RESOURCE_AFTER.json`, `PAIRED_FAILURE.json`, and
`ACTIVATION_FAILURE_RECOVERY_VERIFICATION.json`.

The observed failure is the combined geometry-plus-history process footprint;
the contribution of retained Python objects versus file cache still needs
measurement. The earlier standalone private preview lacks the model/geometry
preparation phase and cannot qualify that combined footprint. No further
activation should be attempted merely because another standalone rehearsal
passes. Diagnose the full preparation path under the original ceiling and guard,
then qualify a concrete correction. The source package, failure and recovery
receipts remain retained; the complete shared-state plan is still open.

## Combined preparation measurement and audit-cache source candidate

A private diagnostic then ran the exact capped runtime qualification, in-process
geometry preparation and original history refresh with the same pressure guard.
It completed in **40.45 seconds**, peak **498,692,096 bytes**, with zero memory or
task limit events and no installation/handoff. The bounded samples show geometry
anonymous memory up to **116,375,552 bytes**, falling to **87,601,152 bytes** in
history refresh; file memory in the latter phase reaches **397,631,488 bytes**.
This diagnostic lacks the additional resident controller processes of actual
activation. Its success therefore does not qualify the complete activation
footprint or justify another identical activation attempt.

The actual 2,722-file proof includes **533,833,743 bytes** of originals; **992**
files at least 64 KiB account for **510,831,686 bytes**. Source candidate `093cb44`
adds a completed-read cache hint for large hash-named immutable audit files.
It opens a fresh read-only/no-follow descriptor, checks its original identity
before and after the advisory call, closes the descriptor, and retains all
original bytes/hash/parser/custody checks. Small files and mutable indexes keep
their normal cache. Unsupported advisory I/O falls back to the original guarded
reader; it never raises a resource ceiling or makes an unavailable proof valid.
No archive contents, retention windows, receipt clocks or model source change.

Three new regressions first failed (three other cases already passed). The
source change passes **83** affected cache/retirement/lifetime/proof-refresh
checks in **56.83 seconds**, followed by six final focused checks after a constant
and access-time-independent assertion cleanup. This is **source qualification
only**: a new immutable package and an actual full-controller/staged-worker
rehearsal remain required. Evidence: `HISTORY_READ_CACHE_RED.xml`,
`HISTORY_READ_CACHE_GREEN.xml`, `HISTORY_READ_CACHE_FINAL.xml`,
`FULL_PREPARATION_PRESSURE_RESULT.json` and
`FULL_PREPARATION_PRESSURE_SAMPLES.json`.

The normal learner's 08:35 restart hit its unchanged three-start/three-hour
service limit. No fitting began in the 07:50, 08:05 or 08:20 attempts. Its next
normal timer remains **13:50 UTC / 06:50 MST**; no counter was reset and no manual
restart occurred. `NORMAL_LEARNER_0835_RATE_LIMIT.json` records that result.

## Sealed audit-cache package

Signed release source `36e168c01f47134719589515bdc7a1b6b970c0a3` incorporates the
093cb44 cache change. Its fresh immutable deployment digest is
`7ea5a1c77f765a3cfa54eae92050b8261e3779869b16c21ae94507ced3f3d3a4`.
It staged in **34.47 seconds**, preserving model, receipt, configuration and
62 history selections including the incumbent. Exhaustive comparison to 6eb3f00
finds only `household_native_history.py` changed among 586 production sources;
policy and assess/refresh/revalidate function bodies are unchanged.

Fresh sealed history/cache/refresher tests passed **83** in **56.06 seconds**,
peak **122,167,296 bytes**; handoff checks passed **100** in **70.81 seconds**,
peak **245,047,296 bytes**; recovery checks passed **155** in **11.61 seconds**,
peak **133,644,288 bytes**. All three had zero memory/task limit events and exact
source pins unchanged. Actual component/weather/conditioning checks, real family
preparation (**37.83 seconds**), paired-writer validation and original
config/retry/resource invariants passed. Artifacts are in
`artifacts/shared-thermal-late-history-20261104-v4.local/`.

The next private rehearsal keeps the original resident supervisor, paired
controller, native controller and staged preparation worker, including their
imports and controller prefixes. It uses the original 512 MiB/24-task/600-second
activation profile, 540-second worker guard, inherited daily lock, cancellation
monitor and 195/150-second opportunity checks. It runs geometry/history, scoped
private handoff preparation and independent verification, plus the original
eight-step/two-cold-pass family benchmark. A stricter private cutoff preserves
the natural warm timer. It has no installation branch and invokes neither the
external recovery owner nor schedule mutations; those lifecycle claims remain
separate. Its script provenance is `TOPOLOGY_SOURCE_REVIEW.json`. No result or
new production selection is implied by queuing this rehearsal.

## Full resident-process rehearsal

The complete private supervisor/paired-controller/native-controller/staged-worker
rehearsal completed successfully at **2026-11-04T09:18:37.048607Z**. The staged
worker ran **131.03 seconds**. The entire shared 512 MiB scope peaked at
**240,971,776 bytes**, with **zero memory and task limit events**, no OOM, exact
sealed critical-module pins and original pressure/cancellation/lock/timing gates.
It completed actual geometry and refreshed history, private handoff preparation,
independent handoff verification under its own original installation validation
scope, and the original eight-step/two-cold-pass family benchmark (**18.71
seconds**, equal repeated reports). The stricter private warm-window cutoff held.

The original selection and writer remained in place; no installation, service
reload, schedule mutation, model promotion or external-owner invocation occurred.
This qualifies the resident process footprint that the earlier standalone
rehearsal omitted. Actual install/recovery and natural publication remain separate
gates. A late attempt to read the completed scope's live counters found it already
collected; the terminal resource report records the full counters and return 0.
The exact process tree had been observed live before completion.

Evidence: `TOPOLOGY_SOURCE_REVIEW.json`, `TOPOLOGY.log`,
`TOPOLOGY_RESOURCE_BEFORE.json`, `TOPOLOGY_RESOURCE_AFTER.json`,
`FULL_CONTROLLER_RESULT.json`, `FULL_CONTROLLER_SAMPLES.json` and
`REAL_FAMILY_SCOPE_BENCHMARK.json`. The actual activation precondition now requires
this full-process zero-event result rather than the weaker standalone history
preview. Its new unreserved waiter requires all original participants idle and
enough lead for the unchanged paired lifecycle; no resource ceiling changed.

## Cache fix held; installation reached the original geometry cutoff

The actual 36e168c activation reached file installation and stayed below
**258,842,624 bytes**, with zero memory/task limit events. It then refused at the
original issue-minus-35-second geometry cutoff during an `unchanged()` family
check after a file write. No deadline or pressure guard changed. The file
transaction undid its partial replacements; source selection remained `264805d`.

At **2026-11-04T09:38:44.969418Z**, readback verified original selection/deployment,
exact old writer bytes, publication path and all three timers active, external
owner `8aac94f37c7242ab85d1e5afdec797cb` restored/terminal, and original
config/retry/resource/learner/full-owner bytes. Evidence is the v4 `PAIRED.log`,
`PAIRED_RESOURCE_AFTER.json`, `PAIRED_FAILURE.json`, original staged failure trace,
and `ACTIVATION_FAILURE_RECOVERY_VERIFICATION.json`. This establishes the cache
fix's actual resource behavior; it is not a successful deployment.

Inspection and a failing real-fixture count exposed two full history scans in
one file-install transaction: handoff verification had already revalidated the
proof, then installation repeated the same assessment to create its metadata
guard. The new internal `verify_installation` API returns that already verified
record and a continuous custody check. The check is captured immediately after
full validation, binds an independent copy of the original proof reference, and
checks proof bytes plus all original dependency/directory metadata before each
write. The unchanged caller retains epoch, geometry, model, family, writer,
rollback and final cold checks. A supplied proof still gets a full scan when no
history row is omitted. The public serialized handoff schema is unchanged.

Signed source `76f0e67` implements this optimization. Five regressions first
failed (including the duplicate scan); installation/file/rollback checks then
passed **36 in 60.27 seconds**. The final custody/handoff group passed **31 in
41.20 seconds**, including refusal if returned-record mutation tries to rebind
the proof. The remaining source/serving-upgrade and refresher group passed
**75 in 48.08 seconds**. Binding changes, directory additions, deletion,
superseded obligations, and proof-byte drift remain refused before/during writes.
Evidence: `INSTALL_HISTORY_CUSTODY_RED.xml`, `INSTALL_HISTORY_CUSTODY_GREEN.xml`,
`INSTALL_HISTORY_CUSTODY_FINAL.xml`, `INSTALL_HISTORY_UPGRADE_COMPATIBILITY.xml`.

This is source qualification. It removes one redundant complete scan per file
transaction, not all scans across activation. New packaging, full-process timing
qualification, guarded installation and natural publication remain required;
all original cutoffs and full-plan gates stay in force.

## Sealed continuous-custody package

Release source `8cf4fde38324a869c16ed56508d9bd99d0cdb80a` staged in **34.27
seconds** with unchanged model/configuration, 586 sources and 62 historical
selections. Its deployment digest is
`2bbc6cbee1568a8bb8cd03354a63c48a5aa281823612c56883c46c744605f254`.
Only `household_native_handoff.py` and `household_native_install.py` differ from
36e168c. The entire history policy/cache/refresher source remains byte-identical.

The original **100 sealed handoff checks passed in 72.56 seconds**, peak
**274,292,736 bytes**, zero memory/task limit events and exact source pins.
The unchanged history reader retains its earlier pinned 83-check result as
explicit inherited evidence; no new execution is claimed. The inheritance
validator reads that original report and verifies its digest plus both actual
history-source manifests/bytes. New custody cases are added to the next sealed
recovery group. Runtime family, full-process timing and actual deployment remain
separate pending results for this package.

Evidence directory: `artifacts/shared-thermal-late-history-20261104-v5.local/`,
including `STAGING_REPORT.json`, `SOURCE_DELTA_REVIEW.json` and
`CLOSED_HANDOFF_RESULT.json`. The updated private rehearsal exercises
`verify_installation` and checks its continuous proof custody at each original
family-benchmark step. Neither earlier successful rehearsal nor package staging
changes the selected source.

The sealed custody/recovery group then passed **161 checks in 28.32 seconds**,
peak **153,915,392 bytes**, zero limit events and exact source pins unchanged.
It includes the six new installation-custody cases and the original 155 recovery
checks. Actual numerical owners, real family (**37.26 seconds**), paired writer
and original config/retry/resource invariants passed for 8cf4fde.

Its first full-process rehearsal retained zero memory/task limit events, peak
**248,868,864 bytes**, but stopped at the stricter private issue-minus-75-second
warm cutoff during the original family benchmark. The worker had started with
about 203 seconds before issue, leaving about 128 seconds under that private
cutoff. This is a private timing refusal, not an actual installation or a change
to the production issue-minus-35-second boundary. The complete failure, samples,
log and resource return 1 remain retained in the v5 directory.

A separate `earlier-window-rehearsal/` now requires **225 seconds** of initial
lead, preserving the same private cutoff, all production gates and original
512 MiB/600-second profile. It uses a distinct private handoff/output and links
to the original pinned package/test reports; the links do not claim new test
executions. `TOPOLOGY_SOURCE_REVIEW.json` records every input/report reference
and the exact admission adjustment. It waits without a memory reservation and
makes no selection or timer change. The bounded 600-second wait expired without admission or a managed test execution.


## Selected-family rehearsal setup and recovery

The existing reservation manager explicitly permits quiescing the original
selected family as well as the candidate family. A distinct rehearsal used that
original lifecycle to obtain an uncontended preparation interval, retaining the
selected source/model, original resource profile and all production cutoffs.
Its setup stopped before launching the worker because the private operator
requested `minimum_lead=240`; the original helper accepts only 150 or 195.
No model preparation or installation ran. The manager restored the original
family, its owner terminated, writer bytes were preserved, and the publication
path plus all three timers were active at the recovery check. Peak was
111,816,704 bytes with zero memory/task limit events. Retained evidence:
`reserved-selected-family-rehearsal/SETUP_FAILURE_RECOVERY_VERIFICATION.json`
and `TOPOLOGY_RESOURCE_AFTER.json`.

A separate `reserved-selected-family-rehearsal2/` corrects only the private
operator: after quiescence it waits under the existing reservation guard for
240 seconds of lead, then calls the unchanged helper with 195. The original
600-second parent budget, reservation expiry, 195/150-second opportunity checks
and stricter private issue-minus-75-second cutoff remain in force. Script and
input digests are recorded independently. This is a rehearsal; source/model
selection and installation remain unproven.


The corrected selected-family rehearsal completed successfully: **163.79
seconds** for the complete worker, **273,096,704 bytes** peak across the resident
controller topology, zero memory/task limit events. All original eight family
operations, including both cold passes, completed in **20.21 seconds** with
matching repeated reports. The sealed stage supplied all critical modules.
The external owner restored the original family/timers and terminated; source
and model selection remained unchanged. `FULL_CONTROLLER_QUALIFICATION.json`
pins the actual reports in `reserved-selected-family-rehearsal2/`; failures
remain in their original directories and no report is relabeled as a new run.

The actual paired operator now verifies those explicit report references and
independently pins its own scripts. Before creating the source reservation,
it waits for at least **270 seconds** of next-issue lead and idle native services
under the original parent budget. The existing paired writer pause retains its
original rollback. The admission observation threshold is 205 seconds; original
source checks still require 195/150, and the production geometry cutoff remains
35 seconds. This gives preparation more lead without extending any expiry or
resource limit. Actual selection and subsequent natural publication are pending.


## Actual guarded activation

The actual 8cf4fde paired source/writer activation completed at
**2026-11-04 11:08:53 UTC**, with the unchanged original model. Deployment
`2bbc6cbee1568a8bb8cd03354a63c48a5aa281823612c56883c46c744605f254`
is selected. Peak for the complete scope was **271,568,896 bytes**, zero
memory/task limit events. Original effective-definition verification completed
before the geometry cutoff. Recovery owner
`bfbd2b84a9694dadbc7d8cf451059d01` is restored and terminated, original timers
restored, publication path active and matching writer selected.

At **11:09:17 UTC**, separate post-activation verification confirmed the idle
normal learner and full owner template bound to the clean 8cf4fde worktree,
all critical entrypoint bytes matching the selected stage, unchanged resource
properties/configuration, unchanged retry bytes (attempts 2), unchanged 256 MiB
child minimum and no manual learner start. There is no owner drop-in.
`PAIRED_ACTIVATION.json`, `SOURCE_ACTIVATION_READBACK.json`,
`PAIRED_RESOURCE_AFTER.json`, `ENTRY_POINTS_ACTIVATED.json` and
`POST_ACTIVATION_VERIFICATION.json` retain distinct evidence. Natural later-query
thermal publication and the next original normal learner run remain pending;
this activation does not prove complete shared-state plan acceptance.


## First natural publication and original expiry

The genuine scheduled **11:10:15 UTC** issue produced confirmed state
`9e43b7f3cb21c5b753982fd316e01c0e1c5626a09c090fa8d99b52d7677f45fd`
at **11:11:13.752534 UTC**. All nine numerical products and every component
were available, including thermal; no thermal failure was recorded. Retained
original validation confirmed the unchanged model digest and source lineage.
The writer terminated normally at 11:11:25.928788 UTC.

Original source clocks prove the new late query assessed initial temperatures
at **11:09:50.000079**, 24.999921 seconds before issue. The thermal result
was handed off at **11:10:42.987369**, 27.987369 seconds after issue. Its
original air, mass and outdoor receipts expired at 11:10:54.932859,
11:11:24.817220 and 11:11:38.454796, respectively. Margins at handoff were
**11.945490**, **41.829851** and **55.467427 seconds**. The later combined
root publication is distinct from this original thermal handoff; none of those
receipt clocks or validity windows was renewed.

Evidence: `FIRST_NATURAL_PREPARATION.json`, `FIRST_NATURAL_COMPONENTS.json`,
`FIRST_NATURAL_SOURCE_CLOCKS.json`. The geometry timer's first post-rollout
invocation deferred with original admission status 75 during overlapping
post-activation checks; the actual scheduled forecast/publication above still
completed with valid geometry and thermal inputs. No manual restart was used.
The unchanged normal learner timer is next at **13:50 UTC (06:50 MST)**; its
future fitting/activation, subsequent normal scoring, and the full remaining
S00–S22/Q01–Q34/G0–G7/H01–H06 acceptance remain separate open gates.


## Scheduled scorer continuity

The genuine **11:31:36.860332 UTC** shared thermal performance report was
reconstructed byte-for-byte from its existing index, confirmed original
forecast and retained score documents using the selected sealed source.
The index has 18 sampled origins; the current report cohort has **four scored
one-hour outcomes**, **two pending mature one-hour jobs** and **one pending
six-hour job**. No 12/24-hour target in that cohort is mature. Exact score-file
and receipt hashes, view/index hashes and the selected service entry point
are retained in `NATURAL_SHARED_SCORE_VERIFICATION.json`.

This proves continuity and retained report arithmetic for the current cohort,
not completion of every pending job, external raw-query replay, improved model
skill or long-horizon qualification. No source query or model was executed.
The original normal learner gate and all broader acceptance remain open.
