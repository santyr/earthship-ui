# Bounded multiday outcome scheduling

The existing calibrated scorer now has an explicit, default-off
`--multiday-candidates` option. Its existing 24-hour computation, sampling,
publication and source access have priority. Candidate work runs only after the
existing report is committed, when no existing source acquisition was attempted
and at least 25 seconds of the original 75-second deadline remain. The existing
managed memory/task/90-second wrapper limits are unchanged. Optional candidate
failure returns a separate deferred status without relabeling the old report.

The new scheduler scans at most the existing 10,000-entry owner bound and
examines four marker/receipt discoveries per run through a wrapping cursor.
Its declared sample consists of original UTC minute-zero issues; non-anchor
captures are not relabelled or shifted to fill a missing hour. At most 512
sampled origins are admitted. Existing entries are never dropped by age or
forecast expiry. This is bounded admission, not a complete live root census or
an assertion of statistical independence.

Origin clocks and pending observation packets are reconstructed from immutable
originals, not cached index timestamps or derived completion flags. One run
handles at most one candidate horizon and two existing fixed source acquisitions
(one AC hour and one BMS endpoint). The original 1/6/12/24/48/72-hour maturity,
availability, source epoch, coverage and configuration contracts apply. A first
load hour that started before prediction availability is excluded without an AC
query. Transport failures remain pending; retained successful packets survive
for the retry. Missing or insufficient evidence never becomes zero demand.

Every optional write, including an index-only update, passes the existing owner
archive admission callback. Reports are immutable compressed originals. Their
five-file root graph binds the report, forecast marker/receipt/source package,
and scoring-source package. The existing ownership classifier recognizes these
suffixes but grants no expiry, lifecycle, lease or unlink authority. The mutable
schedule index remains an owner control, not an immutable measurement original.

## Complete project replay sources

The scoring package v2 retains the established bounded project source bundle,
plus the fixed companion validators; it keeps the existing 1,000-file/16 MiB
bundle limits and the separate 128-file numerical source-closure bound. Its
complete source-byte identity is part of the dispatch runtime. This supplies
imports needed to start historical scoring in an isolated interpreter, beyond
the smaller numerical manifest. Existing v1 source packages remain readable for
custody; they are not claimed to have this independent execution qualification.

Outcome replay starts the exact pinned interpreter, loads the saved project
bundle, replays the original candidate in a nested isolated child, then recomputes
the score at its original assessment clock. Complete canonical report bytes and
all loaded project-source hashes must match. Disposable scratch, including the
nested forecast replay, is admitted under the unchanged 16 MiB aggregate bound.
Both levels retain bounded output/deadline handling and cleanup. This establishes
project-source/interpreter replay, not complete OS-wide reproducibility.

## Verification and actual observations

Seventy final scheduling/outcome/replay/root/legacy-dispatch checks pass in
70.48 seconds under the existing backend profile. Checks cover hourly admission,
no immature queries, one horizon per run, first-window exclusion, partial-failure
retention, original-clock reconstruction, forged derived-completion refusal,
old source/deadline priority, optional-failure isolation, source/root drift,
index quota and nested scratch admission. Logs, including earlier fixture clock
refusals, are retained in `artifacts/shared-multiday-consumers-20261101.local/`.
The non-anchor fixture initially moved training/configuration clocks incorrectly;
its valid trained profile and original bindings were corrected. No production
clock or source guard was relaxed.

At 22:58:53 UTC the scheduler admitted the genuine retained 22:00:15 candidate
in its private namespace, with no database acquisitions while immature. At
23:07:31 the same original candidate's mature one-hour target was evaluated using
one bounded read-only BMS endpoint acquisition and no AC acquisition. Observed
reported SoC was 98.0%, nominal prediction 97.9200959925087% (error
-0.07990400749129378 percentage points), versus hold-initial 99.0% (error +1.0).
The first load hour remained availability-excluded. This is one comparison and
establishes neither predictive skill nor promotion.

The original report independently cold-replayed with 548 retained project/
companion source files, 69 numerical/runtime pins and all 113 loaded project
modules from the saved bundle. Its five dependency originals total 7,047,592
bytes, all retained, zero collection candidates. The original candidate bytes
and signatures stayed unchanged. Evidence is `schedule-pending-20261101T225853Z/`
and `schedule-mature-20261101T230731Z/`, including original acquisition/report,
source package, root/retention proofs, exact replay and qualifiers. That mature
report retains its exact source version; later index/scratch bookkeeping checks
do not rewrite or relabel its historical execution.

The entire scorer also ran successfully with the option enabled against an
isolated copy of the genuine 23:00:15 component forecast and a privately retained
candidate. Its actual private availability was 23:11:37.056963 while fresh.
Both original and final private executions published the existing calibrated
report and admitted the one future hourly candidate, with zero candidate source
acquisitions. Original writer and 29-root registry configurations stayed equal
to their selected bytes. Evidence is `private-scorer-input-20261101T231136Z/`,
with input/original copies, both stdout/stderr sets and qualification metadata.
No production outcome scheduling flag is selected by this source qualification.

Remaining release work: immutable scorer/dependency packaging and cold checks,
final private run from that package, guarded source-only scorer activation and
normal-operation/recovery observations. Continuing discovery/retention lifecycle,
chronological episodes, mature multiday comparisons, promotion and every other
full-plan S00–S22 requirement remain separate and open. Operational storage and
thermal products remain at their selected 24-hour horizons.

## Pinned schedule dependency closure

`household.state_archive_schedule` now binds an explicitly byte-pinned scheduler
index and every referenced candidate or retained outcome report, including their
original numerical and scoring sources. It validates the declared hourly sample
and original retention identity, rejects future assessments and cached clock
fields, deduplicates physical dependency originals, and rechecks all signatures
and bytes after traversal. Replacing the mutable index invalidates the proof.
The existing 512-origin, 10,000-object, 2 GiB and 16 MiB proof bounds apply.

This is a complete traversal of the named index, including an empty index. It is
not a census of the candidate namespace, other consumers or their live leases.
Every object retains unknown retention lifetime; all roots remain protected and
no collection or lifecycle authority is granted. Eighteen schedule/root checks
pass together in 36.67 seconds, including missing originals and resealed detached
proofs. The two initial failures were fixture contract mistakes (datetime versus
offset string and the retention result's field name); production guards were
preserved. The new root binder is source-only and separate from the immutable
scorer release. Its first actual read-only check at 23:44:51 UTC bound the empty
production schedule control (167 bytes), with zero collection candidates.

## Scorer source rollout

The exact dc92435 immutable package passed all 70 cold checks and its complete
private scorer execution. At 2026-11-01T23:40:35.111667+00:00,
the existing service's final owned source drop-in was changed to the qualified
package with `--multiday-candidates`. Effective-unit readback preserved the
installed **768 MiB minimum / 768 MiB preferred**, 24 tasks and 90 seconds; this
is the authoritative production setting, superseding earlier shorthand that
quoted the wrapper's 256 MiB source default. Existing deadline and old source
work priority remain intact. No service or timer was manually started.

The first ordinary invocation, 23:40:58–23:41:19 UTC, exited zero, published its
existing calibrated report, inspected four markers, admitted no hourly origin
and performed zero candidate acquisitions. The guarded prior-source rehearsal
then completed naturally at 23:45:50–23:46:09, exit zero, without the optional
candidate result. Forward source was restored at 23:46:25, whose next
ordinary invocation (23:50:58–23:51:18 UTC) also exited zero. It admitted the
genuine 23:00:15 candidate with zero source queries while immature. The original source drop-in, selected bytes, effective
settings, protected configuration hashes, initial candidate original metadata,
and both natural results are retained under
`score-release-20261101T233245Z/activation/`. The first preflight expected five
old-root occurrences; the actual four-occurrence drop-in was left unchanged,
and the path-count assertion was corrected before successful activation.

Seven dedicated root checks also pass, including index replacement during the
dependency traversal. The 53 existing candidate-custody, owner classification and retention/partition
compatibility checks also pass. Source and tests for the new schedule-root
binder remain separate from this installed scorer package. Mature production
outcomes and multiday/chronological scientific qualification remain outstanding;
current storage and thermal selections retain 24-hour numerical products.

At 23:51:31 UTC the source-only root binder validated that actual admitted
schedule: four physical originals, 1,085,047 bytes, zero collection candidates.
Final readback verified exact selected drop-in restoration, every packaged source
hash, protected configuration and initial candidate byte/metadata preservation.
First one-hour production maturity remains 00:05:15 UTC on November 2; no
retrospective availability or early acquisition is manufactured.

## Unsampled candidate namespace census

`bind_candidate_namespace` now inventories every v1/v2 candidate-retention marker
in the bounded forecast namespace, independently of the hourly schedule sample.
It binds candidate originals in batches of at most sixteen, deduplicates shared
source files, enforces the existing entry/object/byte/proof limits, and rechecks
all original files plus the directory signature after traversal. Unknown marker
versions, missing sources and concurrent publication invalidate the census.
`protected_candidate_namespace_plan` rebuilds the original proof before deriving
reachability; resealing a detached root set does not authorize omission.

Fourteen dedicated namespace/schedule checks pass in 16.27 seconds, covering
unsampled pending roots, empty namespaces, unknown versions, missing originals,
concurrent publication/index replacement, budget overflow and detached proofs.
At 23:53:07 UTC the actual production census bound all 17 markers (exercising
multiple batches), 17 pending-outcome roots and 35 distinct physical originals,
9,469,181 bytes. Every original remained retained, with zero collection
candidates. Private evidence is `candidate-namespace-20261101T2353Z/`, including
source qualification, root/retention proofs and the exact qualification command.
No acquisition, inference, production source selection or collection occurred.

This advances the candidate marker inventory only. The rest of the owner
namespace, original state/model parents, all consumers, live reader leases,
retention lifetimes and collection/recovery qualification remain open. The
new census is source-only; it is not installed as a production collector.

## Composition with existing retention and ownership

The schedule binding now groups more than 64 dependencies through explicit
zero-byte virtual nodes. This fixes a real compatibility gap: the scheduler
admits up to 512 origins, while the established custody composition accepts at
most 64 outgoing dependencies per node. Grouping preserves physical original
identities, complete reachability, source bytes, unknown lifetimes and all
existing limits. Groups receive deterministic semantic identities and do not
pretend to be physical archive files. Existing proof rebuilding still rejects
omitted or changed dependencies.

Thirty-four schedule/census/partition checks pass in 16.99 seconds, including
64/65/512-origin composition boundaries. Actual read-only qualification at
23:54:32 UTC composed all 17 candidate markers with the one sampled schedule:
36 unique objects, 9,469,714 physical bytes, 35 recognized immutable archive
originals and one protected owner control. Shared files were counted once.
Partitioned reachability retained all originals, with zero collection candidates.
Both source proofs were rebuilt after composition and ownership classification
and matched exactly. Evidence is `candidate-composition-20261101T2354Z/`.

This is actual integration of the candidate graphs with existing partitioned
retention and filesystem-owner classification, not a global consumer inventory
or permission to collect. Source remains uninstalled in the production scorer;
no model, service, timer, archive original or device setting changed. Full owner,
parent, database, runtime/consumer and lease coverage and lifecycle/recovery
qualification remain outstanding, as do mature/chronological outcomes and the
other normative S00–S22 gates.

## Complete calibrated-owner filesystem inventory

`state_archive_owner_inventory.capture_calibrated_owner` inventories every file
in the existing calibrated owner and its four registered one-level buckets.
It preserves the 10,000-entry, 16 MiB file/proof and 2 GiB aggregate bounds;
checks private single-link originals and literal paths; hashes and verifies
all bytes; and invalidates the census on file or directory changes during
traversal. Unrecognized/control files remain protected rather than omitted or
inferred to be obsolete. Source remains read-only and uninstalled.

Five tests pass for complete coverage, protected interrupted diagnostics,
symlink/nested/public-file refusal and concurrent publication. Actual bounded
qualification at 23:56:45 UTC covered 6,255 files / 1,190,116,157 bytes: 6,102
recognized immutable originals / 978,243,881 bytes and 153 protected control or
unknown files / 211,872,276 bytes. The same original graph passed existing
partitioned retention and owner classification: every original retained, zero
collection candidates. Evidence is `owner-inventory-20261101T2357Z/`, including
all byte pins/signatures, composition, retention and ownership proofs.

The owner includes about 212 MB of `.model-request`/`.model-result` diagnostics.
The existing dispatcher deliberately retains requests on numerical refusal and
also lacks cleanup on some exceptional paths. These historical originals were
not deleted or classified as safe-to-remove scratch. Their provenance, current
references and explicit lifecycle/recovery handling still need reconciliation;
future failure-path cleanup requires a separate tested change preserving required
failure evidence. Initial test invocation ended at resource admission (exit 75);
the corrected supported-interpreter invocation passed under unchanged limits.

Filesystem coverage is a particular optimistic snapshot. It does not establish
semantic reference closure, live consumer/lease coverage, evidence lifetimes,
continuous census or collection authority. Those and all other normative plan
gates remain open.

## Model-operation admission before allocation

The current dispatcher wrote `.model-request` before checking its producer
interpreter, deadline or owner capacity. Source now validates the interpreter
and pressure first, admits request plus bounded result/atomic/diagnostic
headroom through the existing 2 GiB/10,000-entry owner capacity check, then
stages the request. It rechecks pressure and recalculates the original remaining
deadline after staging; a pre-child refusal removes only that operation's new
request. Success keeps its existing cleanup. A genuine numerical refusal still
retains the exact request and diagnostic reference. No historical diagnostics
are deleted, relabelled or assigned an invented retention lifetime.

Fourteen admission/dispatcher checks pass, including guard/interpreter/quota/
deadline refusal, post-staging refusal, admission before launch, success cleanup
and retention of genuine numerical-failure evidence. The whole changed scorer
also completed with genuine inputs in the existing isolated private store,
published its calibrated report and left no operation request/result scratch.
Production source and protected configuration were verified unchanged. Evidence:
`SCORER_OPERATION_ADMISSION_FINAL_TESTS.log`,
`SCORER_OPERATION_PRIVATE_STDOUT.json`, `SCORER_OPERATION_PRIVATE_STDERR.log` and
`SCORER_OPERATION_SOURCE_QUALIFICATION.json` in the existing private artifact
root. This is source/private qualification, not deployment or evidence cleanup.

Timeout, invalid-result and genuine-refusal retention/lifecycle handling still
needs explicit qualification, as does existing report-write admission and the
remaining owner/consumer/lease/collection contract. The original model kernels,
producer registry, numerical selections, cadence and resource limits remain
unchanged. Package/recovery gates are required before installing this dispatcher.

## Post-launch failure evidence

The dispatcher now catches ordinary post-launch exceptions and retains a bounded
immutable `earthship-model-operation-failure/v1` record. It pins the exact
request bytes, any available bounded result bytes, actual record clock,
interpreter/producer selection, mode, error type and bounded diagnostic. A
read-back-verified original is written before the existing latest-error pointer.
Absent results remain absent; oversized results are explicitly unqualified and
receive no invented byte hash. Error-recording failure annotates and re-raises
the original failure rather than reporting success. Request/result failure
originals stay retained; no diagnostic lifetime or collection policy is invented.
The ownership classifier recognizes the new immutable record suffix.

Twenty-eight admission/dispatcher/ownership checks pass in 1.45 seconds. They
cover numerical refusal, timeout, malformed/missing result and diagnostic-volume
refusal, as well as an actual controlled sleeping-child timeout. That fixture
verifies the child PID is gone after timeout and the original request/failure
record remains. It exercises process cleanup without invoking a numerical
producer, acquiring telemetry or simulating a physical outcome. Tests and source
qualification are retained in the existing private artifact root under
`SCORER_FAILURE_EVIDENCE_FINAL_TESTS.log` and
`SCORER_FAILURE_EVIDENCE_SOURCE_QUALIFICATION.json`.

This source is not installed. Failure-record dependency binding, current and
historical diagnostic root discovery, lifecycle/leases, report-write admission,
packaging/recovery and mature production outcomes remain required. Existing
historical diagnostics and the selected production scorer remain unchanged.

## Literal failure-record dependency roots

`state_archive_operation_failures` now binds an explicitly pinned immutable
failure record to its original request and, where qualified, failed result.
The closed record contract and original ID, byte-hashed filename, assessment
clock, request nonce/size/hash, matching result nonce/size/hash and literal
in-owner paths are required. Changed files, future records, extra cached fields,
unknown result qualification and external result aliases are refused. A fresh
proof rebuild precedes retention planning. No numerical producer is imported or
run by this binder. Missing/oversized result evidence never becomes a qualified
original by inference.

Twenty-nine failure-root/admission/ownership checks pass in 1.41 seconds.
Fixture evidence demonstrates existing partitioned composition and owner
classification: one recognized immutable failure record, two protected
request/result originals, all retained, zero collection candidates. Scope is
explicitly synthetic failure provenance and process qualification, not a
production failure, valid numerical forecast or physical outcome. Private source
qualification is `SCORER_FAILURE_ROOT_SOURCE_QUALIFICATION.json`; its test log is
`SCORER_FAILURE_ROOT_QUALIFICATION_TESTS.log`.

The binder and changed dispatcher remain source-only. Historical diagnostics
without these original records cannot be retroactively assigned their clocks
or identities. Their real references, continuing root inventory, interpreter/
producer source closure, leases, lifecycle/collection recovery and package
activation still require evidence. Every other normative plan requirement remains
in force.

## Successor scorer package qualification

An immutable full-source package was produced from signed cb39b8aa09cf at
00:07:50 UTC November 2. Its existing calibrated numerical kernel, main scorer,
resource helpers and managed wrapper match the installed dc92435 package byte
for byte. Intended differences are the tested dispatcher admission/failure
handling and read-only archive/root modules. The package records all 3,030 source
file hashes and its original archive hash; every packaged source was verified
unchanged after qualification.

Directly from this immutable package, 25 scheduler/independent replay checks
passed in 51.12 seconds and 85 admission/failure/archive/ownership/partition
checks passed in 28.97 seconds. Both batches used the actual installed
768/768 MiB, 24-task and 90-second profile. A complete packaged scorer execution
against the isolated genuine-input store also exited successfully, published its
calibrated report and scored the actual retained 23:00:15 origin. Its successful
operation request/result scratch was clean. This remains private qualification;
it is not a new production invocation or a model-skill claim.

Evidence is `score-release-20261102T000750Z/`: immutable release, PACKAGE,
COLD_REPLAY_TESTS, COLD_ARCHIVE_TESTS, PRIVATE_SCORER stdout/stderr and
QUALIFICATION. Installed source and protected configuration remained unchanged.
Guarded successor activation, ordinary observations and prior/forward recovery
remain release work.

Production's first candidate-eligible ordinary run (00:05:57–00:06:25 UTC)
completed existing 24-hour scoring and deferred optional candidate reads. The
next run (00:10:57–00:11:23) completed existing 12-hour scoring and again deferred.
Both exited zero, used the existing source budget first and issued zero candidate
queries. The mature candidate report is still pending, not a successful or
failed observation. Evidence is `natural-mature-deferral-20261102T0006Z/` and
`NATURAL_PENDING_0010.json` in the successor package. No extra production scorer
was manually started to bypass the declared source-window policy.

## Successor source selection and first ordinary invocation

The qualified cb39b8aa09cf scorer package was selected at
00:12:55.105283 UTC November 2 while the service was inactive. Only the existing
owned service source paths changed. The candidate option, effective 768/768 MiB,
24-task/90-second wrapper, interpreter, other environment, deadline and timer
settings were preserved. Readback passed; no service or timer was manually
started. Original and selected drop-ins, effective configuration and automatic
restore procedure are retained under the successor package's `activation/`.

A separate read-only verification rehashed all 6,102 recognized immutable owner
originals from the complete earlier inventory: 978,243,881 bytes, with exact
original hashes and metadata unchanged after selection. Protected configuration
also matched. The qualifier initially used an unresolved relative self path and
failed before opening the inventory; resolving its path corrected that preflight.
No historical original was edited, repermissioned or deleted.

The first ordinary successor invocation, 00:15:50–00:16:16 UTC, exited zero,
published its existing calibrated report and scored the retained six-hour origin.
It correctly deferred optional candidate queries because existing scoring used
the source window. Candidate outcome reporting is still pending, not qualified
by this healthy run. Exact result/configuration and old candidate fingerprints
were retained and checked in `first-natural.json`; full earlier-original
preservation is recorded separately in `HISTORICAL_ORIGINALS.json`.

The successor remains selected. Paired prior/forward ordinary recovery, mature
candidate acquisition/replay, diagnostic lifecycle and every other full-plan
gate remain open; source selection is not scientific or physical qualification.

## Paired successor recovery and first natural mature candidate outcome

Previous source dc92435 was selected while inactive and its ordinary invocation
completed at 00:20:56–00:21:21 UTC November 2, exit zero. Successor cb39b8aa09cf
was restored at 00:21:45; its ordinary forward invocation completed at
00:25:57–00:26:20, also exit zero. The original candidate option, resource and
environment settings, producer registry and protected configuration stayed
unchanged. Exact forward drop-in and all 3,030 packaged byte pins were verified.
All 6,102 historical immutable owner originals / 978,243,881 bytes were rehashed
again after recovery with their original metadata unchanged. No service/timer
was manually started. Machine-readable evidence is the successor package's
`activation/RECOVERY_VERIFICATION.json` and retained source selections/results.

The prior run scored the original 23:00:15 calibrated forecast, giving the
current original-source cohort its first matched one-hour load/SoC pair. The
forward run preserved existing reporting and, once no existing acquisition used
the window, collected the private candidate's mature one-hour endpoint using
exactly one BMS acquisition and no AC acquisition. Report
`54554ced244b8767db2c9ee73a477bdad26b4c7e322189a2e59afb32dfa33481`
was assessed at 00:26:17.302796 UTC. Its candidate had actually become available
at 23:01:20.671877, before its 00:00:15 target but after the first load window
began. Thus endpoint scoring is prospective and first-hour load remains
availability-excluded. The legacy load pair is not silently relabelled as a
prospective candidate load pair.

The actual endpoint was 96.0% reported SoC, versus 96.29887203308587% nominal
prediction (signed error +0.2988720330858712 percentage points) and 98.0%
hold-initial (+2.0). Every later horizon remains not mature. This single pair
establishes neither independent chronological skill, physical calibration,
causal benefit nor promotion. Operational numerical selections remain unchanged.

At 00:26:53 the retained report was independently replayed using the original
pinned interpreter and complete saved execution bundle, with all 113 loaded
project modules from that bundle and exact original report bytes/clocks. Its
five dependency originals total 7,066,510 bytes; all remain retained with zero
collection candidates. Replay acquired no observations and cleaned its scratch.
Evidence is `natural-candidate-outcome-20261102T0010Z/` (the directory was
prepared earlier; the report/verification clocks record the actual later run).

The current private requirements ledger now references the scorer recovery and
prospective outcome evidence for Q30/Q34 without marking either full requirement
complete. Previous ledger bytes/metadata and their digest were preserved before
updating current status; deployed scorer and assessed integration source remain
separate identities. The full S00–S22 scope, complete owner/runtime/database/
consumer/lease and lifecycle work, remaining report admission, experiments,
chronological comparisons, cross-domain advisory and retirement/closure gates
remain open.

## Existing score/checkpoint write admission

The existing calibrated scorer now admits retained score/sample writes and mutable
index/report publication at their write boundaries through the original owner
capacity callback. Score admission includes the bounded sample and staging
headroom; sample admission is rechecked immediately before its immutable write.
Both originals are read back byte-for-byte. Verification time is still taken
only after physical score retention. The original score payload is detached
before callbacks and numerical/observational clocks are not rewritten.

Index/report payloads are canonically encoded, checked against their existing
1 MiB / 32 KiB reader limits and detached before admission callbacks. Existing
quota, staging and disk-reserve checks run immediately before checkpoint writes;
both files are read back against the admitted bytes. Quota/deadline refusal
before publication preserves prior checkpoints. Late sample-admission refusal
retains the already written score original while leaving checkpoints unchanged.
This does not introduce a cross-store transaction, durable reservation/lease or
collection policy; I/O failures between the existing checkpoint replacements
remain a distinct recovery requirement.

The initial combined publication/calibrated-outcome batch passed 19 checks in
83.06 seconds under the existing 90-second wrapper. After adding the late-sample
case, all nine dedicated publication checks passed in 14.64 seconds. Tests cover
actual original score/sample readback and verification ordering, quota/guard
refusal, original retention after late refusal, reader bounds, detached report
clocks and existing calibrated-outcome semantics. Run the publication and old
calibrated-outcome files as separate resource-bounded jobs for current replay;
the initial combined batch predates the additional late-sample test.

At 00:51 UTC the complete modified scorer ran successfully against the existing
isolated genuine-input store. Its original index bytes were identical afterward;
all numerical and original-sample report fields matched. Only `generated_at`,
`valid_until` and `view_sha256` refreshed, with the same performance-report
publication lifetime. No operation scratch remained. Installed source selection
and protected configuration stayed unchanged. Evidence is
`score-publication-qualification-20261102T005121Z/` and the two
`SCORER_PUBLICATION_ADMISSION*TESTS.log` files in the private artifact root.

This is source/private qualification only. Cold packaging, coordinated source
selection and natural/recovery observations for these main-scorer changes remain
pending. Full owner/consumer/lease/lifecycle, report I/O recovery, chronological
and horizon/advisory/retirement acceptance remain separate full-plan work.

## Publication-admission release and first ordinary run

The signed 1552478 source was cold-packaged at 00:56:47 UTC November 2 with
3,033 exact file pins. Its calibrated numerical kernel, dispatcher and resource
helpers are unchanged from the installed predecessor. The immutable package
passed 21 publication/scheduler checks in 42.79 seconds and 11 existing
calibrated-outcome checks in 76.58 seconds, as separate jobs under the installed
768/768 MiB, 24-task, 90-second profile. A full packaged private scorer run
succeeded with identical index bytes and numeric/original-sample fields; only
performance generation/expiry/hash refreshed with unchanged lifetime and no
operation scratch. All packaged source hashes and protected settings matched.

At 01:01:55 UTC the inactive existing service selected this source through its
owned drop-in, preserving candidate mode, interpreter, limits, other environment
and timer. No service/timer was manually started. Its first ordinary invocation,
01:05:57–01:06:22 UTC, exited zero, scored the retained six-hour origin and
published through the new write-boundary checks. Optional candidate acquisition
properly deferred behind existing source reads. Timer and actual result metadata
are retained, rather than inferring operation from selection alone.

After this run, all 6,102 previously inventoried immutable owner originals /
978,243,881 bytes were rehashed again with unchanged signatures. Evidence is
`score-publication-release-20261102T005647Z/`: immutable package, two cold logs,
private input/before/output/qualification files and `activation/` selection,
first-natural/timer and historical-original checks. Source remains selected;
paired prior/forward ordinary recovery for this particular main-scorer change
is still pending. Prior component recovery is not substituted for that check.

## Publication-release paired ordinary recovery

Prior cb39b8aa09cf source was selected while inactive; its ordinary run completed
at 01:15:58–01:16:23 UTC November 2, exit zero. Publication-admission 1552478 was
restored at 01:17:48; the ordinary forward run completed at
01:20:59–01:21:27, also exit zero. Both preserved calibrated reporting and its
actual growing observation set. Optional candidate reads correctly deferred
behind existing source acquisitions. No service or timer was manually started.

The final verifier checks three distinct first/prior/forward invocations, exact
forward drop-in, all 3,033 packaged source hashes, protected configuration and
all 6,102 historical immutable owner files / 978,243,881 bytes with unchanged
hashes/signatures. Evidence is the publication release's
`activation/RECOVERY_VERIFICATION.json`, both selection records, all actual
results and `RECOVERY_HISTORICAL_ORIGINALS.json`. The new release remains selected.
This closes that component's paired recovery, not the complete cross-owner
lifecycle, consumer, scientific or full-plan gates.

## November 20 scheduler memory and scorer package

The due-origin scan used to keep the receipt and previous report for every
eligible origin until the scan finished. The revised selector streams the
eligible origins, retaining the earliest target and breaking ties by retention
ID. It continues validating all indexed origins, including entries after the
current winner. It still requests at most one horizon and two source reads.

An isolated 32-origin regression reproduced 64 simultaneously live receipt
and report objects on the old path. The revised path kept at most five during
that test. The read-only comparison below used the same 216 pinned origins,
their original receipt and score files, and a fresh process for each run.

| Comparison clock | Installed peak RSS | Revised peak RSS | Selection |
| --- | ---: | ---: | --- |
| As recorded, 06:32 UTC November 20 | 101.1 MiB | 98.6 MiB | No due origin |
| Simulated three-day delay | 146.1 MiB | 102.0 MiB | Same 72-hour target, prior report and two pending reads |

These are single-run process peaks for the due-origin selector. The delayed
clock exercises backlog handling. The comparison issued zero database queries.

The private package in
`artifacts/multiday-scheduler-retention-20261120.local/scorer-successor`
derives from the installed 587-file scorer package. Six files change. The
package preserves the installed 20,000-entry forecast reader and archive
write-set limits. Cold readback using two real original reports reproduced
the corrected AC loads and the original SoC results for all six leads.
The proposed selector changes four references to the package path. Its
reverse replacement reproduced the original selector bytes exactly. Actual
service selection, a naturally scheduled readback and production rollback
remain separate checks.

Source regression passed 89 cases. All 271 package tests passed with no skips.
The test scope peaked at 335,826,944 bytes and recorded zero memory-limit,
OOM or task-limit events. A private transaction rehearsal verified install,
restore, repeated restore and refusal while the scorer or its timer is active.
The original live selector was read back after the rehearsal.
