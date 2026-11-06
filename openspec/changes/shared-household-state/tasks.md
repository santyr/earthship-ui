# Implementation tasks

Specification: original revision 4 package; OpenSpec replaces its historical Superpowers workflow.

## Current archive incident, 2026-11-04

- [x] Revalidate the production archive failure under its existing publication lock; retain a read-only incident record and verify expired daily forecasts return 503.
- [x] Correct source-only whole-root confirmation and actual-clock recovery; verify 76 affected checks and the additional recovery-clock check.
- [x] Prepare a signed minimal recovery package from the deployed source, matching runtime profiles and exact unselected configuration diffs; verify cold/closed-stage tests and read-only repeated old/new family checks.
- [x] Obtain explicit approval for the service-impacting native-reservation rehearsal and temporary shared-archive budget exception; automatic approval review rejected the rehearsal before process launch.
- [x] Recover production publication within an approved storage budget while preserving dependent originals; qualify source rollout and natural fresh numerical publication.

See `docs/operations/household-state-archive-incident-20261104.md`. Source tests do not establish deployment or archive recovery.
The concrete unselected candidate and approval boundary are in `docs/operations/household-state-archive-recovery-review-20261104.md`.

- [ ] S00 Establish the local baseline and implementation boundaries
- [ ] S01 Version the shared input and entity contracts

  Historical compatibility evidence: the named `test_old_snapshot_replay_unchanged`
  now compares the legacy constructor with a pinned synthetic original-v1 fixture.
  Contract unittest discovery passes 21 cases; the affected regression run passes
  78 cases including those contracts. This does not close S01; see
  `docs/operations/household-state-legacy-snapshot-20261106.md` for source,
  regression-attempt and live-observation boundaries.
- [ ] S02 Bind actual observations and capability context once

  Source-path evidence: `test_household_state_sources.py` covers the six named
  restored/autoupdate, unchanged-poll, MPPT/inverter, unknown-vent and mapping-epoch
  cases through existing adapters, typed projection, history and features.
  Together with affected regressions and a no-reacquisition integration check,
  82 cases pass. This does not close actual binding or commissioning acceptance;
  see `docs/operations/household-state-source-integration-20261106.md`.
- [ ] S03 Retain append-only state, action and outcome evidence
- [ ] S04 Make charge state and accounting explicit
- [ ] S05 Assemble the common household read model
- [ ] S06 Centralize forecast and model selection
- [ ] S07 Share numerical products and derive summaries
- [ ] S08 Commit one selected forecast inside shared state
- [ ] S09 Migrate UI and algorithm readers to the shared object
- [ ] S10 Create common features and point-in-time datasets
- [ ] S11 Implement cross-domain experiment and promotion reports
- [ ] S12 Evaluate behavior-aware electrical demand
- [ ] S13 Evaluate shared thermal, vent and shade features
- [ ] S14 Evaluate charge-aware storage/capture candidates
- [ ] S15 Evaluate bounded whole-house scenarios
- [ ] S16 Coordinate non-conflicting household advice
- [ ] S17 Present integrated advice without conflating observations or control
- [ ] S18 Qualify multiday trajectories through the same graph
- [ ] S19 Migrate OpenHAB/rule consumers with a single read projection
- [ ] S20 Add lineage, quality, drift and resource monitoring
- [ ] S21 Retire redundant operational producers, preserve replay
- [ ] S22 Verify end-to-end, release in stages, and hand over

## Verified initial source slice (not full task acceptance)

- [x] Preserve the original dirty checkout; create an isolated signed implementation branch.
- [x] Add typed immutable state, publication, evidence recovery and charge-accounting contracts.
- [x] Add selected component publication hooks and reversible read-only shared dashboard mode, both off by default.
- [x] Add point-in-time learning infrastructure and run the limited H06 comparison; reject the worse candidate.
- [x] Verify affected backend (175), full frontend (3,477), legacy geometry (82) and shared geometry (2) checks.
- [x] Document operating limits, staged retirement and rollback without changing production.

The main S00–S22 boxes remain open because their complete acceptance criteria are not met. See `docs/operations/household-state.md` for remaining software and qualification work. Private reports distinguish source checks, deployment, model qualification and physical evidence.

## Authorized staged rollout, 2026-10-31

- [x] Package immutable runtime and preserve the previous UI/worker definitions.
- [x] Rebind and validate only the reviewed worker source profile; preserve the original model/configuration/authorization.
- [x] Observe two natural shadow issues and confirm nine-product parity plus explicit frozen component numerical replay.
- [x] Select the read-only shared display and the same writer's operational root; verify HTTP 200, source identity, telemetry proxy and restored path activation.
- [x] Complete the live browser audit after the existing training reservation releases: five routes at two viewports, no mutation attempts, page errors, overflow or legacy forecast reads.
- [x] Observe the 19:00 UTC natural publication through the operational root and verify confirmed SoC/PV/capture parity.

Stage D policy/action qualification, model refinement and complete S00–S22 closure are not implied by Stage C deployment. Runtime and evidence details are in `docs/operations/household-state-rollout-2026-10-31.md`.

- [x] Append the immutable source/interpreter to the existing replay registry, preserving all 21 prior entries; verify existing outcome scoring succeeds.
- [x] Rehearse previous UI/worker rollback and shared restoration; retain exact state bytes/clocks and the replay registry.
- [x] Restore Home's native daily weather icon strip and suppress its independent PV estimates in shared mode; verify 18 focused unit checks and 82 legacy / 2 shared layout checks.
- [x] Select and visually verify Home icons in the live UI: ten day icons at both supported sizes.

Home's native daily weather publication and detail reader remain compatibility consumers pending a condition-rich shared weather product. The shared 24-hour numeric panel does not replace that icon UI.

- [x] Review the remaining pages; restore native Weather hourly/daily visualizations and the shared-data Earthship thermal card/plot; retain unknown evidence as unknown.
- [x] Verify affected frontend suites (35 page/card/view and 19 weather-detail checks), legacy layouts (82), and enhanced shared-mode fixtures (2).
- [x] Complete final live six-page, weather-modal, both shade tabs and thermal-details verification at 1340×800 and 1280×720; no browser errors, horizontal overflow, legacy forecast reads or mutation attempts.

## Full-plan completion work (goal remains active)

- [x] Repair OpenSpec design/delta artifacts so strict validation passes and the complete revision-4 scope remains normative.
- [x] Reproduce and fix journal reads that could trust corrupted index timestamps or modified original facts.
- [x] Serialize original/index binding, atomic rebuild, owned corrupt-index quarantine and original-preserving recovery.
- [x] Add guarded opt-in ingestion of already-acquired snapshot facts through the existing selected worker; retain first ingestion availability and distinct native observations.
- [x] Verify affected source suites (189), followed by focused recovery/worker checks (36) and final journal checks (22).
- [x] Rehearse against actual retained originals; install through the existing worker; verify 20:05/20:10 UTC natural ingestion, unchanged numerical output, original-preserving recovery and successful scheduled scoring.

These are concrete S03/S08/S10 subtasks. They do not close the main task boxes or replace the remaining source inventory, action imports, common graph, experiments, scenarios, migrations, monitoring and retirement work.

Next acceptance work remains the full S00–S22 scope. Specific gaps confirmed during this pass include complete installed writer/consumer/entity inventory; distinct native receiver-acquisition versus sensor measurement clocks; actual action/outcome imports; feature queries bounded before SQLite row limits; historical window coverage/expiry semantics and exact serving vectors; common numerical producers and condition-rich weather migration; H01–H05 experiments; coupled scenarios/advice; longer horizons; projection/monitoring/retention and retirement.


## Bounded historical features and serving evidence

- [x] Apply explicit event-window bounds in the history query before the row limit, while retaining original/index validation and both knowledge cutoffs.
- [x] Add a versioned v2 sample-window transform with explicit units, single-epoch policy, minimum sample count and maximum coverage gap; preserve v1 replay behavior.
- [x] Require retained, identity-verified serving vectors and exact reconstruction equality before classifying a dataset as as-served; retain disagreement exclusions.
- [x] Verify 33 focused history, ingestion, learning and feature checks under the existing resource admission limits; strict OpenSpec validation passes.

This is source implementation only. It is not installed in the numerical worker and no existing model is claimed to have served v2 features. S10 remains open: target/episode builders, full registry metadata, interval-weighted transforms and actual model serving-vector retention/integration are still required. Window sample means do not imply continuous coverage or time-weighted means.


## Observed target episodes

- [x] Add deterministic demand-day targets over typed original AC power facts, civil-day DST boundaries, source deduplication, bounded adjacent-endpoint integration, native units and explicit gap/epoch censorship.
- [x] Add sensor-location thermal endpoints that preserve event/availability clocks, endpoint age and original fact references; predictions and estimates cannot become observed labels.
- [x] Add vent/shade/fan action-observation windows distinguishing confirmed physical feedback from requests, acknowledgements, transport acceptance and operator reports. Observed changes remain associations, not action-effect qualification.
- [x] Verify 43 affected episode/feature/learning/history/ingestion checks through existing resource admission.

These target builders are source-only and do not acquire telemetry, alter devices, or claim actual action support. Production archive adapters, retained outcome ingestion, charge-cycle/storm/recovery builders, model experiment integration and exact operational serving vectors remain outstanding; S10 and the full plan remain open.

## Retained selected-baseline demand comparison

- [x] Bind observed demand targets to existing complete calibrated scores and original qualified AC interval accounting; preserve exact selected baseline/model identity and native stream epoch.
- [x] Add chronological training-only AC-anomaly residual candidate and global-residual ablation without treating weather or anomalies as confirmed household behavior.
- [x] Run the bounded real-data diagnostic: 92 rows, 57 matched held-out targets across four days; candidate MAE 0.03792665 kWh versus selected baseline 0.02826465 kWh. Retain baseline.
- [x] Freeze original index bytes and verify immutable dataset/experiment replay identities through the reusable CLI.
- [x] Verify all 46 affected demand/episode/feature/learning/calibrated-outcome/AC-accounting checks against stable source files; strict OpenSpec validation passes.

This is an H01 diagnostic result, not full S12 completion. See `docs/operations/household-state-demand-experiment.md` for source, evidence, qualification and remaining scope. No production model was changed.

## Actual selected component numerical graph

- [x] Route the selected component PV and constant/profiled/raw-comparison storage kernels through explicit shared graph nodes, preserving existing physics and receipt output fields.
- [x] Scope the bounded inference cache to one verified component owner/publication opportunity and include graph source files in the exact runtime profile.
- [x] Verify bank/current-load/profiled-load changes invalidate storage dependents while reusing PV; metadata-only changes reuse identical physics; cached results still enforce owner expiry.
- [x] Verify 38 affected graph/owner/worker/receipt checks. Reconstruct retained production inputs through their original producer and confirm exact forcing and complete output parity at origin 20:40:15 UTC; repeated calculation reuses all six nodes.

This advances actual S07 computation, not just a projection wrapper. Weather/thermal and daily-PV producer consolidation, common load computation, extended coverage, complete per-product applicability and writer retirement remain open. Deployment evidence is separate from source checks.

- [x] Deploy immutable selected-graph source `4f6595e`, validate its runtime-only profile change, preserve all prior replay roots and rehearse previous worker restoration without changing state bytes.
- [x] Verify the 20:50:15 UTC natural nine-product publication, confirmed SoC/PV parity, 20-event history and identical HTTP state; normal downstream scoring succeeds at 20:51 UTC. UI/model/resource/equipment settings remain unchanged.

S07 remains open for common weather/thermal/load and extended daily-PV migration; no old producer is retired by this rollout.

## Native raw-energy and learned-load graph integration

- [x] Route actual native energy and admitted learned-load/profiled-storage sealing through the common graph, retaining existing source admission, receipt semantics and independent replay.
- [x] Forward the coordinator's existing resource guard to graph nodes; include graph/adapter files in the exact profiled runtime.
- [x] Replace whole-snapshot raw-node cache dependencies with consumed energy/weather slices; rebind current snapshot/weather lineage outside cached numerics.
- [x] Verify 33 native graph/cycle/energy/load/replay checks, including room-update reuse, bank-only load reuse, cold audit isolation and guard enforcement.
- [x] Compare retained 20:55:15 UTC production inputs: exact raw PV, flows, constant storage, learned load and profiled storage parity.

Native producer deployment and complete cross-domain/extended daily computation remain open. These source changes do not alter the installed `4f6595e` component worker or the UI.

- [x] Verify an additional 22 downstream profile reader/scorer/outcome/component-file checks (55 affected checks total across the two bounded runs).
- [x] Run the reusable parity CLI on the retained 21:00:15 UTC issue; retain exact five-output comparison and tested source runtime manifests in immutable private evidence.

## Thermal/weather graph and validated context reuse

- [x] Route actual planner thermal rollout and frozen weather view through independent shared graph nodes; preserve original source/model binding, applicability, output and strict native publication behavior.
- [x] Key thermal numerics on consumed model/forcing/state/geometry/action inputs, rebind wrapper lineage after lookup and forward the native coordinator guard.
- [x] Reuse constructor-validated immutable weather/prepared contexts in weather, configured-energy and measured-weather snapshots; retain fresh-context audits and detached returned documents.
- [x] Verify 40 graph/snapshot/native-cycle checks plus 52 configured-source/planner/replay checks under unchanged resource admission.
- [x] Reproduce exact seven-output parity from retained 21:10:15 UTC production inputs with the reusable v2 CLI and immutable tested-runtime evidence.

Native activation, common cycle/cache ownership across receipt boundaries, extended daily/72-hour computation, remaining consumer migrations, monitoring and retirement remain open. Source verification is not production activation or full S07 acceptance.

## Native graph rollout and future source continuity

- [x] Reconcile the deployable native source from its exact live 0ac41b8 authority, preserving all protected model/runtime hashes and the original package bound.
- [x] Add a strict same-model source-only adapter over the existing lock/reservation/qualifier/geometry/family transaction, leaving training-coverage advancement unchanged; verify its invariant and reservation tests.
- [x] Activate 480-source native package b255d5a through its trusted learner-state run; verify effective definitions, original preparer enablement and restored external reservation.
- [x] Verify the natural 22:00:15 UTC native-to-component-to-shared publication: nine products, confirmed SoC/PV parity, 48-event history and identical HTTP state.
- [x] Observe normal native/calibrated scoring success and all original serving/retraining timers active.
- [x] Select frozen b255d5a source for the normal retraining service while preserving configuration/cadence/resource arguments and all service caps; do not launch a training run or reset its counters.
- [x] Preserve the refused staging attempt and verified operator timer reconciliation; verify original dirty checkout HEAD/status/index unchanged.

The installed native package is a focused source authority; the complete integration source and full S00–S22 checklist remain here. Native reverse-rollout rehearsal, complete common-cycle ownership, multiday/daily-PV/consumer migration, remaining experiments, monitoring and retirement remain open.

## Condition-rich weather source selection

- [x] Prepare condition-rich near weather from the exact retained numerical native capsule, with no independent short-source reselection.
- [x] Select the extended original at the numerical acquisition cutoff and retain independent profile lineage, original clocks and explicit missing coverage.
- [x] Reconstruct the actual 22:15:15 UTC issue read-only: 14 hourly rows, seven compact daily rows, ten detail days and bounded payload; retain full originals and explicit floating-point parity limits.

This is source-only S07/S09 progress. Publication-owner integration, browser migration, live verification, rollback
and redundant weather-writer retirement remain open. See
`docs/operations/household-state-selected-weather.md`.

- [x] Add closed, identified raw condition detail in versioned forecast bundle v2 while preserving default v1 construction and validation.
- [x] Bind the optional weather view to the plan's exact retained numerical forecast, shared input/scenario and original clocks; reject mismatched numerical parents.
- [x] Verify 50 affected backend tests plus 14 subtests, strict OpenSpec validation and an unpublished actual-parent bundle with all nine products and ten weather days within 512 KiB.

The initial weather view explicitly carries raw values. The following source
extension also carries selected local correction models and production detail
v3. Neither source slice implies publisher integration, producer retirement or
live deployment.

- [x] Extend the shared weather source contract to selected production detail v3, preserving fitted/native points and ranges, explicit target semantics, original model/context clocks and raw fallback.
- [x] Reuse the validated native outdoor receipt through the existing selected-weather owner, without another sensor/database acquisition.
- [x] Migrate Home, Weather, modal and expanded production-range source readers to the same versioned shared bundle with wire validation, original expiry and no independent forecast fallback/subscription.
- [x] Reconstruct the actual 22:40:15 UTC issue with all eight existing models unchanged, 720 fitted rows, exact production-detail parity and a bounded public root; do not publish or activate it.
- [x] Verify backend/context, frontend/range and both shared/legacy browser paths as recorded in `docs/operations/household-state-selected-weather.md`.

Publisher/acquisition-owner integration, common-cycle numerical ownership,
retained originals, live v2 selection, diagnostic consumers, metadata size
normalization, rollback and weather producer retirement remain open.

## User-directed Home presentation and charger modeling

- [x] Deploy isolated Home UI d89a60c: one feels-like/RH/H/L row and actual OpenHAB ChargerStatus label; verify six live pages and both tablet sizes, preserving native-weather compatibility.
- [x] Confirm live native code 773 / Float, current source-update timestamp and actual managed mapping/freshness owner; confirm historical PV proxy training already uses Bulk-mode censoring.
- [x] Bind charger stage and its original source-update/availability/epoch evidence through the existing acquisition owner into actual selected energy-model inputs and retained history; verify natural 23:25:15 UTC Float context across all five storage paths and HTTP/history projections.
- [ ] Evaluate charge-aware acceptance/finishing behavior against existing outcomes, preserving nominal capacity, BMS SoC, original replay and explicit scientific/activation gates.
- [x] Verify natural model/publication use of the charging-state Item; acceptance/taper numerical qualification remains separately open.

Details and live UI evidence: `docs/operations/home-charger-stage-2026-10-31.md`.

- [x] Add versioned charger-source acquisition under the existing collector deadline, preserving original v1 replay and independent power/PV availability.
- [x] Carry a typed derived stage context with original expiry/availability through native persistence, nominal/profiled storage and selected-component input/graph source paths; retain stage-specific acceptance qualification without inventing taper, capacity or completion.
- [x] Verify 94 focused and 92 downstream integration checks, plus 93 focused native-authority checks; retain actual Float acquisition/replay under the original ten-second budget.
- [x] Activate native 97aac95 and shared worker bc6a09a; observe natural 23:25:15 UTC phase-bearing forecasts, matching shared derived history/API, successful 23:26 native/calibrated scoring and unchanged normal retraining configuration/cadence.

Source implementation and evidence are described in
`docs/operations/household-charge-model-context.md`. S04/S14 and the complete
plan remain open; stage-conditioned numerical acceptance calibration is not
established by the source context or by a successful deployment.

## Retained charger-phase endpoint diagnostic

- [x] Freeze the existing 94-origin outcome index and acquire eight bounded read-only OpenHAB stage-history windows; retain 313 original events with retrospective availability classification.
- [x] Add original-score/sample/endpoint custody checks, phase-event bracketing and per-bank/BMS/horizon cohorts; retain original selected baseline/model identities without claiming as-served historical stage freshness.
- [x] Compare training-only initial-phase residuals and a phase-free residual ablation at 1/6/12/24 hours, with whole-day chronological splits, embargo, target/label maturity checks, matched coverage and upper/low-SoC slices.
- [x] Run and replay all four real-data diagnostics with identical immutable IDs; retain the operational model because results are mixed and depletion/charge-cycle qualification is absent.
- [x] Verify 47 affected accounting, source-context, learning and actual-model-input checks under unchanged resource admission.

This is H04 diagnostic evidence, not complete S14 acceptance or model promotion.
Details, metrics, limitations and remaining charge-cycle/terminal-boundary work
are in `docs/operations/household-state-charge-experiment.md`. All original
S00–S22 requirements remain normative.

## Bounded condition-rich weather lineage

- [x] Add an optional, lossless compact source/model/admission reference table; retain default expanded replay and all raw/local points, ranges and original clocks.
- [x] Validate bounded unique ordered references and original semantics in Python and browser readers; preserve wire identities and cached original-expiry behavior.
- [x] Rebuild the exact retained 22:40:15 UTC production issue: 491,382 to 393,232 bytes, all 447 displayed points/eight models retained, exact lineage expansion, detail, numerical-product and snapshot parity.
- [x] Verify actual retained wire-reader replay (ten days/447 range rows/eight models), 42 backend tests plus 14 subtests and 76 frontend checks under unchanged resource limits.

Publication/acquisition-owner integration, original emission custody, live
condition-rich selection, diagnostic consumers, rollback and redundant weather
producer retirement remain open. See `docs/operations/household-state-selected-weather.md`.

## Common publisher weather ownership and original custody

- [x] Add an opt-in existing-config weather owner that reuses native near-weather/outdoor acquisition, checks the same reviewed site and model profile, and selects extended originals at the native cutoff without another acquisition or model registry.
- [x] Prepare once for partial/final shared publication; bind the public producer revision and preserve energy when selected weather is unavailable or its optional preparation budget expires.
- [x] Retain bounded lossless originals before the public pointer, sharing the existing writer lock and total byte/object quota; add separately identified actual shared-root readback receipts without fabricating OpenHAB emissions or renewing clocks.
- [x] Add exact-runtime cold numerical replay and verify fitted originals, failed-commit/confirmation paths, combined quota enforcement, source/site/refusal and no-acquisition contracts through the retained test runs.
- [x] Reconcile selected weather runtime/profile; stage compatible parser and two complete shadow issues; verify natural enriched publication/custody, strict live readers and source-selection reversal.
- [ ] Integrate shared-weather emission scoring and verify mature new-source outcomes; complete full fault/reversal qualification.
- [ ] Deduplicate retained weather originals under the existing aggregate quota, preserving v1 replay, original identities and write-before-pointer custody.

Source contract and explicit activation/scoring/retention boundaries are in
`docs/operations/household-state-weather-owner.md`. This advances S07/S08 source
implementation; full S00–S22 scope remains open.

## Deduplicated weather storage implementation

- [x] Add lossless content-addressed model/source/admission encoding with exact original-byte reconstruction; verify cross-issue sharing, missing/corrupt blobs, unsafe/duplicate references and original-hash refusal (four focused checks).
- [x] Integrate v2 capsules into locked publication, aggregate byte/object quotas and pending-link recovery, retaining v1 replay and write-before-pointer custody.
- [ ] Verify real retained packet parity and measured savings, quota/failure recovery and cold replay before immutable deployment.

The publication integration is source-only. Existing retention bounds and
deployed source selections are unchanged.

- [x] Verify five retained real packets and 69.009% aggregate private-custody savings; preserve exact originals/projections.
- [x] Verify immutable-release shadow publication, repeated blob reuse at the exact quota and unchanged selected component profile.
- [x] Select storage source 372f8ae in the idle existing worker; preserve all 26 prior replay roots, model/configuration/resource limits and UI selection.
- [x] Verify natural 01:10:15 operational v2 capsule, exact original reconstruction/projection and actual issued receipt/root-byte equality.
- [ ] Verify subsequent scoring/replay source dispatch, source reversal and sustained retention monitoring; implement dependency-aware lifecycle before S20/S22 closure.


## Archive health observations

- [x] Add bounded read-only common-archive headroom reporting with every custody bucket, remaining object/byte quota and physical disk reserve; distinguish writer contention from a valid sample.
- [x] Verify no-write, busy-writer and missing-lock behavior plus existing state-health checks (four total); retain actual operational headroom sample.
- [x] Observe successful scheduled calibrated scoring at 01:10:50–01:11:13 after storage selection, without claiming new issue maturity.
- [ ] Integrate archive health with the existing monitoring owner and finish the remaining lineage, feature mismatch, coverage/drift and lifecycle requirements of S20.

- [x] Connect archive observations to the existing worker result owner, preserving default/no-shared behavior and confirmed publication truth on busy/unreadable monitoring; verify all 27 affected checks.
- [x] Rebind the runtime-only component profile and verify natural existing-result-file health reporting before claiming this monitoring integration deployed.


## Installed baseline refresh

- [x] Observe 40 matching installed user units through effective systemd properties/definitions; retain source directories, schedule/resource properties and command/definition identities without credentials.
- [x] Read all 44 installed OpenHAB rules with existing reader credentials; identify nine rules referencing candidate energy/forecast Items, retaining hashes and module types without private rule bodies.
- [x] Add the missing operations source-map artifact and append the current observation to the original report map without erasing its baseline.
- [ ] Classify actual writers/readers from source and execution paths, reconcile dynamic native selection and cover widgets/scripts/HTTP consumers; lexical matches and inactive oneshot services do not establish retirement eligibility.

Evidence is under `artifacts/shared-state-inventory-20261101.local/`. S00 remains
open. The initial UI proxy rule request was denied; direct configured-reader
access succeeded after correcting the duplicated REST path. No permission,
rule, timer, Item or equipment state was changed.


## Actual rule call sites and retirement boundaries

- [x] Inspect all 44 installed rule sources for literal module/read/update/command dependencies without executing them; retain 86 literal operations and 116 explicitly unresolved helper/receiver call sites.
- [x] Correct an extractor error that interpreted receiver command values as Item arguments; retain the preliminary result separately and use the corrected evidence only.
- [x] Identify current Home/Energy runtime and sanity-check consumers, preserving their diagnostic role pending actual zero-sentinel producer review.
- [x] Correct stale retirement metadata to identify the selected shared writer and active independent weather compatibility publisher; keep native raw-energy dependencies and every retirement gate explicit.
- [ ] Resolve helper/receiver dependencies, runtime estimator variants, installed widgets and remaining consumers before changing semantic Items or disabling any producer.


## Charge episode semantic repairs

- [x] Reproduce and fix loss of six valid native stages in the separate charge-history helper; preserve terminal direction and unknown completion/ETA independently.
- [x] Reproduce and fix false milestone transitions across known unqualified, invalid or changed-epoch intermediate rows.
- [x] Verify 30 affected checks plus nine subtests with supported acquisition/model-input dependencies under the existing resource wrapper.
- [ ] Finish actual runtime producer/sentinel review, qualified time-gap policy and retained episode diagnostics; source fixes do not close S04/S14 or change deployed numerical models.


## Terminal-power history prerequisite

- [x] Identify an omitted already-acquired terminal DC measurement in the typed snapshot adapter; bind it with original watts, signed value, clocks, source/epoch metadata and unknown hardware epoch.
- [x] Verify the field enters existing immutable history without a new collector; 58 affected checks plus nine subtests pass.
- [x] Verify exact original -236 W value/provenance against an actual completed native cycle, without acquisition, publication or retrospective ingestion.
- [ ] Deploy the adapter with the pending result-owner changes and verify natural history; finish qualified episode interval/gap semantics and diagnostics before S04/S14 acceptance.


## Combined terminal-power / result-owner rollout

- [x] Verify 84 combined checks plus nine subtests; stage immutable 2f0aed9 and a runtime-only component profile with unchanged numerical models/configuration.
- [x] Verify the natural 01:20:15 private shadow: all nine numerical products match live, terminal power enters history, weather originals validate and the existing result includes archive health.
- [x] Select the idle existing worker at 01:21:43, preserving all 27 prior replay roots, resources and UI/weather selections.
- [x] Observe natural 01:25:15 terminal-power field/history and existing-result archive health with confirmed weather retention; worker completed successfully at 01:26:10.
- [ ] Complete source reversal and downstream scoring verification for this selection.


## Explicit terminal-window accounting

- [x] Add separate versioned mature-window accounting with original interval source/epoch/cutoff qualification, complete head/tail coverage and bounded interval length; preserve the original API.
- [x] Censor missing/unqualified/late/changed-epoch intervals, keep partial sums explicitly scoped, and return null energy when no supported intervals exist.
- [x] Verify ten focused accounting/context checks, including conservation, gaps and overlap refusal.
- [ ] Bind a real qualified interval-mean source and publish actual charge-window diagnostics; point samples must not be relabelled as measured interval energy or recoverable capacity.


## Existing held-power authority reuse

- [x] Reuse established Solar_PV receipt parsing, evidence-bounded interval construction and signed accounting; retain original expiry, invalidation, sequence and activation-cutoff behavior.
- [x] Add bounded known-at/epoch qualification, source receipt/runtime identities, null missing energy and explicit held-reading scope without capacity/completion claims.
- [x] Verify 32 affected checks plus nine subtests under unchanged limits; correct the synthetic activation fixture rather than bypass the existing authority.
- [x] Acquire a real bounded original receipt window with proven source activation/epoch and retain the actual charge diagnostic; do not substitute inferred interval means or fabricated historical cutover.


## Actual terminal receipt-window evidence

- [x] Resolve the actual configured power-stream activation and acquire a bounded completed 15-minute window with the existing read-only account/REPEATABLE READ transaction; retain 557 originals and actual acquisition availability.
- [x] Produce a censored diagnostic with 899.949/900 supported seconds and 0.0664646567 kWh discharge; preserve the 0.051-second gap and unknown capacity/completion.
- [x] Reconstruct identical report bytes/identity from retained originals without database access.
- [ ] Extend retained diagnostics to actual charge/absorption/saturation milestones and incomplete cycles; this discharging window does not close the full S04/S14 scope.


## Confirmed shared-weather scoring source

- [x] Declare a bounded fixed-offset population in shared emission v2 using only actual committed hourly temperature and local hourly-mean wind points; preserve v1 receipts without retrospective declarations.
- [x] Add original state-byte, weather custody, lineage, clock and exact declaration validation for archived shared emissions.
- [x] Score retained original predictions against mature acquired observations through existing metric functions, preserving cohort mismatch and explicit shared-state identity without forecast inference or fake OpenHAB emissions.
- [x] Verify 18 affected checks and the final expanded refusal case; validate an actual installed v1 receipt read-only. See `docs/operations/household-state-weather-scoring.md`.
- [ ] Integrate the existing outcome owner/queue, bounded score retention and version dispatch; deploy and verify natural v2 confirmation and mature actual outcomes before consumer retirement.


## Existing outcome queue integration

- [x] Fix the prospective shared population to one deterministic minute-30 issue per hour before activation, retaining all other published points without retrospective score declarations.
- [x] Add shared queue/score tables inside the existing 256 MiB production database; reuse original observation retention, deduplicate repeated confirmations and expose pending/expired work.
- [x] Integrate the optional shared store into the existing callback/report, lending only unused legacy allowance and validating the combined total; preserve default and preview behavior.
- [x] Verify 24 combined queue/callback/custody/scoring checks under unchanged limits, including original-once scoring and zero allowance.
- [x] Verify all 45 legacy queue/full-monitor checks plus 20 subtests without changing their workload or limits.
- [ ] Verify original-version/recovery lifecycle and sustained backlog; package/select publisher and outcome-owner sources together, then verify actual v2 confirmation and mature real scores.


## Shared-weather scoring rollout selection

- [x] Stage immutable d863b83 and verify unchanged installed weather runtime/component profile, models, admissions and configuration.
- [x] Verify natural 01:40:15 private shadow parity for all nine numeric products, original custody/history and v2 emission; confirm no score targets for the unsampled minute-40 issue.
- [x] Select the existing idle publisher and outcome worker at 01:41:52, preserving all 28 prior replay roots, resource arguments, schedules and UI/weather publisher selections.
- [ ] Verify operational v2 declaration, natural existing-monitor execution, first eligible minute-30 sample and mature real outcomes; finish source reversal, backlog/retention and full-plan gates.


## Existing thermal policy authority

- [x] Verify actual enabled 70–76°F provisional thermal preferences and independent unset shared energy-reserve policy; preserve existing OpenHAB scheduling ownership.
- [x] Bind original thermal preference bytes/schema/read availability through the existing validator without inventing reserve/task/approval/expiry or granting another domain/equipment authority.
- [x] Add worker source integration and verify 34 policy/worker/advice checks, including stable identity and independent energy availability; retain actual no-write readback.
- [ ] Bind actual same-bundle thermal/scenario evaluations and migrate coordinated advice before activating this source; do not substitute generic unqualified action text for modeled scenarios.
- [x] Verify operational 01:45:15 shared-weather v2 declaration with exact original custody and the correct empty score population for an unsampled issue.


## Reuse the computed thermal baseline

- [x] Add an explicit private five-minute rollout trace from the same calculation as the unchanged original hourly thermal projection; retain default APIs.
- [x] Cache projection/trace together and rebind prepared/projection lineage after reuse; retain the trace privately in the existing pipeline.
- [x] Pass the trace through existing advice publication and validate identity/model/forcing/state bindings before baseline reuse; preserve old no-trace replay and separate alternative-schedule calculations.
- [x] Verify all 211 affected graph/model/native/pipeline/advice checks and exact original 01:50:15 native projection/hourly parity (288 trace points).
- [ ] Qualify/select native source closure and observe actual forecast/advice trace use; finish same-bundle scenario/arbitration integration without claiming unsupported action effects or complete numerical consolidation.

- [x] Verify the normal 01:52 existing outcome-owner run completed successfully at 01:53:16: actual shared subreport recovered one v2 original, refused retrospective declarations for seven v1 receipts, and stayed within the 48-attempt aggregate allowance.
- [ ] Verify fair allocation when eligible shared work arrives; legacy consumed the full allowance in this observed run, and zero shared scores are not mature scoring evidence.


## Prevent outcome scoring starvation

- [x] Reproduce the full legacy-allocation risk from actual 01:52 reporting; reserve up to eight existing attempts only when shared mature targets are due, lend unused legacy capacity and validate the aggregate.
- [x] Recover once per callback; raise bounded receipt discovery to 32 per hourly run to cover the existing maximum 24 partial/final confirmations without changing service/resource limits or original validation.
- [x] Verify 62 affected checks plus 20 subtests, including saturated legacy, due/not-due shared work, tiny/zero budgets and preview behavior.
- [x] Measure recovery of 30 real originals into an isolated queue in 12.392 seconds under the outcome owner's unchanged limits, with no observations or operational writes.
- [ ] Select an isolated outcome-only source so pending native trace/policy work is not activated; verify natural allocation, sustained backlog and mature actual scores before closing these gates.

- [x] Isolate fairness from deployed d863b83, verify only two runtime files changed and pass all 14 focused worker checks with immutable-source guards intact.
- [x] Select outcome-only f69918b at 02:02:57 UTC with verified original timer/budget and no publisher/native/UI/model/profile/replay changes.
- [ ] Observe natural due-target fair allocation and mature real shared scores; keep sustained backlog, reversal and full-plan qualification gates open.


## Prescribed scenario coupling corrections

- [x] Reproduce acceptance of missing fan demand coupling and ignored shade schedules, plus unavailable empty baseline and rejected transitive consumers.
- [x] Require explicit baseline schedules, unique IDs, bounded documents/actions and one schedule owner; follow transitive affected-model dependencies and withhold unknown joint effects while retaining baseline.
- [x] Refuse overlapping entity actions and unsupported shade-to-array coupling; verify fan demand/thermal changes, unchanged original charge context and cached PV reuse with synthetic adapters.
- [x] Verify 33 affected checks plus nine subtests; preserve original unknown-effect assertion as baseline-only evaluation rather than missing baseline.
- [ ] Integrate real selected scenario models, commissioning/override/safety/effect evidence, already-off equipment and same-bundle advice; these control-flow checks do not close S15/S16 or qualify physical effects.


## Advice constraint and critical-alarm corrections

- [x] Reproduce truthy/unknown capability acceptance, removable mandatory constraints, protected-entity bypass, stale scenario selection and optional advice surviving fresh critical SoC.
- [x] Require explicit capability states and original scenario snapshot/availability/expiry; preserve mandatory constraints independently of policy additions and cap advice by original scenario validity.
- [x] Detach selected suggestions and give fresh measured critical charge precedence without inventing task approval, reserve or equipment authority.
- [x] Verify 46 affected arbitration/advice/scenario/state/contract/policy checks under unchanged limits; retain positive selection and original-expiry behavior.
- [ ] Bind actual capability/override/safety evidence, qualified same-bundle scenarios and UI consumers; deploy/read back without treating synthetic checks as physical or full S16 qualification.


## Shared advice publication/display contract

- [x] Validate browser advisory schema, original parent snapshot/scenario/clocks, bounded suggestions/domains/reasons and typed outlook semantics while preserving Python wire identities.
- [x] Refuse malformed cached advice, invalid parent clocks and exact-boundary expiry; apply matching backend numerical/outlook checks and show actual scenario identity in details.
- [x] Preserve the original legacy advice suite; verify 47 frontend checks plus 41 backend checks/eight subtests, successful shared build and both readers against actual 02:20:15 operational state.
- [ ] Package/select the UI/backend sources independently as needed and verify actual rendered/geometry behavior; finish real scenario/advice source integration before claiming S16/S17 complete.


## Native baseline-trace rollout

- [x] Isolate signed native source 7bb9abc; pass 211 affected tests and stage the unchanged newer normal-fit model within the original 480-source bound, preserving exact configuration and 33 historical stages.
- [x] Activate through the existing guarded lifecycle at 02:33:02 UTC; preserve timers and select the same source for idle normal training without starting a fit or changing limits.
- [x] Verify natural 02:35:15 forecast and original 02:35:38 advice retain identical 288-state trace/projection identity and exact hourly trajectory; preserve original expiry and record the publication-observation race.
- [x] Verify actual 02:30:15 eligible shared-weather emission has 439 published points and 37 predeclared targets with original state/custody validation; retain both partial/final confirmations without counting them as independent targets.
- [ ] Complete same-bundle scenario/advice integration, full numerical-owner consolidation, actual mature shared scores, sustained backlog/lifecycle and source reversal gates.


## Advice-reader UI selection

- [x] Package immutable 805b89a; verify exactly two frontend changes and identical server/public configuration. Pass the actual five reader/state/store/view suites (37 checks) and shared-state-enabled build within unchanged limits.
- [x] Diagnose development compiler/browser thread exhaustion and temporary preview proxy closure; complete corrected precompiled six-page/two-tablet audit with clean exit, keeping original failed evidence and caps.
- [x] Select UI at 02:39:14 UTC and separately pass the live six-page/two-tablet audit: icons, weather details, thermal plots, Home metadata/charger label, Energy footer, no overflow/errors/mutations/retired forecast reads.
- [ ] Select backend advisory semantics with real same-bundle scenario/capability/override/safety integration; exercise actual qualified scenario selection and complete S16/S17 consumer/retirement gates.


## Distinct UTC forecast issues for advice hysteresis

- [x] Reproduce duplicate healthy-issue counting for equivalent timestamp offsets while confirming different bundle IDs already do not count as distinct original issues.
- [x] Canonicalize origin through the existing UTC clock; version bounded issue references and conservatively restart legacy opaque improvement counters without clearing severity or mutating old reports.
- [x] Verify 39 affected checks/eight subtests, distinct later issue, repeated delivery, renewed risk, conservative migration and synthetic backend/browser wire acceptance under unchanged limits.
- [ ] Integrate and select complete real scenario/advice source, preserve original runtime replay, and observe natural policy/issue progression before completing S16.

## Retained baseline scenario and coordinated thermal comparison

- [x] Implement the baseline adapter over actual selected hallway/model-state products with original identities, full remaining native-grid coverage, same snapshot and original expiry; no acquisition, inference or action effect.
- [x] Connect the common coordinator's existing thermal opt-in to forecast comfort crossings independently of energy approval, preserving critical-charge precedence and approved shared-comfort priority/expiry.
- [x] Pass 81 affected checks plus eight subtests in 10.87 seconds under unchanged backend limits, including inactive shared policy, no-reserve/no-green, unsupported scope, changed bytes and head/tail gaps.
- [x] Verify actual retained 02:50:15 bundle/preference bytes, exact numerical equality, independent original-policy/comparison/shadow replay and strict browser acceptance without operational writes.
- [x] Pass the isolated six-page/two-tablet rendered shadow with exact Home text and limitations, original bundle/weather IDs, icons/charts and no errors/overflow/mutations/retired forecast reads; inspect the 1280-pixel screenshot.
- [ ] Bind continuous original policy/comparison custody to the existing bounded operational archive, qualify/select sources and observe natural coordinated advice before claiming deployment.
- [ ] Finish real coupled nonbaseline adapters, capability/override/safety/effect evidence and complete S15/S16 scenario/policy integration. The empty-action baseline does not satisfy those separate requirements.

- [x] Observe normal 02:52:16–02:53:21 outcome run on selected fairness source: success, 32 originals inspected, 16 recovered/16 undeclared legacy, 37 shared targets pending, no mature shared scores, and all 48 attempts available to legacy because no shared target was due.
- [ ] Observe natural due-target reservation, actual mature shared scoring, sustained backlog/lifecycle and source reversal; this not-yet-due run does not prove those gates.

## Original policy/advice custody

- [x] Capture exact bounded shared/thermal policy bytes and read guards; replay their effective policy without current-file reads, preserving invalid/unavailable/absent distinctions and original authority.
- [x] Bind state/advisory/bundle/input identities, original predecessor/scenario/capability context and source hashes in a private unissued capsule; require exact runtime/report replay.
- [x] Retain originals before the pointer and separate actual readback confirmation; share existing quota/lock/disk admission and hard-link recovery, with no new service/database or raised limit.
- [x] Preserve no-advice worker paths and report post-publication confirmation failures truthfully; verify source mutation, quota/runtime refusal, interrupted writes and confirmation recovery without rewriting originals.
- [x] Qualify a private transaction over actual 03:10:15 inputs: exact numerical/advice replay, 23 objects / 2,630,485 bytes, 3,865 advice bytes, 1.513 seconds under unchanged limits; no operational publication or inference.
- [ ] Qualify complete immutable source/profile and original-version dispatch, implement/prove storage-aware rollback, select sources and observe natural coordinated advice/custody before claiming deployment.
- [ ] Complete dependency-aware lifecycle, real coupled alternatives, mature scores and every remaining S00–S22/Q01–Q34 gate.
- [x] Final custody/publication/worker/advice/monitoring run: 105 checks plus eight subtests in 11.37 seconds under unchanged limits; strict OpenSpec and whitespace validation pass.

## Storage-aware baseline-advice reversal

- [x] Add an explicit default-off worker flag; retain its exact selection in capsule v2 and preserve the existing policy/critical-alarm gates.
- [x] Verify on/off/on publication over one archive preserves every original byte, numerical product, expiry and quota accounting; pass 108 affected checks/eight subtests under unchanged limits.
- [x] Reopen the original v1 qualification through frozen b7d3710 source without renewing its original expiry or substituting current code.
- [ ] Qualify cross-source writer handoff and the complete immutable publisher/profile package, then select guarded sources and observe natural advice/custody.

## Qualified baseline-advice rollout and natural outcomes

- [x] Freeze bba96d6 and rebind only the reviewed component runtime pin; verify the selected fit/configuration/authorization/weather runtime and byte-identical component numerical functions remain unchanged.
- [x] Complete four full private workers over natural 03:35/03:40/03:45/03:50 issues: forward/on, frozen source rollback, forward/off, forward/on; exact nine-product parity with each contemporaneous operational reference, original weather/advice custody and confirmations under unchanged limits.
- [x] Preserve completed stages when the first bounded collector terminates while waiting; resume only unfinished stages, with no worker repetition, cadence change or raised bound.
- [x] Prepare immutable storage-aware fallback/profile and preserve all 29 prior replay roots; 31 configured roots remain below the existing 32 bound.
- [x] Select observational source at 03:57:08 through idle-owner/path/lock guards; verify natural 04:00 custody, exact replay, actual configured source dispatch and matching served API without manually starting/restarting a forecast service.
- [x] Enable only the baseline flag at 04:06:57 under existing preferences; verify natural 04:10 forecast-based hallway warning and original v2 context/confirmation, with energy approval still false and no equipment/model/resource/timer changes.
- [x] Pass live six-page/two-tablet audit with exact suggestion/details, icons/charts, metadata/charger/footer behavior, no overflow/errors/retired forecast reads/mutations; inspect actual 1280-pixel details screenshot.
- [x] Verify continued natural publication/custody/weather confirmation and aggregate archive health in the existing owner's 04:26 result, without claiming dependency-aware lifecycle complete.
- [x] Retain the first real shared temperature score and exact original replay: matched cohort, raw/local errors 1.362622/2.538563°C, no physical calibration/skill/promotion claim. Natural allocation was 40 legacy + one shared under the existing 48-attempt cap.
- [ ] Fix nested aggregate checksum/availability semantics and sustainable unknown-receipt recovery; verify continued backlog/retention/resource behavior without rewriting originals or raising limits.
- [ ] Complete real coupled action adapters, required evidence/experiments, OpenHAB consumer migration/retirement and all remaining full-plan requirements before completion.

## Combined weather performance report identity repair

- [x] Recompute the nested production report identity after adding shared-weather fields in both preview and applied paths; retain assessment/freshness clocks and add a separate applied completion clock.
- [x] Verify all 16 monitor-worker checks, including aggregate identity against the complete body, unchanged original assessment clock, and no unexpected acquisition.
- [ ] Isolate/qualify the outcome-only release and observe natural reporting before claiming deployment; receipt discovery and remaining lifecycle/full-plan requirements remain open.

## Unknown shared-weather receipt recovery

- [x] Select unknown receipts before spending the existing 32-validation allowance; fill the allowance across cursor wrap and retain retryability for invalid originals.
- [x] Remember validated undeclared legacy receipts in the existing emission index without retroactively adding score targets; bound known-record lookups to the existing bounded archive rather than loading the entire historical database index.
- [x] Pass 22 combined queue/monitor checks before the bounded-lookup refinement; independently rerun queue checks after refinement.
- [ ] Qualify outcome-only packaging, real archive/database replay, unchanged score scope, resource bounds and natural runtime before deployment acceptance.

- [x] Run private production-index snapshot qualification under unchanged 256–512 MiB/24-task/120-second admission; recovery executes without production writes or observation acquisition.
- [x] Detect main-integration replay mismatch before activation: scoring manifest includes weather_originals.py, which differs from selected f69918b. Private snapshot has 82 indexed receipts and preserves its one existing shared score.
- [ ] Build outcome-only authority from selected f69918b plus the two reviewed worker changes; rerun exact score/scope and resource qualification. Do not deploy the integration tree or reinterpret the failed identity assertion as success.

## Isolated outcome recovery rollout

- [x] Isolate the queue/monitor changes on selected f69918b and pass 22 checks under unchanged outcome-owner resource limits.
- [x] Qualify two private production-snapshot recovery passes: 64 unknown receipts, 44 declared/20 undeclared, zero invalid, 27.94 seconds; original stored score and exact original-score replay/scope preserved, no observation requests or operational database writes.
- [x] Sign outcome source bfd59b95dd2bd21cd4a9db25fd91f056217d9765 and select immutable outcome-only release at 04:43:27 UTC using stopped timer, idle MainPID and original monitor lock. Restore original timer; preserve scoring sources, model/profile selections and existing resource/cadence arguments.
- [ ] Verify next natural outcome run's aggregate identity, completion clocks, recovery and immutable scoring continuity; source selection is not natural-run proof.

## Malformed shared policy refusal

- [x] Confirm malformed comfort scalar/array and non-string approval references can escape the worker's declared ValueError fallback as TypeError.
- [x] Validate these field types explicitly before dictionary/regex operations; preserve valid policy identities and original replay behavior.
- [x] Pass 45 policy/custody/worker checks plus 12 malformed-input subtests under unchanged backend admission; whitespace check passes.
- [ ] Include the repair in the next qualified publisher release with original-version dispatch preserved. Current selected publisher remains bba96d6; do not modify its immutable source in place.

## Installed rule consumer refinement

- [x] Retain a fresh bounded read-only snapshot of all 44 installed rules with exact original hash and acquisition clock; no commands or persistence writes.
- [x] Extract 129 configured/literal/local-constant reference candidates and 35 dynamic getItem calls, explicitly preserving lexical-method limitations and non-comparability with earlier broader callsite totals.
- [x] Review actual runtime estimator receiver writes, source receipt/elevation/persistence reads and zero time-to-full sentinel; identify current Home/Energy diagnostic consumers in the compatibility inventory.
- [ ] Resolve remaining helpers/aliases/imported scripts and all Item/artifact consumers before producer retirement. This scoped review does not complete S00/S19/S21.

## Versioned OpenHAB same-state advice projection

- [x] Preserve the original v1 projection and add explicit v2 dispatch carrying original state/bundle/product/advisory identities, original publication/expiry clocks, detached as-issued advice and a deterministic projection identity.
- [x] Include the initial SoC when computing the v2 horizon minimum; later recovery cannot erase an initially low state. Expired advice is withheld independently and its original identity/expiry remain available.
- [x] Verify 24 projection/state/advice checks, including initial 9% minimum, exact same-bundle report copy, no model evaluation, expiry, immutable input, unchanged v1 and invalid-version refusal; whitespace check passes.
- [ ] Qualify a bounded existing Item/JSON publication path and migrate identified consumers before claiming S19 deployment or retiring producers. This read-only library grants no Item-write or equipment authority.

## Fixed observational projection delivery

- [x] Implement delivery from the committed state only to fixed `Household_State_Projection_JSON`, using owner-supplied state-update/readback callbacks without arbitrary Item selection or command transport.
- [x] Require exact readback and distinguish superseded/expired-after-delivery from confirmed; transport uncertainty propagates rather than manufacturing confirmation.
- [x] Pass 19 projection/delivery checks, including pointer handoff, transport failure, readback mismatch and expiry during delivery; whitespace check passes.
- [x] Read OpenHAB at 04:48:42 UTC: the proposed projection Item returns 404 and is not currently installed. Retain this evidence privately; no Item or equipment mutation performed.
- [ ] Add reviewed app-owned observational Item configuration and qualify the existing owner's bounded transport/install path; then migrate identified consumers and observe natural publication. Helper implementation alone does not complete S19.

## Projection Item and bounded transport

- [x] Prepare one file-owned String Item with autoupdate disabled, no channel binding and observational ownership assigned to the existing shared-state publisher.
- [x] Reuse existing bounded loopback transport primitives; preflight file ownership/type/tag and channel absence, limit state size to 16 KiB and expose only the fixed Item state update/readback path.
- [x] Pass 24 transport/delivery/projection checks, including preflight refusal, arbitrary Item refusal, channel refusal, size bounds, exact endpoint method and source-state continuity.
- [ ] Install/verify Item parser/provider and connect the existing publisher under unchanged budgets; verify natural publication and migrate consumers before S19 completion.

- [x] Install only the new absent observational Item at 04:50:19 UTC, preserving all existing Items/state. Correct installation umask from 0600 to standard 0644 after OpenHAB reports unreadable CREATE; retain exact source bytes and fix installer mode handling.
- [x] Verify actual parsed file-owned String/tag and no channel link at 04:50:52 UTC through the new transport's two-request/ten-second read-only preflight. No Item state update or publisher connection yet.
- [ ] Wire projection transport to the existing publisher under explicit opt-in, qualify source/profile/original replay and natural publication; preserve all current limits and remaining consumer migrations.

## Existing publisher projection wiring

- [x] Add explicit default-off `--shared-openhab-projection` selection to the existing component/shared-state owner; require the common state store and preserve preview/default behavior.
- [x] Deliver only after final committed shared-state publication using existing OpenHAB identity, four requests/ten seconds, original owner guard and unchanged overall worker deadline.
- [x] Report projection timeout/refusal separately as FAILED_AFTER_STATE_PUBLICATION without relabeling confirmed component/state publication; no separate daemon or device-command endpoint.
- [x] Pass 53 worker/transport/delivery/projection checks under unchanged 256–768 MiB/24-task/90-second admission; verify disabled, successful, uncertain transport and explicit common-owner gating.
- [ ] Qualify immutable publisher/profile packaging, original replay dispatch and real delivery within deadline, then select/observe natural same-state publication before completing S19 migration.

## Natural outcome verification and outer summary repair

- [x] Observe the same naturally started PID 3552961 through authoritative terminal success, 04:52:06–04:53:14 UTC; no retrigger or resource change.
- [x] Inspect actual report: recovery inspected 32 unknown originals, recovered 27 declared/five legacy, zero invalid; 37 total observation attempts, three shared, four total shared scores, unchanged original shared scope. Outer report identity passes.
- [x] Detect nested identity still invalid because the outer monitor truncates the aggregate and drops completion time; retain exact failing report in the private outcome rollout evidence, without rewriting it or claiming successful report acceptance.
- [x] Fix outer compaction to preserve completion and source aggregate identity while sealing the compact summary's own identity; pass 37 checks plus 20 subtests under unchanged outcome limits on isolated source 8c1e5ff.
- [ ] Select/observe the outer-summary fix; complete remaining scoring, lifecycle, consumer migration and full-plan gates separately.

## Projection package and actual observational qualification

- [x] Package immutable e98b5e0; verify only component-worker runtime pin changes, selected fitted model/configuration and weather runtime unchanged.
- [x] Pass 89 packaged-source checks plus 12 subtests under unchanged backend admission, including policy, custody, publication, cycle, projection transport/delivery and worker integration.
- [x] Qualify one actual committed-state projection under the existing writer lock at 04:56:18 UTC: exact fixed-Item readback in 3.148 seconds, no numerical inference/source selection/equipment commands.
- [x] Prepare two-stage publisher selection preserving all prior 31 replay roots, adding one within unchanged bound 32, retaining baseline advice and initial projection-off behavior.
- [x] Select isolated outer compact-report fix at 04:55:20 UTC with existing owner idle/locked and timer/limits preserved; natural-report acceptance remains pending.
- [ ] Complete the running fresh-issue private worker qualification, numerical parity/original-custody checks, guarded publisher selection and natural off/on delivery verification before claiming continuous deployment.

- [x] Complete private immutable publisher worker on original 05:00:15 issue in 40.581 seconds under unchanged limits. Verify all nine numerical products exactly match the contemporaneous operational state; original advice replay/confirmation and weather original custody/confirmations pass.
- [x] Select immutable publisher e98b5e0 at 05:01:55 UTC through idle-owner/path/lock guards, preserving baseline advice and keeping projection delivery off. Preserve every prior replay root; configured count is 32 under unchanged bound. No service start/restart, fit/model promotion, equipment command or timer/resource change.
- [ ] Verify the next natural selected-source cycle and original-version dispatch before enabling projection delivery; then verify actual natural Item/state identity and migrate identified consumers.

- [x] Resolve every Item-access helper/receiver in captured `hex_bms_ttd_smooth`: ten read identities, three postUpdate outputs, no command or shared weather forecast input. Record exact installed source hash and retain it as an explicitly distinct current/load diagnostic, not a redundant shared forecast producer. This closes that rule's two unresolved getItem helper sites only; other installed rules remain pending.

## Natural continuous projection acceptance

- [x] Verify selected-source natural 05:05:15 projection-off issue: nine products, exact original advice/policy replay and confirmation, configured original-source dispatch and served API identity; service terminal success 05:06:11 UTC.
- [x] Enable only --shared-openhab-projection at 05:06:26 UTC through idle-owner/path/lock guards; no manual service start/restart, resource/model/timer/registry change.
- [x] Verify natural 05:10:15 enabled issue and terminal success 05:11:15 UTC: actual fixed OpenHAB Item exactly replays from committed state, same state/bundle/advisory IDs as served API, original confirmed advice and original expiry retained.
- [x] Refresh required mutable owner/status/report/reversal deliverables using actual effective units and verified proof, preserving original reports and all remaining full-plan statuses.
- [ ] Complete consumer migration, full inventory and producer retirement; verify next natural corrected outcome summary and all remaining S00–S22/Q01–Q34 requirements. Continuous projection acceptance is scoped evidence, not full-plan completion.

## Parsed installed-rule dependency candidates

- [x] Parse captured JavaScript rules without execution using available Acorn 8.17.0; retain source/extractor identities and bounded helper/object/array/callback candidate propagation.
- [x] Record 70 AST getItem calls: 67 argument candidates resolved in the supported subset, three SouthOutlet calls dynamic, two modules requiring DSL/scope review. Preserve assignment/import/reflective/event-analysis limitations explicitly.
- [x] Crosscheck runtime diagnostic extraction against its complete manual review: exact agreement on all ten Item read identities; publish only redacted inventory metadata.
- [ ] Finish manual dynamic-owner/module and non-getItem operation review plus file-rule/script/widget/API/producer consumers before S00/S19/S21 acceptance. Candidate resolution does not close these requirements.

- [x] Manually resolve the three remaining SouthOutlet getItem arguments against its captured installed source and exact hash: fixed CFG/helper pump list, two explicit beginCycle callers and captured timer pump. External request content does not choose arbitrary actuator Items.
- [x] Classify SouthOutlet as a retained protected control owner using existing observation/safety gates, not a redundant forecast producer or a target for replacing physical gates with advice. Preserve physical-feedback uncertainty and make no equipment change.
- [ ] Finish DSL/nested-scope modules and remaining operation/import/consumer coverage before inventory or retirement completion.

- [x] Review the complete captured native DSL enum mapper: one native code read, 21 distinct status labels, one ChargerStatus postUpdate, no command. Preserve the energy context's explicit nine-code support limit and original unsupported raw evidence.
- [x] Refine private parser function-scope identities; include NightLoad source without execution. Record 85 getItem calls, 78 supported-subset candidate resolutions and seven residual calls, all now covered by scoped SouthOutlet/NightLoad argument reviews.
- [x] Review NightLoad own-key device validation, fixed override matrices and helper/provider lookups; retain the protected owner and existing authority without changing a rule or sending a command.
- [ ] Complete remaining operation/mutation/import and file-script/widget/API/producer consumer inventory, then migrate actual forecast consumers and qualify retirement. These source reviews do not complete the full inventory.

## Installed file and MainUI consumer coverage

- [x] Capture 30 installed file entries and 27 text originals/98,578 bytes under existing bounds; retain protected sources privately via read-only administrative access, without permission/runtime changes. Record oversized utility exclusion explicitly rather than raising bounds.
- [x] Classify eleven application-JavaScript files, crossmatch ten registration IDs, and preserve loaded-byte uncertainty. Retain planter-fan control and shade-policy/provider boundaries without inferring physical commissioning.
- [x] Capture three current UI JSONDB sources/16 configured components; identify three legacy forecast/runtime pages and one runtime widget as additional compatibility consumers. Preserve configured versus selected/rendered distinctions.
- [ ] Verify MainUI selection/rendered use and referenced Item freshness/semantics; migrate or explicitly qualify compatibility before retirement. Complete remaining imports, dynamic expressions, API/artifact and producer coverage.

## Legacy MainUI completion semantics

- [x] Confirm identified legacy Items and MainUI page/widget through twelve bounded live API reads; retain original definitions and responses privately.
- [x] Reproduce false Full/green presentation at reported SoC >=99% with ambiguous zero time-to-full in Solar page and battery widget.
- [x] Implement a bounded pure transformation for only those two consumers: preserve positive estimates, replace sentinel fallback with Completion unknown and neutralize the completion color cue. Preserve Item bindings, analyzer/control actions and all other component fields.
- [x] Pass transformation regressions and 70 synthetic expression cases against captured live definitions; verify exactly two presentation-field changes per consumer.
- [ ] Publish through fixed UI-component endpoints with exact-source guards and original backups; verify actual readback/rendering. This repairs completion semantics, not forecast migration or full S19 acceptance.

- [x] Publish only the two qualified completion display fixes through fixed component endpoints after exact-source comparison; confirm full API readback at 05:27:49/05:27:52 UTC. Preserve original definitions, Item bindings/actions and all rule/service/equipment state.
- [x] Verify and visually inspect live Solar rendering at 1280×720 with real loaded telemetry, Completion unknown, no standalone false Full or page errors. Distinguish blocked-subscription diagnostic from the accepted read-only subscription pass. Widget readback/expression checks pass; rendered widget selection remains unproven.
- [ ] Migrate the identified legacy forecast/thermal/weather values to same-state projections or establish explicit compatibility status; this completion-label fix does not satisfy full consumer migration.

## Validated projection consumption

- [x] Implement a bounded v2 use-time reader preserving the as-issued body while independently withholding expired forecast/storage/advice availability. Validate source/content identities, advice binding, original clocks and no-actuation flags without acquisition or inference.
- [x] Pass sixteen reader/projection checks, including unavailable-not-zero, expiry without a source update, independent advice expiry, future data and independently resealed mixed/renewed advice.
- [x] Validate actual published Item through existing ownership/channel/state transport in three read-only requests at 05:36:51 UTC; preserve original expiry and all live state.
- [x] Check official MainUI expression support and bounded names/types for 467 installed Items. Preserve stalled-input automatic expiry as a separate UI acceptance gate; simple JSON/date expressions alone do not prove it.
- [ ] Complete expiry-safe MainUI preview/migration and actual algorithm consumer wiring before S19 acceptance; the standalone validated reader is not a deployment or full migration claim.

## MainUI held-state expiry and shared frontend reuse

- [x] Complete a private collection-response preview after diagnosing the individual-endpoint mismatch; render a synthetic fresh deadline, stop browser updates, and verify it still displays fresh after expiry. Retain exact negative-case evidence without production mutation.
- [x] Add explicit read-only shared-summary route using existing verified state selectors/store/client clock; expose same-bundle PV/storage/thermal/advice with original issue/expiry and no legacy fallback or controls.
- [x] Preserve the normal App bytes exactly in OperationalApp and separate mode lifecycles; embedded startup owns one shared store and boots no telemetry/alert/control transport. Keep normal six-page navigation unchanged.
- [x] Pass 21 view/route/startup/component checks under existing frontend limits, including held-input expiry without another source update, cleanup and mode transitions; production build passes in 2.90 seconds. Strict OpenSpec and whitespace checks pass.
- [x] Isolate/package the UI change, qualify browser rendering/offline expiry and all normal pages, select it, then embed/migrate identified MainUI consumers. Do not claim completed migration from source/component tests alone.

## Isolated summary UI rollout and natural outcome acceptance

- [x] Isolate UI-only summary changes on selected 805b89a; pass 21 isolated checks and immutable build, preserve normal application/config bytes and retain source/build identities.
- [x] Pass private and live all-six-page/two-tablet audits and summary at 1280/650/380, with requested wording/icons/metadata/plots preserved and no overflow/errors/mutations/legacy forecast reads. Inspect screenshots.
- [x] Prove browser held-response expiry: preserve original state ID, advance existing client clock and withhold all values/advice; summary requests only the existing shared-state GET through one store owner.
- [x] Select immutable UI edf582e at 05:53:34 UTC through existing service lifecycle, preserve proxy/config/limits and exact reversal, then independently pass live checks. MainUI embedding remains separate.
- [x] Observe natural outcome run PID 3582835 terminal success 05:52:21–05:53:29 UTC; both compact and outer report identities validate and assessment/completion clocks are separate. Retain literal original-score byte equality.
- [x] Record 45 total/five shared attempts, three new/seven total shared scores, 32 unknown receipts recovered/validated, unchanged scope and limits; no skill/promotion/sustainable-backlog claim.
- [ ] Embed/migrate identified MainUI consumers; finish complete inventory/algorithm migration, real coupled scenarios, learning/retention/retirement and every remaining full-plan gate.

## MainUI Solar forecast migration preparation

- [x] Implement a bounded fixed-page transformation replacing only the legacy PV/trough forecast columns and their error metrics with one shared summary frame; preserve all measured diagnostics, actions and other component content.
- [x] Verify builder rejection/layout preservation and fixed same-host wrapper URL behavior; privately compare the full prepared live component against the original minus only the two forecast columns plus one frame row.
- [x] Detect obsolete sitemap origin by bounded failed reachability check; retain it as diagnostic only. Use a fixed local wrapper following the reached OpenHAB host, clearing credentials/query and selecting only the existing UI port/summary route.
- [x] Diagnose synthetic frame preview failure as ERR_BLOCKED_BY_LOCAL_NETWORK_ACCESS_CHECKS from the fulfilled wrapper response. Preserve actual failure evidence; do not weaken browser policy or publish the consumer on that basis.
- [x] Install/review the additive static wrapper, qualify the real response in private MainUI preview, guard fixed Solar publication/readback against concurrent edits, and verify actual tablet rendering. Retain originals and distinguish rasterization harness artifacts from production behavior.
- [ ] Migrate the remaining Earthship/weather MainUI consumers and finish complete inventory, algorithm migration and full-plan gates; Solar publication alone does not complete S19.

## Earthship MainUI competing-advice migration

- [x] Capture both remaining page definitions through bounded read-only API requests; preserve original bytes/hashes.
- [x] Prepare fixed Earthship transformation removing the independent legacy thermal advisory, adding the selected shared summary and replacing reactive vent instructions with a measured temperature difference. Preserve all other content and control authority exactly.
- [x] Pass immutable-input/layout/control refusal and signed/zero/decimal/missing/malformed/unit expression cases. Pass private real-MainUI preview at both tablet sizes, exact served bundle and no legacy advisory subscriptions; inspect screenshot.
- [x] Guard publication against concurrent edits, verify complete readback, and qualify actual live Earthship tablet rendering at both sizes with measured difference and same served bundle; no legacy advice subscriptions or mutations.
- [x] Reuse validated selectSharedWeather in an expiry-safe read-only weather view, preserving Today/Tomorrow/outlook capabilities before guarded Weather page migration. Continue remaining full-plan gates.
## Read-only same-bundle Weather embedding

- [x] Add explicit shared-weather route reusing only the validated shared weather selector, original identity/clocks and existing state store/client clock. Preserve ordinary navigation and application source.
- [x] Display available daily high/low, partial-day scope, precipitation amount/probability and hourly temperature/rain/wind. Explicitly withhold unsupported probability/UV instead of substituting old Items or zero.
- [x] Pass 31 affected weather/summary/router/startup tests plus rendered held-state weather expiry test. Preserve exact state identity while removing expired cards; no acquisition/control transports.
- [x] Package/build immutable UI 743809c; qualify all normal pages and both read-only routes privately/live, including held-state identity/expiry and visual inspection. Select through existing lifecycle preserving configuration/resources and exact reversal.
- [x] Source-test fixed Weather forecast-block transformation and same-host wrapper; preserve measured/control blocks and refuse unknown/mixed layouts.
- [x] Install exact additive wrapper, privately qualify embedded Weather preview, guard full page publication/readback and verify actual tablet rendering with ten dates and identical weather/bundle IDs.
- [ ] Complete remaining consumer/algorithm inventory and migration, producer retirement and all remaining full-plan gates; three MainUI page migrations do not close S19/S21.

## Whole-operation and imported-boundary inventory

- [x] Index all call/new and assignment/update sites across retained 28 rule modules and eleven application JS files without source execution; pin input/extractor/output identities and retain unparsed DSL explicitly.
- [x] Review literal openhab/Java imports, NightLoad own-key reflection, Astro timezone service and prepared shade file boundary. Retain persistence diagnostics separately from forecast producers.
- [x] Resolve both watchdog Exec sites to fixed notification chain and six protection Items; retain independent alerts, private environment boundary and oversized binary exclusion. Invoke no notification or control.
- [ ] Complete assignment-sensitive receiver/argument flow, runtime import, API/artifact/system-service inventory and loaded-byte confirmation before producer retirement/full S00/S19/S21 acceptance.

## Calibrated scoring inventory memory repair

- [x] Capture 40 actual matching service definitions/selections privately; detect recurring calibrated-score worker memory-limit failures and preserve the original error receipt. Current numerical producer is already first in the retained registry.
- [x] Replace full-receipt inventory retention with compact identity/sampling descriptors and streaming confirmed receipts. Reopen required originals with exact identity checks; preserve confirmation, origin ordering, sampling cohorts and all existing bounds/guards.
- [x] Pass 52 confirmation/scoring/runtime/regression checks under existing backend limits, including bounded live payload retention and changed-original refusal.
- [x] Verify actual 419-origin retained inventory at 100,204 KiB peak RSS and original replay under existing 768 MiB cap; isolate source 2190989 on exact selected scorer, qualify full private report publication and select while idle/locked. Preserve prior scores/replay roots, models, clocks, limits and exact reversal; retain corrected private setup failures.
- [x] Observe natural repaired scorer run 06:40:52–06:41:10 UTC terminal success; verify actual report identity, all 1,666 original immutable outcome byte digests, selected root and unchanged registry. No horizon due in that run; no new-score/skill claim.
- [ ] Complete sustained memory/resource and matured-score verification, full dependency inventory/producer retirement and remaining full-plan gates.

## Daily PV dependency and retirement gates

- [x] Verify actual selected daily publisher/scorer/UI roots, retain thirteen source files and the original ten-day view with original expiry; distinguish source, scheduled consumer and browser-read evidence.
- [x] Resolve the explicit UI daylight source/horizon override; retain its actual bytes and classify the read-only geometry-cache dependency separately from PV inference.
- [x] Update retirement registry with confirmed daily scoring, geometry API, configured HTTP/performance and conditional UI consumers. Preserve source/history/model identity and distinct extended/calendar coverage gates; retire no owner prematurely.
- [ ] Implement and qualify same-bundle extended/calendar PV and daily scorer handoff, explicit retained geometry ownership, external HTTP/dynamic/artifact inventory and reversal before disabling independent daily inference. Full S00/S18/S19/S21 remain open.

## Selected PV calendar projection

- [x] Add pure bounded ten-date view of committed selected array DC interval energy with original state/bundle/product/scenario/horizon/expiry and explicit native-step distribution.
- [x] Preserve remaining/full-day scope, clipped native energy and separate covered-only energy; withhold daily totals without full coverage. Withdraw all numeric coverage on expiry or applicability loss without rebasing clocks.
- [x] Pass 31 affected checks plus four semantic-refusal cases; verify actual 06:45:15 state conserves 3.328031657725502 kWh and correctly withholds a whole remaining-day result on the 25-hour Denver day. Publish no operational projection or forecast.
- [ ] Integrate the identified operational calendar reader and qualified extended intervals, confirmed daily publication/scoring handoff and geometry ownership before daily producer retirement/full S18/S19/S21 acceptance.

## Existing daily API shared-state reader migration

- [x] Project the existing daily-PV endpoint from committed selected intervals in shared mode, preserving legacy fixed-cache behavior in explicit rollback mode. Fail closed on unavailable/expired/corrupt shared state without independent daily fallback.
- [x] Add bounded v5 reader with state/current snapshot/original forecast input snapshot/bundle/scenario/product lineage, original issue/expiry/horizon and explicit partial coverage. Preserve existing parser versions and distinguish selected-interval tooltip semantics.
- [x] Pass 32 affected new/legacy daily/API/root-reader checks plus exact 23-/25-hour midnight case; all ten dates agree with backend projection on retained actual original state without reissuing clocks.
- [x] Isolate/package source a5c1a53 on selected 743809c, build after normal reservation owners terminate, privately qualify actual daily middleware/ordinary pages, select at 07:03:10 UTC and verify independent live behavior/expiry/lineage. Preserve exact reversal and limits.
- [ ] Complete independent daily scorer/geometry migration, external client inventory and retirement gates. Verify native post-training forecast continuity separately; first new-stage natural forecast failed.

## Dependency-aware retention planning

- [x] Implement bounded pure graph planner preserving current/rollback/score/fit/experiment/explanation/pending-outcome/feature-store roots and their transitive original inputs, including unknown or unexpired lifecycles.
- [x] Refuse missing dependencies, unresolved consumer roots, malformed/duplicate objects and invalid byte accounting; distinguish exact-expiry unreferenced candidates from protected objects. Pass fifteen focused checks without file access or deletion.
- [ ] Bind complete live root/object inventories, race-safe original identities, ownership and collection execution/recovery before operational retention qualification. Planner source is not permission to remove archives or proof of a sustainable lifecycle.

## Native DST persisted-receipt query correction

- [x] Trace repeated natural post-training failures to exact persisted-publication validation; confirm original numeric rows exist and match retained outputs. Reproduce narrow-vs-broad REST and offset-free-vs-explicit-UTC SQL fold behavior without modifying data/clocks.
- [x] Implement fixed two-Item UTC receipt adapter in the existing cycle backend, preserving all 81 protected and 19 native fitted-runtime source bytes, model/fit/config identities, two-minute window, 32-row/byte/request/deadline limits and native retry count.
- [x] Pass 87 affected tests with complete relocated-source fixtures and production guards enabled; retain initial fixture failures. Verify exact original first-fold row through existing restricted reader; grant only SELECT(time,value) on two publication tables, no writes or new credentials. Do not fabricate historical delivery receipts.
- [x] Isolate/stage source c4636ad and qualify guarded source-only handoff preserving selected fitted model/config/verification and all historical stages. Verify natural 07:40:15 first-fold delivery, both actual persisted thermal receipts, nine-product shared state/HTTP/daily API identity, and successful native/component/scoring execution.
- [ ] Verify second-fold and sustained native continuity, matured scoring and remaining full-plan gates; one recovered run does not establish long-term acceptance.
- [x] Verify actual natural 08:00:15 second-fold delivery, both exact persisted receipts and nine-product state/HTTP/daily reader, plus successful native/component/scorer terminal runs. Both folds are verified; sustained/matured qualification remains open.

## Original selected-PV scorer handoff

- [x] Add source-only original-state input adapter for the existing daily scorer, preserving publication-before-outcome, original applicability/expiry, selected calendar/interval/model/parent identities and a separate score population without inventing a raw-model baseline.
- [x] Verify exact clipped native energy at actual second-15 issue offsets, both repeated UTC hours, gaps/coarse-step/domain/future-publication refusals and unchanged originals: 21 handoff/calendar checks plus three retained actual-state hour projections. These are inputs, not measured scores.
- [x] Bind fixed retained state and existing full-root readback emission without a new publisher; reject absent, late, expired, unissued, mismatched or changed custody. Pass 28 checks and validate actual 07:41:10 original confirmation for the future 08:00 hour. This scopes eligible originals; it does not establish an outcome score or operational selection.
- [ ] Bind actual committed publication custody and as-issued sampling in the existing scorer, preserve distinct legacy/new performance populations, qualify original observation/replay and normal deployed scoring before retirement. Resolve geometry and extended daily ownership as separate required dependencies.

## Selected-state daily scorer integration

- [x] Implement prospective, outcome-independent latest-confirmed fresh-root selection in the existing scorer, with fixed future handoff hour, no historical backfill/legacy overwrite, distinct selected index and original inputs/power/source replay.
- [x] Preserve legacy performance cohorts while adding v5 selected scores/v3 public performance with explicit unavailable raw-model baseline; add matching bounded frontend reader and table wording. Initial 49 backend and 12 frontend checks passed; final isolated/runtime qualification remains required.
- [ ] Isolate/package on actual selected scorer/UI authorities, qualify genuine original replay/private worker/report/API/consumer behavior under unchanged limits, select with exact reversal and verify normal prospective operation. Do not retire the daily producer until geometry, extended products and remaining consumer gates are resolved.
- [x] Isolate on installed db8ab17 plus the exact installed component-scoring repair; preserve every other old runtime source and change only two existing scorer modules. Pass 54 cold backend checks and genuine private power/original replay under installed bounds; retain 580 original immutable file hashes and unchanged registry.
- [x] Restore every original UI component test before final 17-check qualification; package/build/select UI 37f7122 at 08:19:48 UTC. Verify six ordinary pages/two tablets, both embedded views/held expiry and actual API lineage live. Retain the failed first harness comparison and strict delivered-response repeat.
- [x] Select final scorer 57c7b88 at 08:27:35 UTC under the existing idle worker lock, preserving the original 09:00 UTC prospective declaration, resources, models, timer cadence and original scores. Refuse literal original-byte changes even when JSON values are unchanged.
- [x] Reproduce installed local-calendar repeated-hour skip from the actual last trigger; pass a real systemd fall/spring calendar test. Select additive UTC timer override at 08:31:28 UTC, preserving phase/jitter/persistence/base bytes/last trigger and service execution/resources. Verify next scheduled 08:55:12 UTC without manually starting the service.
- [ ] Verify the next natural pre-boundary legacy run and first selected outcome run (09:00–10:00 hour, normal 10:55 opportunity), original replay/performance/API and eligible-observation coverage. Complete publication custody, geometry/extended products, paired rollback and remaining full-plan gates before retirement.

## Native calendar geometry ownership

- [x] Extend the existing native geometry preparer with bounded optional ten-date cache preparation, preserving the issue geometry's priority, fitted/runtime/config bytes and original limits. Reuse verified original daily packets; bound cold preparation and archive growth.
- [x] Add a read-only selected-native calendar-cache reader with original model/source/deployment/configuration/packet custody, exact local-day/DST coverage and no native acquisition, inference or mutable pointer substitution.
- [ ] Qualify cold/warm/adopted/failure/deadline paths and actual originals, stage/select through the native source-only lifecycle, migrate the HTTP geometry consumer and verify natural cache ownership before removing the daily writer dependency.

## Native scoring receipt UTC continuity

- [x] Trace the independent operational scorer's first-fold receipt refusal; preserve original receipt windows and route to the already qualified bounded UTC adapter with exact operational source pins.
- [x] Pass all 76 affected checks with original guards; prove both real old REST refusals and exact UTC receipts under the original shared lock.
- [x] Stage/select source 995ae53 through the guarded source-only lifecycle at 09:18:12 UTC, preserving model/runtime/config, 480-source bound, 36 historical stages, permissions, limits and timers; carry the repair into normal retraining source.
- [x] Verify natural 09:21 matured original 07:40:15 forecast score and full immutable source replay at 09:32:02; retain unavailable recent-cycle baseline, no promotion or action-effect/skill assertion.
- [ ] Complete sustained continuity, qualified multi-episode/model comparisons and all remaining full-plan acceptance gates.

- [x] Qualify ten actual original adopted packets and an independent genuine native cold/warm packet under original geometry limits; pass 104 native and 45 frontend checks. Stage/select e721b12 at 09:49:09 UTC, preserving exact fitted model/runtime/configuration and all 37 prior score stages.
- [x] Replay the actual 08:55 pre-boundary daily scorer output with original forecast/power and fourteen retained runtime sources; verify parent and managed-child journals, unchanged index population and zero eligible pairs. First selected run remains due at normal 10:55 opportunity.

- [x] Select UI e2f4d01 at 09:51:54 UTC with explicit native owner/reader root after private checks; verify original live HTTP fields, six pages/two tablets, exact browser asset parity and visual Home screenshot.
- [x] Verify natural 09:53:05–09:53:10 native preparer completes issue geometry first and reuses all ten calendar originals; replay all packets/selected-reader/live HTTP under exact model/site/native-runtime/source pins. Pass 18 combined integration checks and strict OpenSpec.
- [ ] Migrate the independent daily worker's own cache path and qualify cache reuse across model changes, extended same-bundle PV, full external inventory and paired reversal before producer retirement.

## Daily producer consumes native calendar originals

- [x] Generalize the existing selected-calendar reader to a bounded ten-date input window with exact selection/config/source/model/site/runtime and literal packet references; preserve the one-day HTTP contract and final race checks.
- [x] Add explicit native-preparer geometry mode to the existing daily producer: no legacy cache creation/read or native calculation in that mode, no fallback, and original source custody retained in receipts. Preserve legacy mode and numerical/publication contracts for reversal.
- [ ] Qualify missing/mixed/changed originals, exact numerical parity with retained daily inputs, private worker execution and resources; stage/select only after the original consumer and rollback gates pass. Extended same-bundle products and full daily-producer retirement remain separate required work.

- [x] Isolate on installed db8ab17, pin new reader/series/preparer dependencies explicitly, and pass 101 cold model/runtime/scoring/reader checks. Prove literal parity for ten actual packets/2,892 positions and all ten numerical windows/public-view bytes through original installed code.
- [x] Qualify actual private end-to-end publication in 9.58 seconds under the installed daily resource command; select f457f1f at 10:09:31 UTC while idle/locked, preserving all 564 daily originals, selected fit, registry and timer without a manual production run.
- [ ] Verify natural minute-46 publication/input custody and continued UI/shared-model/scorer operation. Complete cache reuse across model changes, extended same-bundle PV and full consumer/rollback/retirement gates.

- [x] Pass 66 final current-integration calendar/production-runtime/shared compact-receipt/worker regressions in 4.51 seconds after the source pin additions. Preserve the first natural runtime and full extended/retirement requirements as open.

## Replay registry equivalence lifecycle

- [x] Inventory all 32 source closures and pinned interpreters without changing the registry. Prove full-file equality, including non-Python configuration, for groups [20,29,30,31] and [24,25,26]; retain original manifests and bytes.
- [x] Add a versioned registry representation for bounded canonical authorities and exact equivalent-root interpreter aliases, preserving every old path/interpreter and the 32 canonical-authority/32-KiB registry bounds. Reject source/configuration drift and duplicate or non-equivalent aliases.
- [x] Audit actual current/historical registry readers, qualify equivalent source/model replay and old/default behavior, and deploy compatible readers under the original registry before any registry change. Retain all directories/stages/files; do not treat consolidation as full retention/GC qualification.
- [x] Qualify guarded registry consolidation, natural scorer/native continuity, exact reversal and source/consumer references before using a freed authority slot for the extended shared product.

- [x] Verify actual first normal native-cache daily publication at 10:46:03–10:46:14 UTC: ten dates, confirmed original emission/cache, full native packet and old numerical replay, literal public-view equality and all 564 old file hashes preserved. Sustained/extended/retirement gates remain open.

- [x] Replay first natural selected daily score for 09:00–10:00 UTC with all 32 runtime originals, unchanged bytes, selected-only index and separate live API cohort. Twelve low-generation bins / zero eligible pairs establish custody and operation only; scientific qualification remains open.
- [x] Pass final 38 registry/runtime/inventory/outcome integration checks in 48.65 seconds; retain failure/recovery evidence and exact registry-only reversal separately from full paired rollback.

## Extended PV from the shared selected weather composite

- [x] Correct the draft full-packet assumption using actual 48-hour near-term originals and FULL_PLAN section 7. Reuse the existing CycleWeather extended source and original availability cutoff, preserving both segment identities without a new archive selector.
- [x] Implement an optional extension in the existing component worker and shared assembly, literal first-24-hour preservation, independent storage/load/thermal horizons, exact native-energy hourly aggregation and external bounded original custody under existing archive limits.
- [x] Privately verify actual ten-date coverage, 312 literal near intervals plus 212 extended intervals, 442,151-byte state, unchanged selected model/non-PV products, independent original replay and one numerical suffix node reused across identical preparation.
- [x] Finish final source/consumer/scorer and full private-worker checks: 114 backend and 24 frontend checks, actual original browser/day parity, full private publication/replay under original limits and strict OpenSpec.
- [x] Qualify cold focused source packaging and the UI 24-hour adapter release before any operational source selection.
- [ ] Stage/select immutable UI and shared publisher with compatible v3 registry registration, verify natural ten-date same-bundle API/UI/scoring and exercise paired reversal. Do not retire the independent daily producer until the full inventory and ownership/rollback gates pass.

- [x] Verify final original astronomy-runtime binding, actual ten-day independent replay, exact near-term score constituents and refusal of hourly suffix bins in the native five-minute cohort.
- [x] Publish and replay the final source privately under original 256–768 MiB/24-task/90-second limits: confirmed shared state/weather/advice, ten dates, unchanged production state/model/registry bytes, no OpenHAB projection. Retain the earlier refused attempt separately.
- [x] Pass 24 frontend consumer checks and validate the actual private extended state through the browser reader: all ten Python day totals, exactly eight 24-hour periods, unchanged storage horizon and original expiry.

- [x] Verify final original-byte publication guards, derived-product clock order and exact frozen original-observation custody; retain the genuine next-native-issue postcheck failure rather than weakening production continuity checks.

## Focused release qualification and future PV custody

- [x] Isolate writer 21ea26b on the actual selected e98b5e source with explicit shared/native calendar and registry-reader dependencies; pass 146 cold checks without weakening source modes or resource limits. Retain mode/admission failures separately.
- [x] Isolate UI 8b8bf26 on selected e2f4d01; pass 24 cold checks and shared-mode immutable build with exact public configuration. Pass built baseline and actual extended-data six-page/two-tablet audits, native geometry and same-bundle daily API checks.
- [x] Select UI 8b8bf26 at 12:32:53 UTC and pass the live six-page/two-tablet audit, preserving configuration, source-owned geometry, resource properties and device permissions.
- [x] Execute the packaged publisher privately with actual original inputs and wall clocks: original 12:35:15 issue published at 12:36:13.358590, confirmed state/weather/advice, ten-date browser qualification. Keep the corrected decision-versus-issue postcheck failure explicit; no live publisher was selected.
- [x] Inspect actual archive headroom and quantify repeated full-window custody growth. Prove a future backbone reproduces every native/hourly suffix literally and compresses losslessly; keep the constructed second-origin probe separate from as-served evidence.
- [ ] Implement dependency-keyed future numerical/backbone custody within existing budgets; qualify cache, lineage, source/model regime changes, codecs, missing parents, capacity, replay and real-clock resource/browser behavior before enabling the extended publisher.
- [ ] Select the final immutable publisher with compatible v3 registration and verify natural ten-date same-bundle publication/scoring plus paired UI/producer reversal. Preserve independent daily production until full inventory/ownership/retirement gates pass.

Design and evidence scope: `extended-pv-backbone-design.md` and
`docs/operations/household-state-extended-pv-20261101.md`.


- [x] Implement v2 future-backbone and lossless original capsules in the existing opt-in worker; preserve v1 replay and all near/non-PV/scoring populations. Pass 125 focused checks, including consumed-value/runtime/model/regime changes, missing/future parents, capacity, codecs and DST boundaries.
- [x] Reexecute two genuine retained input sets independently: literal PV/non-PV/scoring parity, one common backbone, second-issue zero suffix calls, original model/registry unchanged; retain counterfactual scope and exact 14:06 UTC proof.
- [ ] Finish complete v2 private-worker/cold-package/real-clock/browser qualification and growth/interrupt/reversal gates before operational registration or selection.

- [x] Qualify the complete v2 worker privately from an exact original observation: confirmed state/weather/advice, ten dates, independent replay, 435,375-byte public state and 50.349 seconds including replay; original production/model/registry bytes unchanged. Real-clock/cold-package/browser gates remain open.

- [x] Pass 170 cold focused writer checks and two additional interruption cases; create immutable 9b22ba2 package with exact a38f63c2 runtime and runtime-only profile change.
- [x] Qualify two real-clock private publications (14:10/14:15), actual cross-issue backbone reuse with unchanged original clocks, independent original model replay and the built six-page/two-tablet browser/API audit.
- [x] Revalidate actual archive headroom and exact v3 registry candidate preserving all 27 prior canonical rows and five aliases. Select final immutable publisher/28-authority registry at 14:21:18 UTC through idle/path/lock guards; preserve fit, limits, UI, daily producer and normal scheduling.
- [ ] Verify first normal selected ten-date publication, live API/Item/browser/scoring continuity and paired UI/producer reversal. Full retention and consumer/retirement gates remain open.

- [x] Verify first normal v2 production issue 14:25:15: ten dates/521 intervals/435,357 bytes, exact API/Item/advice agreement, live six-page/two-tablet audit and installed scorer source/adapter/interpreter dispatch.
- [x] Exercise complete paired reversal in the required order: prior writer natural 14:30 publication, prior UI audit, new UI baseline audit, forward writer natural 14:35 publication and final live audit; retain all replay authorities and independent daily production.
- [x] Independently reproduce both actual production extension originals in 9.57 seconds, with the same retained backbone and unchanged 14:26:11.367887 compute/availability clocks after reversal. Refresh current owner/requirements/rollout/reversal reports while retaining prior bytes.
- [ ] Verify mature new-issue native/shared scores and continued ordinary extended reuse across changed forcing/model/day regimes; finish full retention/root and external-consumer inventory, daily retirement and all remaining plan requirements.


## Actual archive inventory binding

- [x] Bind bounded read-only shared-store inventory to literal file/path identities and original metadata; resolve state/predecessor/weather/blob/advice/confirmation custody, retain interrupted bytes and reject changed/missing originals without a publication lock or deletion.
- [x] Pass 52 catalog/retention/publication checks, including reproduced same-size opened-descriptor/path-restore race, and final actual 1,486-file / 221,697,292-byte / 5,386-edge scan in 14.21 seconds. Retain exact source/catalog/plan identities; preserve unknown lifecycles, zero collection candidates and explicit unresolved global consumer/domain replay qualification.
- [ ] Complete cross-store source/fit/score/pending-outcome/experiment/explanation/rollback/feature root resolution and approved lifecycle binding; implement collection/commit/recovery qualification before operational retention acceptance.
- [x] Observe actual changed consumed weather forcing at the 14:45 issue creating a new production PV backbone, followed by normal 14:50 reuse; model, geometry, runtime, physical context, window and old original remain unchanged. Retain NATURAL_FORCING_CHANGE.json; day/model regime and mature-outcome gates remain separate.
- [x] Answer the time-change audit from genuine first-/second-fold delivery originals, current local/UTC clocks and live UI; verify browser-only 1:59 AM to 1:00 AM transition preserves November 1 and produces no mutations. Retain the earlier repaired receipt/scorer failure history rather than claiming a seamless transition.


## Cross-store retention custody

- [x] Implement exact forecast-parent resolution through the existing calibrated owner, literal native references, source packages, selected profile/model/physical configuration, encoded extensions/backbones and calendar originals. Preserve original byte/metadata guards and unknown lifecycles.
- [x] Trace three initially unresolved native parents to the original 2026-10-31 18:40:15 component-pending issue; bind explicit original native score-registry stages instead of substituting a newer component.
- [x] Verify fresh actual closure: all 963 forecast-parent claims, 998 physical originals / 569,535,591 bytes / 1,867 edges, in 45.021 seconds; retain twelve runtime/binary frontier claims as unqualified.
- [x] Resolve all 168 actual weather evidence claims with lossless originals and original public-view validation; preserve the 85.712-second full scan and qualify exact equivalent bounded batches with maximum 13.916-second child time under unchanged limits.
- [x] Pass 74 final archive/custody regressions, including subset scope, changed/missing originals, native-only history, unrelated newer publication and detached proof metadata. Verify twelve declared publisher commit objects and existing retaining refs without changing refs.
- [ ] Bind complete runtime/binary, score/pending-outcome, experiment/explanation/rollback and feature-store roots, approved lifecycle and race-safe collection/recovery; retain full consumer/replay/retirement gates.

- [x] Resolve the retained catalog's twelve declared runtime frontier claims through authoritative original deployment/family validators: eleven native stages plus one numerical environment, 4,951 physical files / 101,414,190 bytes / 162 groups in 4.458 seconds, under unchanged resource limits. Preserve exact source/proof bytes and all original clocks; no production or selection changes.
- [x] Pass 68 runtime/lineage/catalog/retention checks, including changed source/data/binary/library/interpreter, closed-directory drift, detached metadata, repeated alias identity and stricter cached private/owner requirements.
- [ ] Complete other domain/consumer roots and fit provenance closure, approved lifecycle and race-safe collection/recovery; declared runtime custody alone does not establish full archive retention, numerical replay or retirement acceptance.

## Indexed score and pending-outcome roots

- [x] Bind explicit original calibrated index snapshots to forecasts, native parents, compressed complete scores and derived samples, retaining pending outcomes and transitive parent dependencies without inference, source reacquisition, clock rewriting or deletion.
- [x] Resolve all 94 actual sampled origins (24 pending, 93 score/sample pairs) through twelve bounded read-only children: 588 physical files / 248,614,128 bytes, maximum child 1.421 seconds, original resource bounds; retain exact snapshot/source/proof bytes and 111 unresolved runtime-frontier claims.
- [x] Pass 77 final score/runtime/lineage/catalog/retention checks in 40.45 seconds, including cross-issue identities, missing/changed originals, pair completeness, pending origins and forecast-to-native-parent graph edges.
- [x] Verify genuine 15:00:15 UTC issue scoring continuity: exact component-bearing shared publication under selected writer 9b22ba2, all 48 declared writer-runtime source pins and measured one-hour SoC/load score; retain separate earlier publication phases and immature longer horizons, without claiming skill or action-effect acceptance.
- [ ] Complete historical calibrated revisions outside the active index, other score domains and runtime-frontier closure, plus experiment/explanation/rollback/feature roots, approved lifecycle, collection/recovery and every remaining full-plan gate.

## Historical calibrated score revisions

- [x] Bind bounded historical score/sample membership independently of the active index; retain every revision, literal score/forecast/native-parent identities, separate unresolved evidence and explicit retained-copy versus original producer-path provenance.
- [x] Qualify the complete actual snapshot: 873 pairs / 228 forecasts (533 component, 340 legacy), 2,696 physical files / 576,829,833 bytes and 873 score groups, with 39 explicit retained native stages. Preserve exact source/catalog/proof bytes, original clocks and production selections.
- [x] Qualify 55 final children within the original resource bounds, maximum child 2.272 seconds; pass all 86 combined historical/indexed/runtime/lineage/catalog/retention checks. Read back successful ordinary publisher/scorer runs without restart.
- [ ] Close 903 declared runtime-frontier claims, other score domains, 147 unclassified evidence files and original legacy-stage path uncertainty; complete fit/experiment/explanation/rollback/feature roots, approved lifecycle and collection/recovery, plus all other full-plan requirements.

## Declared score runtime sources

- [x] Resolve all 31 distinct declared runtime manifests behind 873 retained scores to exact protected source, companion, Python and timezone copies; bind every score to its transitive source graph without claiming original execution paths or numerical/OS replay qualification.
- [x] Qualify 221 source files / 10,136,677 bytes and merged 2,917-file / 586,966,510-byte graph in 1.147 seconds under unchanged bounds. Preserve zero collection candidates and thirty remaining native/environment/copy frontier claims.
- [x] Pass 85 source/runtime/lineage/catalog/retention checks, including wrong/disconnected source metadata, exact consumer correspondence and expired-node transitive protection. Preserve the refused dirty-companion scan; use exact existing read-only release bytes without editing the working checkout.
- [ ] Complete remaining native/environment/copy roots and original path uncertainty, other domain/consumer roots, approved lifecycle and collection/recovery, and every remaining full-plan acceptance gate.

## Historical native runtime files and gaps

- [x] Extend runtime inventory to explicitly retained native copies without upgrading their original path authority; version output to v2 and distinguish declared-file custody from missing interpreter bindings. Correct source-helper/private-receipt role handling while preserving original permissions and guards.
- [x] Qualify all thirty remaining declared frontier claims: twenty-nine native stages plus one numerical environment, 13,215 physical files / 279,859,119 bytes / 439 groups in 10.946 seconds under unchanged limits. Retain eight v2-family interpreter-binding gaps explicitly; no replacement binary inference.
- [x] Pass 89 covering checks and verify actual union sizing: 17,588 physical/virtual nodes exceeds the existing 16,384-node planner bound. Preserve all original identities and refuse oversized composition rather than changing the limit.
- [ ] Implement bounded cross-store ownership/composition, investigate historical interpreter/path provenance, complete other roots/lifecycle/collection/recovery and all remaining full-plan requirements.

## Bounded custody partition composition

- [x] Preserve pinned original graph metadata and shared-node provenance across explicit custody partitions; propagate exact root/lifecycle protection through cross-partition imports and cycles, without assigning filesystem collection authority.
- [x] Qualify the actual 17,588-node / 22,842-edge / 858,359,936-byte recorded graph through two local plans, maximum 13,654 nodes and nine imports, within unchanged planner/metadata/resource bounds; retain all nodes and zero collection candidates in 1.081 seconds.
- [x] Pass 107 covering checks, including original-planner parity, an 18,000-node cycle, oversized-import refusal, expiry/unknown lifecycle, conflicting proofs, deterministic provenance and detached planning inputs. Verify successful ordinary publisher/scorer continuation without restart.
- [ ] Qualify actual filesystem collection ownership and complete live consumer/domain roots, investigate historical runtime/path gaps, bind approved lifecycle and commit/recovery behavior, and finish all remaining full-plan requirements.

## Immutable archive namespace scope

- [x] Implement read-only ownership-scope recognition for the existing shared/calibrated immutable buckets and writer-required lock identities; preserve controls, unknown/interrupted names and all external runtime/model/configuration paths. Keep namespace recognition separate from collection authority, expiry, reader leases and complete live inventory.
- [x] Qualify all 16,123 physical signatures in the supplied 17,588-node composition: 2,000 recognized immutable archive paths, 14,123 protected external files and 1,465 virtual nodes, in 2.227 seconds under unchanged resource limits. Retain effective unit readback and exact source/scope proofs; production unchanged.
- [x] Pass 116 covering checks for immutable/control distinction, lock/file identity, private modes, aliases/hardlinks, overlapping roots and ordinary unrelated publication without inventing complete inventory or archive lifetimes.
- [ ] Complete actual collection authority and live consumer/domain roots, reader lease/commit semantics, approved lifecycle and collection/recovery; investigate remaining historical provenance and unclassified evidence, and finish every other full-plan requirement.

## Installed JavaScript module boundary

- [x] Capture the installed scripting add-on, three bundled JavaScript modules and 28 class constant pools within existing source bounds, with an identical framework-cache copy and read-only add-on/service configuration evidence; do not load target code or infer selected in-memory objects.
- [x] Revalidate actual current rule/application captures: all 44 rule objects and eleven JavaScript files unchanged. Link the two bundled Item API Proxy exports and record the five native runtime imports, preserving exact source/parser/extractor evidence.
- [x] Review supported Proxy shorthand/alias/destructuring access in 38 parsed sources (39 total): zero shorthand candidates and 122 possible getItem API calls. Pass 124 Python checks and non-executing Node self-checks; retain incomplete-flow/loaded-object/retirement qualifications explicitly.
- [ ] Close assignment-sensitive and interprocedural receiver flow, native runtime bridges and actual loaded-object/artifact/API/service consumers; complete full consumer/migration/retirement acceptance and every remaining full-plan requirement.

## Supported Item binding mutation review

- [x] Index lexical/function binding dependencies separately from mutable aliases across the retained 39-source corpus. Match the independent 334 assignment/update and 123 getItem counts; preserve unknown/native/reflective/control-flow limitations and captured-source clocks.
- [x] Review all eight supported argument mutation exposures against exact mapping/configuration/owner guards across four sources; record zero supported receiver exposures without asserting complete flow or retiring protected owners.
- [x] Pass nine redacted non-executing fixtures, including full nested-expression ranges, fresh parsed-object identity and injected namespace mutation. Preserve the corrected tool's original diagnostic versions and source/parser/verifier/fixture hashes under unchanged resource limits.
- [ ] Finish remaining value/alias/interprocedural and native/runtime/artifact/API/service consumer coverage, operational migration/retirement and all other full-plan requirements.

## Effective service consumers and sanity checker migration

- [x] Capture all 103 installed/loaded non-template user service/timer/path units; close relevant declarations over triggers to 34 services, 27 timers and one path. Retain 175 exact definition/environment files and all 53 declared source candidates, with private credentials and original clocks preserved.
- [x] Record selected shared writer/UI/scorers separately from retained upstreams, compatibility analytics, disabled schedules, lifecycle instances and observational owners. Verify source/definition hashes and identify analytics acquisition's independent weather/PV/energy reads as an unresolved same-state migration boundary.
- [x] Replace the sanity checker's numeric `Forecast_Temp` health test in source with the existing bounded shared-projection reader, preserving all runtime/BMS/owner/range checks and notification rate/recovery policy. Pass 22 tests on each of service Python and supported Python 3.12, plus read-only validation of the live original projection without checker main or notifier execution.
- [x] Install the nine-file pinned monitor release through a reversible drop-in without changing interpreter, resource settings, original sources or timer; pass all 22 tests from the isolated release. Verify the existing timer's natural 18:54:45 UTC invocation, exact staged command, exit 0 and all-checks-passed output without manual service start.
- [ ] Migrate remaining analytics/API/system/transitive consumers, preserve originals and named compatibility gates, and complete full S00/S19/S20/S21 and every other full-plan requirement.

## Atomic analytics projection and reader source

- [x] Implement a compact canonical projection from one validated committed state, retaining original IDs/clocks, selected PV calendar semantics and scoped storage/thermal summaries. Preserve unavailable coverage, original initial values and distinct historical-home/current-hallway scopes; do not execute models or acquire weather.
- [x] Implement the isolated Solar_PV append-only shared publication adapter, v6 accounting-preserving UI attachment and both quality-monitor paths. Preserve the original publication event separately from forecast clocks; refuse conflicting duplicates, invalid latest fallback and simultaneous v5/v6 flags. Remove the shared UI base builder's hidden legacy numeric forecast query.
- [x] Qualify live read-only original-state/storage/calendar parity and actual database constraints/writer privileges. Pass targeted backend/frontend checks, build and both 1340×800 / 1280×720 browser geometry/expiry cases; inspect and retain screenshots separately from production selection.
- [ ] Complete final cold-release/dependency qualification, reader-first coordinated analytics/UI/quality deployment, actual database append and downstream publication, current-state applicability/ordinary timer readback, retention-root bindings and paired rollback; complete remaining consumer migrations and every other full-plan requirement.

- [x] Close the analytics polling-phase applicability gap in source: Energy detail uses the existing operational shared-state store, preserves current state/bundle/product IDs and withholds missing/expired common forecasts without falling back to stored publications. Pass 132 frontend selector/parser/modal/calendar checks; measured analytics remain separate.

## Shared analytics operational selection

- [x] Pin and cold-qualify both releases; preserve the prior UI geometry source after detecting helper drift. Pass acquisition/UI read-only dry runs, actual JSONB canonical-string transport, both six-page viewport batches and live same-state Energy/detail checks. Preserve initial OOM/partial browser evidence and the original accepted resource profiles.
- [x] Select the compatible UI before the three backend flags; verify real append, same-state zero-row retry, exact v6 Item/database-as-of equality and Routine quality result. Preserve original private configuration, locks, interpreter, resource wrappers/limits, role, working directories, timers and device/model authorities.
- [x] Verify backend automatic rollback and subsequent forward activation after correcting child-scope output readback; preserve every attempt and original row. Observe later successful ordinary acquisition/publisher invocations and unchanged selected source bytes, separately from explicit starts.
- [x] Retain the complete two-row shared-publication database snapshot at its observed clock with matching original state files, exact hashes/copies and parent identities, through a bounded read-only repeatable-read transaction without lifecycle inference or collection.
- [ ] Observe the hourly quality timer, qualify full paired UI/backend rollback and forward recovery, integrate continuing database roots into retention tracking, and complete full consumer/retirement/remaining S00–S22 acceptance.

## Analytics paired recovery and retained database roots

- [x] Exercise actual prior UI/v5 rollback and reader-first selected UI/v6 recovery; verify real Item schemas, selected configuration byte restoration and unchanged limits/timers, retaining original database rows. Pass forward live browser identity checks at both target sizes.
- [x] Observe the original hourly quality timer's 20:20:06 UTC invocation: exit 0/Routine, shared committed-state basis and all four components healthy; retain child-scope output separately from parent service metadata.
- [x] Bind the exact six-row frozen database snapshot into the existing catalog/planner through explicit analytics publication roots. Reproduce projection/original/copy/custody identities and reject detached proofs without inference or collection.
- [x] Qualify the existing audit CLI against 2,046 live archive files / 298,098,714 bytes, retaining every node and zero collection candidates. Pass 114 covering checks; retain the malformed-pin refusal and concurrent-publication scan refusal before corrected retries.
- [ ] Complete continuing bounded database consumer discovery, other domain roots, approved lifecycle and race-safe collection/recovery; finish the remaining consumer migrations, retirement and every full-plan requirement.

## Continuous refresh scheduling through DST

- [x] Reproduce actual local-calendar refresh gaps and compare archived UTC forecast targets with both Denver 01:00 offsets. Preserve separate receipt/lock failures and future end-of-day verification.
- [x] Correct six existing weather/PV and three analytics refresh timer sources to explicit UTC while retaining their phases. Pass nineteen real installed-systemd spring/fall calendar checks.
- [x] Select reversible timer-only drop-ins at 20:29:42 UTC through daemon-reload without timer/service restarts. Verify original fragment bytes, boot/monotonic triggers, jitter/persistence/accuracy, last triggers, service commands and resource settings unchanged; retain refused/automatically reversed attempts.
- [ ] Observe subsequent ordinary acquisition/publication and hourly weather invocations; retain actual natural execution separately from DST calendar evaluation. Complete all remaining shared-state implementation, migration, retention and release requirements.
- [x] Observe genuine post-selection UI publisher 20:30:27 UTC and acquisition 20:32:00 UTC invocations, both exit 0; retain structured same-state acquisition and timer/command readback without manual starts. Hourly post-selection observations remain separate and pending.

## S18 multiday energy source and original-input qualification

- [x] Add explicit 72-hour v2 load projection and profiled nominal-storage integration through existing kernels/DAG, retaining the original default 24-hour v1 outputs and original numerical/grid/resource limits.
- [x] Bind one selected shared PV product to original load/configuration sources; check complete native interval coverage, 72-hour configuration support, original clocks/IDs/expiry and strict first-24-hour demand/SoC/capture parity. Preserve initial charger evidence with future phase/completion unknown.
- [x] Pass 161 relevant candidate/receipt/worker/projection checks and 104 foundation checks, including later storm/bright recovery, earlier cutoff retention, DST elapsed hours, unavailable future PV and refused unsupported horizons.
- [x] Correct package-wide snapshot source collection (131 entries) to a bounded literal import closure while retaining the supported optional sensor source and every existing source-hash/128-entry guard; preserve refused source scans/tests.
- [x] Qualify genuine 20:55:15 UTC issue originals without live writes or model/provider changes; pin 166 runtime files, retain project/companion sources and seven original inputs, then reproduce the complete canonical 72-hour candidate from an independent cold cache/source tree.
- [ ] Complete versioned consumers, original-cycle receipt/registry integration, horizon-specific matured outcome/error reporting and chronological storm/charge comparison; select supported capabilities only after promotion/rollback gates. Keep thermal/taper/action effects unsupported where evidence is absent and complete every remaining full-plan requirement.

- [x] Observe five ordinary hourly jobs after the UTC correction: weather ingestion, daily PV, weather publication, capabilities and evaluation all exit 0 with selected UTC calendars. Retain NATURAL_HOURLY.json; sensitivity/quality post-selection invocations remain separate.

## S18 horizon-aware readers and matched outcome source

- [x] Add explicit versioned 72-hour display support with 73 exact targets and common state/bundle/product IDs. Retain old 24-hour display shape, expiry, dynamic SoC scaling and independent thermal horizon; reject malformed or future products.
- [x] Fix rolling capture aggregation to require exactly the selected next-24-hour coverage; keep missing capture unavailable and original eight PV periods.
- [x] Add source-bound 1/6/12/24/48/72-hour outcome arithmetic using existing atomic BMS and qualified AC-hour contracts, matching epochs/configuration and separately identifying prospective/retrospective availability cohorts. Preserve no-promotion/no-actuation authority.
- [x] Pass 105 affected frontend and 69 backend checks, plus all four old/new horizon tablet browser cases; inspect/retain modal/energy screenshots and one-state-fetch/no-mutation/expiry assertions.
- [ ] Complete cold reader release/live verification, actual source-bound cycle/registry integration, matured outcome qualification and chronological comparisons, then the remaining promotion/rollback/full-plan gates.

- [x] Retain the final ordinary sensitivity and quality runs after UTC selection; both exit 0, with Routine shared-state quality and all four forecast domains healthy. All nine corrected refresh jobs now have natural post-selection execution evidence; future DST and local day-end aggregation remain unproven.

- [x] Cold-package the six horizon-aware UI runtime changes; preserve backend/private/dependency/geometry sources, build with the selected shared-state flag, and pass six-page checks at both tablet sizes. Retain the missing-flag and click-timeout attempts separately.
- [x] Select reader source de74296, verify live same-state Energy/detail and v6 analytics at both sizes, and rehearse actual previous-UI rollback/forward recovery with exact configuration restoration and unchanged environment/resource/model/backend/control settings. Selected numerical horizons remain 24 hours pending producer/promotion gates.

## S18 original-cycle multiday candidate custody

- [x] Bind complete same-state/load/configuration inputs, candidate numerics, source/runtime and original clocks in a bounded replayable receipt; retain immutable source/receipt bytes before recording actual availability through existing archive admission.
- [x] Add a default-off candidate-retention option to the existing common worker after confirmed state publication; require original plan/profile parents and preserve selected products, publication truth and resource/archive guards on optional failure.
- [x] Pass 84 affected source checks; qualify a genuine 21:55:15 UTC issue and cold-replay exact receipt bytes/clocks from its retained 59-entry source/runtime package, with every loaded project module from that package.
- [x] Retain the earlier candidate's mature one-hour BMS diagnostic and immutable scorer replay, explicitly preserving its missing historical companion binding and prospective first-hour load exclusion.
- [ ] Qualify worker source selection, replay dispatch and retention roots; observe ordinary candidate capture, integrate actual outcome dispatch and chronological comparisons, then pass promotion/rollback and all remaining full-plan gates.

- [x] Observe the fully retained 20:55:15 candidate's mature one-hour endpoint with all 166 original runtime pins and companion custody verified; retain actual BMS/configuration/scorer inputs and exact replay. Nominal error -1.7528 pp is worse than hold-initial -1.0 pp; no promotion or multiday accuracy claim follows from this single endpoint.

## S18 candidate first availability and archive dependencies

- [x] Fix retention retries to preserve the first confirmed availability through a stable v2 marker; validate exact original receipt/source bindings and retain v1 originals unchanged.
- [x] Bind explicitly pinned candidate/receipt/source originals into existing pending-outcome roots, partition reachability and immutable-owner classification under the existing locks, without inference, lifecycle or collection authority.
- [x] Pass 84 receipt/worker/root/ownership/partition checks, including changed files, aliases, permissions and resealed detached proof refusals. Preserve the initial root-kind/proof-format refusals separately.
- [x] Qualify real v1 and fresh v2 candidate root graphs; retain every byte and zero collection candidates. Cold-replay the v2 receipt from its saved 59-entry package; verify a real retry preserves first availability and all original byte/metadata pairs with no new archive reservation.
- [ ] Complete retained interpreter/runtime dispatch, continuing live inventory/root integration, worker source/profile rollout and ordinary capture/outcome operation, then chronological evaluation, promotion/rollback and every other full-plan requirement.

- [x] Add bounded exact-interpreter/retained-source candidate replay dispatch with original clock/canonical-byte comparison, verified project imports, before/after custody checks and disposable scratch cleanup on success/failure.
- [x] Pass 42 dispatcher/receipt/root/ownership checks, including actual child refusal of resealed derived numerics; use the reusable dispatcher on both genuine retained marker generations with unchanged originals and no acquisition or selection change.
- [ ] Complete focused worker source/profile packaging, cold/private actual-clock qualification, preserved historical registry/replay roots, coordinated rollback/forward activation and ordinary capture/outcome integration; retain every remaining full-plan requirement.

- [x] Package focused writer 18450cb53e78 on the deployed source baseline; pass 109 checks directly from its immutable release, preserve model/configuration/authorization through a runtime-only profile, and confirm genuine private same-issue nine-product numerical parity plus retained candidate cold dispatch.
- [x] Qualify the additive 29-root/five-alias registry and exact new producer/interpreter resolution. Select candidate capture at 22:21:42 UTC without service/timer starts, preserving resource/trigger/other-environment settings and operational 24-hour products; retain the first automatically reversed overstrict environment comparison separately.
- [ ] Observe the next ordinary selected invocation and original candidate/root/scorer downstream operation; exercise prior-writer/forward recovery with historical registry/original preservation, then complete all remaining integration, evaluation, lifecycle and full-plan gates.

- [x] Observe the first naturally triggered selected worker (22:25:32–22:26:28 UTC, exit 0), actual common-state/weather/advice/projection publication and fresh private candidate retention, keeping operational storage at 24 hours.
- [x] Replay that production candidate through exact retained sources/interpreter with unchanged originals; bind all three originals/1,086,514 bytes as pending-outcome roots with zero collection candidates. Verify live same-state Energy/detail/v6 identities at both tablet sizes.
- [ ] Verify later ordinary scorer registration/dispatch of this new producer and candidate outcomes; the earlier healthy scorer invocation predates candidate retention. Rehearse paired prior-writer/forward recovery and complete all remaining full-plan requirements.

- [x] Rehearse prior-writer rollback and forward recovery through genuine 22:30/22:35 natural issues, both exit 0 with confirmed projection; preserve all 29 registry rows and original candidate/profile/model bytes/signatures. Verify exact forward configuration and both live tablet views afterward.
- [x] Bind the later ordinary scorer's actual result to the new component producer's original source-specific cohort, without manual scoring or changing hourly origin sampling. Preserve the distinction from unscored private 72-hour candidates.
- [x] Add a retained-candidate outcome adapter using cold numerical replay, first availability and existing BMS/AC contracts; pass 30 adapter/outcome/replay checks and qualify an actual production candidate with all six future horizons explicitly not mature and exact report replay.
- [ ] Integrate bounded ordinary candidate-outcome scheduling, observe genuine mature pairs and chronological comparisons, finish continuing root/lifecycle and consumer/retirement work, and satisfy every remaining S00–S22 gate before full-plan completion.

## Bounded candidate-outcome scheduling source and actual qualification

- [x] Add an explicit default-off option to the existing scorer after its existing report commits. Preserve the one-horizon/two-source-acquisition window and 75-second deadline by deferring when existing work uses either budget.
- [x] Admit declared UTC minute-zero candidate samples through bounded wrapping discovery; derive clocks and pending packets from originals, preserve partial attempts, apply owner quota to every write and retain immutable reports/scoring source packages.
- [x] Bind report/candidate/scoring-source dependency roots without inference or collection. Add exact-interpreter outcome replay from a complete bounded project execution bundle, including aggregate nested scratch admission and cleanup.
- [x] Pass 70 final scheduling/outcome/replay/root/legacy checks. Qualify genuine pending and mature private candidates: one mature BMS acquisition gives 98.0% versus 97.9201% predicted, with first-window load exclusion and no accuracy/promotion claim; independently reproduce the report from all retained sources.
- [x] Run the entire scorer with the option enabled only in an isolated genuine-input store, preserving existing calibrated publication and admitting an immature hourly sample with zero candidate acquisitions. Keep production outcome scheduling disabled pending packaged release gates.
- [ ] Package/cold-qualify the scorer, perform guarded activation and ordinary-source/recovery observations, then complete continuing root/lifecycle, mature chronological qualification and every remaining full-plan requirement.

- [x] Cold-qualify immutable scorer dc92435 with 70 checks and a full genuine-input private execution. Select its optional candidate scheduler under the actual existing 768/768 MiB, 24-task, 90-second profile without starting services; retain the successful first ordinary run (23:40:58–23:41:19 UTC) separately from its empty hourly sample.
- [x] Add read-only dependency closure for a byte-pinned candidate schedule and all candidate/report source originals, with post-traversal drift checks and no lifecycle/collection authority. Pass 18 combined schedule/root checks; bind the actual empty production index without claiming a complete namespace or consumer census.
- [ ] Finish prior/forward scorer recovery through ordinary invocations; verify actual hourly candidate admission, continuing live dependencies and mature outcomes, then complete every remaining full-plan requirement.

- [x] Complete ordinary prior/forward scorer recovery (23:45:50–23:46:09 and 23:50:58–23:51:18 UTC, both exit zero). Admit the genuine 23:00:15 hourly candidate while immature with zero acquisitions; verify all four actual schedule dependency originals/1,085,047 bytes and zero collection, exact forward configuration and preserved registry/protected/original bytes.
- [ ] Observe mature production candidate outcomes after their real targets; complete continuing namespace/consumer/lease lifecycle, chronological comparisons and all remaining S00–S22 requirements.

- [x] Audit the actual retained production candidate index after maturity, validate original report/candidate/availability bindings, and cold-replay one genuinely scored 72-hour report through its saved sources/interpreter without reacquisition or promotion; retain matched endpoint diagnostics separately from full chronological qualification.

The November 5 read-only audit validates 58 original reports, including nine
scored 72-hour endpoints; one complete 72-hour report replays exactly. Candidate
SoC MAE is worse than hold-initial at 24 and 72 hours in the captured cohort.
No horizon/model selection follows. Missing-source and delayed-assessment rows,
continuing lifecycle, chronological experiments and every full-plan gate remain
open. See `docs/operations/household-state-mature-production-outcomes-20261105.md`.

- [x] Add a bounded read-only census of all retained v1/v2 candidate markers, including unsampled captures, with original-byte/directory revalidation and protected pending roots. Pass 14 schedule/census checks; qualify all 17 actual markers/35 dependency originals/9,469,181 bytes across multiple batches with zero collection candidates.
- [ ] Complete remaining owner/parent/runtime/database/consumer inventory, reader leases and lifecycle/collection recovery; preserve the separate pending mature production comparisons and full S00–S22 scope.

- [x] Fix the candidate schedule's 512-origin versus existing 64-edge composition mismatch through deterministic zero-byte dependency groups, without raising limits. Pass 34 schedule/census/partition checks, including 64/65/512 boundaries.
- [x] Compose the actual complete candidate-marker snapshot and sampled schedule with existing partitioned retention and owner classification: 36 unique objects/9,469,714 physical bytes, 35 recognized immutable originals and one protected control; zero collection candidates and exact source-proof rebuilds after traversal. No global consumer/lease/lifecycle or collection qualification follows.

- [x] Add bounded complete calibrated-owner filesystem byte/signature inventory, including protected controls/unknown diagnostics; pass five tests. Qualify the actual 6,255 files/1,190,116,157 bytes through existing partitioned retention and owner classification, with all retained and zero collection candidates.
- [ ] Reconcile retained model-operation diagnostics and exceptional-path cleanup without discarding required failure evidence; close semantic dependencies, live consumers/leases and evidence lifetimes before any collection qualification. Continue the full S00–S22 scope and genuine mature outcomes.

- [x] Move scorer operation interpreter/pressure/deadline and original owner-quota admission before request allocation; clean only newly staged pre-child scratch on guard/deadline refusal. Preserve genuine numerical-failure requests and historical diagnostics. Pass 14 admission/dispatcher tests and complete a genuine-input private full scorer run with clean success scratch and unchanged production configuration.
- [ ] Qualify explicit timeout/invalid-result/failure-evidence lifecycle, existing report-write admission and release/recovery of the changed dispatcher; continue mature production outcomes and all normative plan gates.

- [x] Retain bounded immutable provenance for post-launch scorer failures, pinning original request and qualified available result bytes before the latest-error pointer; preserve absence and oversized-result limitations and re-raise the original error. Recognize immutable failure records in owner classification. Pass 28 checks, including a real controlled timeout with the child PID confirmed reaped and failure originals retained.
- [ ] Bind failure-record dependencies and current/historical diagnostic roots, qualify lifecycle/leases and remaining report admission, then package/recover the changed scorer. Continue mature production outcomes and every remaining full-plan gate.

- [x] Bind explicitly pinned failure records to literal request/result originals under closed byte/nonce/clock/namespace contracts; reject drift, resealed detached paths and external aliases. Pass 29 failure-root/admission/ownership checks, including fixture partition/owner integration with all three originals retained and zero collection candidates.
- [ ] Complete actual current/historical diagnostic root discovery, runtime/source and lease/lifecycle qualification and changed-dispatcher packaging/recovery; continue genuine mature production candidate outcomes and full-plan requirements.

- [x] Cold-package signed cb39b8aa09cf with 3,030 exact source pins; preserve existing numerical kernel/main/resources byte-for-byte. Pass 25 cold scheduler/replay and 85 cold admission/failure/archive checks under installed limits, plus a complete genuine-input private scorer execution with mature original scoring and clean operation scratch. Verify installed/protected configuration unchanged.
- [x] Retain both first candidate-eligible ordinary production invocations: healthy existing 24-hour/12-hour scoring took the source window, with optional candidate work explicitly deferred and zero candidate queries. Preserve mature candidate report as pending.
- [ ] Guardedly activate/recover the qualified successor scorer; verify natural candidate outcomes when the existing source budget permits. Complete every remaining lifecycle/consumer/qualification and full-plan gate.

- [x] Guardedly select the qualified cb39b8aa09cf scorer at 00:12:55 UTC with no service/timer starts and exact resource/environment/option preservation. Rehash all 6,102 historical immutable owner originals/978,243,881 bytes with unchanged signatures and protected configuration.
- [x] Observe the first ordinary successor invocation (00:15:50–00:16:16 UTC), exit zero, existing report and six-hour scoring healthy; verify optional candidate source-window deferral and preserved original candidate fingerprints.
- [ ] Complete paired prior/forward ordinary scorer recovery and mature candidate outcome acquisition/replay, remaining report/failure lifecycle and all other full-plan requirements.

- [x] Complete actual prior/forward successor recovery through ordinary 00:20:56–00:21:21 and 00:25:57–00:26:20 UTC invocations, both exit zero; verify exact forward config, packaged sources, protected config and all 6,102 historical immutable originals/978,243,881 bytes unchanged.
- [x] Observe the first natural prospective candidate endpoint: one BMS acquisition, actual 96.0% versus 96.298872% nominal and 98.0% hold-initial; preserve first-load-window exclusion and later horizons not mature. Independently replay exact report bytes/clocks from its complete original bundle/113 loaded project modules; bind all five originals/7,066,510 bytes with zero collection.
- [x] Update current private Q30/Q34 evidence references while preserving the previous requirements ledger and leaving full acceptance explicitly unproven.
- [ ] Complete continuing owner/runtime/database/consumer/lease and lifecycle/report admission work, chronological/horizon/scenario/advice qualification and every remaining S00–S22 requirement. One endpoint and a component recovery do not close full-plan gates.

## System-manager and native/API declaration census

- [x] Capture 350 installed/loaded non-template system unit names through two bounded property batches; independently resolve all names to 333 canonical units with exact original aliases and ordered multi-command properties retained.
- [x] Review eight selected candidates and declared trigger closure; retain 16 definition/environment files, two explicit sources and a 21-file/152,661-byte non-executing launcher/WSGI/local-source supplement. Revalidate all original/live source/definition pins and preserve both parser-refusal captures.
- [x] Record native OpenHAB, weather/Item gateway, radio/project export, MQTT and inactive Dooya owner boundaries without target execution, commissioning, commands or retirement. Add a dated current private owner-map entry while preserving the previous map.
- [ ] Trace actual generic Item API clients, native/loaded-object/broker and unmatched-unit transitive consumers, cron/ad-hoc callers and complete module resolution; migrate or explicitly bound remaining compatibility readers before retirement. Full S00/S19/S21 and S22 acceptance remains open.

## Declared API caller and measurement-reader trace

- [x] Trace route definitions separately from declared callers; retain and rehash 12 exact API/source/configuration files/103,238 bytes and four effective service declarations without application/API/message/payment/equipment execution.
- [x] Verify the legacy middleware and three gateway/canary declarations are disabled/inactive; preserve source/configuration/holds rather than editing dead paths as a claimed live migration. Keep native binary/source attribution unqualified.
- [x] Compare native measurement-reader source candidates with the selected writer package byte-for-byte; preserve observations rather than substituting shared predictions. Record generic Item API clients as unresolved, not absent after literal searches.
- [ ] Complete actual generic API, native/loaded-object, container/ad-hoc and remaining service/import consumer attribution, then migrate identified forecast readers and qualify named compatibility retirement gates under the full plan.

## Existing scorer score and checkpoint admission

- [x] Apply original owner-quota admission at immutable score/sample and mutable index/report write boundaries; preserve numerical payloads and post-score verification ordering, detach admitted data before callbacks and read back exact published bytes within existing reader limits.
- [x] Pass 19 initial combined publication/calibrated-outcome checks and nine final dedicated publication checks, including retained score/unchanged checkpoints after late sample-admission refusal. Complete a genuine-input private full scorer run with identical index/numerical/sample fields, only legitimate performance publication-clock/hash refresh and unchanged production configuration.
- [ ] Cold-package/select/recover the changed main scorer and verify natural operation; finish report I/O/lease/lifecycle and all remaining normative shared-state acceptance.

- [x] Cold-package 1552478 publication admission with 3,033 exact source pins; pass 21 publication/scheduler and 11 calibrated-outcome checks under installed limits plus a genuine-input full private run preserving index/numeric/sample payloads and performance lifetime.
- [x] Select the package while inactive without manual starts; observe ordinary 01:05:57–01:06:22 UTC success, original six-hour scoring and new write checks. Verify unchanged protected settings and all 6,102 historical immutable originals/978,243,881 bytes after selection.
- [ ] Complete paired ordinary recovery for this main-scorer release, report I/O/lease/lifecycle and all remaining full-plan gates.

## Whole-plan acceptance discovery

- [x] Add a bounded non-executing v4 acceptance-name index with original-plan manifest verification, all 23 task sections/34 requirements/eight gates, 107 named Python checks and 782 source-file hashes/locations. Explicitly leave name matches, unmatched names and full acceptance unqualified pending semantic/runtime review.
- [ ] Map each actual assertion and current test/runtime/scientific result to the normative requirements, resolve true implementation/test gaps, run applicable remaining commands and complete full-plan handoff rather than inferring acceptance from discovery counts.

- [x] Complete publication-release ordinary prior/forward recovery (01:15:58–01:16:23 and 01:20:59–01:21:27 UTC, both exit zero), exact forward config/source/protected-setting readback and preservation of all 6,102 historical immutable originals/978,243,881 bytes. Keep the release selected.
- [x] Semantically map 18 S14/S18/S19 named contracts to actual source assertions with explicit fixture/physical/scientific limits. Add fresh projection non-evaluation/full-parent-ID checks, verify rejected BMS/control/forecast writes issue no request and exercise known derived Float context through the full nominal multiday graph without future phase/completion invention. Pass all 70 reviewed checks; preserve the missing-dependency fixture refusal separately.
- [ ] Complete the remaining semantic mappings and actual implementation/runtime evidence; qualified taper propagation and full S14/S18/S19 task scope remain unproven. Continue full owner/lifecycle/consumer/experiment/scenario/horizon/advice/retirement and S00–S22 handoff acceptance.


## Typed inputs and completion provenance

- [x] Inspect adapter and normalized-field ownership before changing epoch schemas; strengthen zone value/identity/unit, actual unknown physical shade position and immutable hardware-epoch assertions.
- [x] Reproduce acceptance of wrong/unknown-bank completion and impossible receipt clock ordering against the exact previous module; require matching known current bank and ordered native clocks, preserving valid completion and independent phase/direction.
- [x] Pass 76 related typed snapshot/charge/native mapper/model-input/historical evidence/accounting tests plus 17 subtests under existing limits; retain original source, reproducible failures, final logs and source pins separately from deployment evidence.
- [ ] Complete remaining S01–S04 source binding, physical/runtime completion/sentinel qualification and full plan acceptance; this helper-only source fix is not a deployed completion model or physical capacity result.


## Native gap retention and versioned action episodes

- [x] Reproduce loss of source-referenced null observations through snapshot-to-ledger ingestion and the resulting uncensored demand-day label; retain unknown native facts without inventing clocks or changing originals on reread.
- [x] Reproduce endpoint-only action labels across native unknown/estimated/changed-epoch/expired intervals; implement default v2 whole-window original-validity coverage and explicit v1 replay, preserving source references and noncausal classification.
- [x] Freeze four complete v1 results from the exact previous source; verify immutable input/full-result replay, new identities, actual covered duration, ambiguous clocks, reordered input and late-gap knowledge cutoffs with related history/feature/cycle regressions.
- [ ] Package and qualify changed history ingestion through the selected writer lifecycle; observe natural source gaps without synthetic claims. Finish remaining source/action history provenance, lifecycle and all S00–S22 acceptance gates.


## Focused native-gap writer release

- [x] Package b9aa34f on deployed 18450cb with only eight qualified source/test/fixture files and the rollout note; verify all 2,913 package pins, exact source delta, unchanged numerical runtime/profile/model and 167 cold tests plus 24 subtests.
- [x] Complete a genuine fresh private run with original issue clocks and unchanged resource limits, all nine same-issue numerical products equal to live output and successful retained multiday replay. Preserve the earlier admission defer and preparation comparison refusal separately.
- [x] Add only the new explicit interpreter/source authority while preserving all 29 previous producer roots/five aliases; select while inactive at 02:04:05 UTC, without manual starts or changes to model/limits/environment files/path trigger.
- [x] Diagnose a real upstream mass-temperature gap using native as-known receipt reads and OpenHAB UNDEF; preserve freshness guard and observe recovered upstream run plus the actual selected writer's ordinary 02:10:31–02:11:27 UTC success, available history and confirmed observational projection.
- [x] Verify current same-state Energy/detail rendering at both target widths with no mutation/errors/overflow, and preservation after actual execution of all captured 6,232 energy/1,271 history originals and 2,913 source pins. Keep separately scheduled analytics Item freshness claims distinct.
- [ ] Complete ordinary prior/forward recovery, downstream analytics refresh/scoring observations and actual missing-receipt ingestion evidence. Finish independent partial-domain source availability, lifecycle/consumer/scientific and all remaining full-plan gates.


## Ordinary native-gap writer recovery and partial-domain handoff

- [x] Revalidate both complete immutable packages, capture the expanded 6,253 energy/1,283 history original baseline, and compare previous-source effective properties to the exact original pre-rollout properties.
- [x] Observe previous 18450cb ordinary 02:20:32–02:21:27 UTC success, restore b9aa34f while inactive, then observe its ordinary 02:25:32–02:26:27 success with expected source/state/bundle identities, available history, confirmed observational projections and retained unselected candidates.
- [x] Independently verify both real state/result records, exact restored effective properties, all 7,536 original byte/metadata pins, model/profile/protected settings and source package pins, without manual starts or actuation. Record the separately scheduled analytics refresh against the first new source state.
- [x] Trace the actual temperature gap through the selected native parent-first collection, early failure return, completed-forecast-only reader and path trigger, pinning all source files and keeping fixture versus runtime partial availability distinct.
- [ ] Implement and qualify source-only availability handoff through the original collector and sole existing shared-state writer, with explicit unavailable fields, immutable source custody, original clocks and no forecast reissue; cover races/restart/admission/partial failures and actual producer-to-writer flow before installation.
- [ ] Complete remaining S00–S22 owner/lifecycle/consumer/scientific/scenario/horizon/advice/retirement and final handoff acceptance; this recovery closes only the named writer release exercise.


## Source-only intake implementation

- [x] Reproduce the missing opted-in collection behavior against the exact preceding cycle source. Reuse the existing collector once, including parent failure and geometry-defer routes, within the original issue/deadline and without masking thermal failure or changing default-off behavior.
- [x] Implement private versioned original-first intake custody and atomic pointer, bounded byte/entry/disk admission including preserved unknown/control bytes, idempotency and refusal/readback semantics; retain the legacy completed-forecast cache contract.
- [x] Wire an opt-in source-only mode into the existing locked component writer, with selected stage/deployment/execution closure checks, receipt replay, explicit declared unknown fields and separate measured power scopes, original field expiry and history interpretation clocks.
- [x] Keep a still-valid preceding bundle byte-identical, omit expired forecasts without rewriting history, run no models/advice on this route, and protect source pointer consumption with a scoped lease released before HTTP projection.
- [x] Pass 254 source/producer/writer/serving/archival deployment/resource regressions under unchanged limits. Preserve synthetic/real-decoder versus physical/deployment evidence boundaries and retain the pre-change two-regression failure reproduction.
- [x] Inspect the genuine current native input/runtime and service definitions read-only: 71 decoder sources, seven differing pins and neither service enabled. Keep the mismatch a refusal rather than treating current execution as original-producer replay.
- [ ] Qualify exact original-producer physical decoding or align the immutable source closures while preserving the latest admitted model/family and pinned interpreter; cold-package, run genuine-input private producer/writer qualification, persist selection through recurring-family workflow, install the same-owner trigger and complete ordinary activation/recovery/consumer observations.
- [x] Qualify exact genuine retained physical-receipt replay under the actual original stage and pinned interpreter, preserving all 74 original runtime pins, entire receipt and source bytes/metadata despite seven differing current decoder pins. Keep retrospective proof unable to authorize a live handoff.
- [x] Bound original decoding by the service/source opportunity, prohibit child acquisition and worker creation, bind protocol/import/interpreter/source identities and assess freshness after decoding. Pass 264 producer/writer/decoder/deployment/resource regressions; distinguish actual original replay from synthetic admission fixtures and leave production intake disabled.
- [ ] Cold-package the coherent producer/writer change, qualify genuine fresh private flow, persist selection through recurring-family workflow, install the same-owner trigger and complete ordinary activation/recovery/consumer observations. Retrospective decoding does not establish any of those outcomes.
- [x] Cold-package the source-intake writer on selected b9aa34f: twelve declared file changes, 2,920 source pins and 264 passing cold regressions. Qualify an unselected profile with only the worker runtime pin changed and original fitted model unchanged; retain the first refused packaging and existing test-cache bytes separately.
- [x] Reproduce absent persisted selection in three tests; implement closed cycle v2, same-owner path validation, CLI conflict refusal, staged cycle binding, recurring training/retry inheritance and sealed daylight-reader compatibility. Pass 191 affected checks without fitting or activating a model or changing live units.
- [ ] Refresh the coherent cold writer/native packages with v2 support, qualify genuine fresh private flow and actual recurring-family retention, then install the sole-owner trigger and complete ordinary activation/recovery/consumer observations. Configuration fixtures do not substitute for these runtime gates.
- [x] Refresh cold v2 source with its actual UTC receipt dependency: 2,921 source pins, 22 declared changes and 388 passing checks; preserve the fitted model and qualify only worker/daylight-reader manifest differences in the unselected profile.
- [x] Preserve genuine fresh-input retention refusal under original native imports: consumer state-publisher write helper absent, no pointer/state published. Reproduce the missing dependency, reuse the original producer's equivalent write helper, retarget the existing late-write fault injection and pass 135 affected checks.
- [ ] Refresh/requalify the repaired cold package and actual fresh private retention/writer flow, then finish native source admission, recurring-family preservation, same-owner installation, natural operation/recovery and all remaining full-plan requirements.
- [x] Requalify repaired d3c1746 cold source with 135 passing checks; complete genuine fresh acquired-original retention under original producer globals followed by actual cold sole-writer private publication/history in 14.81 seconds. Preserve all source/model/profile bytes, original snapshot identity and native observation clocks; no acquisition, inference or OpenHAB publication.
- [x] Preserve the earlier private assessment-clock harness assertion separately; qualify corrected clock semantics on a subsequent genuine natural original without rewriting prior state or renewing expiry.
- [x] Prepare a native-focused candidate on actual selected c963d1d while preserving all 81 protected/19 native source pins; correct only its new checkout source modes and pass 128 checks. Reproduce test-support archive membership, exclude only synthetic test-support modules from future stages and pass 125 stage/family/handoff/install/retry checks without increasing the 480-member bound or removing existing source/evidence.
- [ ] Complete final native source/family admission and retention-capacity qualification, preserve recurring selection, install the existing writer's intake trigger and complete natural partial-domain operation/paired recovery; finish every remaining full-plan requirement rather than closing S02/S05/S08 from private-flow evidence alone.
- [x] Verify exact committed native source archive 5316ce2: 479 admitted members under the unchanged 480 bound, all 81 protected/19 native hashes preserved and historical synthetic-support originals retained. Keep archive evidence distinct from actual stage/family admission.
- [x] Measure a genuine 383,139-byte source envelope and expose the 16 MiB default's approximately 43-frame/3.58-hour admission capacity. Leave sustained-capacity/ownership qualification open; verify live c963d1d/b9aa34f and the original observation-only trigger remain selected.
- [x] Reproduce missing storage support in twelve cases and missing policy binding in two cases; add closed cycle v3 storage policy, bounded lossless gzip/v2-pointer reads, legacy byte-preserving compatibility, unchanged quota/entry/disk bounds and recurring training/retry inheritance.
- [x] Replace per-publication historical payload rereads with private metadata accounting and pre-commit inventory comparison under the same intake lock; retain late-refusal originals/old pointers and include the opted-in helper in producer source guards. Pass 314 affected checks under unchanged limits.
- [x] Qualify exact storage of two genuine retained envelopes alongside 8,640 sparse synthetic quota occupants in 2.03 seconds, preserving originals/clocks/occupants and refusing a one-byte-short quota. Prepare a measured 1 GiB capacity candidate for the approximately 511 MiB/30-day compressed payload estimate; do not claim sustained physical runtime, original collection permission or global retention/lease acceptance.
- [ ] Cold-package the storage-aware writer/native sources and profile; qualify fresh packed private flow, actual staged-family admission and capacity selection, then complete sole-owner trigger installation, recurring preservation, natural operation/recovery and the remaining full plan.
- [x] Pass 77 additional native resource/serving checks after correcting the relocated fixture's missing guarded helper; preserve the first refusal and add actual helper-drift rejection without suppressing independent forecast deferral.
- [x] Trace actual UI daylight consumer selection: live 8b8bf26 accepts only cycle v1 despite the new writer archive's compatible reader. Record the immutable source dependency and require actual reader selection before a v3 producer; no UI runtime selection changed.
- [x] Cold-package storage-aware writer 60cacca with 2,922 source pins/23 declared changes; pass 391 cold regressions and preserve original model with only worker/daylight-reader profile pins changed. Pass 221 native-focused checks independently.
- [x] Qualify actual fresh gzip/1 GiB original-producer retention and cold sole-writer private state/history in 14.64 seconds, preserving original bytes/clocks and invoking no acquisition, inference or live publication.
- [x] Stage an actual same-model v3 family in 22.12 seconds with 479 sources, 81 protected/19 native hashes, original interpreter/configuration/receipt and all 41 scoring stages retained; do not create the live source store or select units.
- [x] Preserve actual proposed-cache namespace refusal and owner-lock/window/idle-wait refusals. Qualify all ten original-packet adoptions and literal warm reuse in a private namespace, with no acquisition, and match all daylight fields to live except assessment time. Record the reporting-formula correction separately without altering originals.
- [x] Reproduce missing calendar activation gating in five cases; require complete preparation plus actual proposed-cache read before intake-family unit selection and pass 68 affected checks. Keep legacy behavior and original resource/activation bounds.
- [ ] Restage the native candidate with the new gate, qualify/select the compatible actual UI reader, prepare its production namespace through the existing owner lifecycle, and complete guarded source/writer selection, normal operation, recurring preservation and paired recovery. Full S00–S22 acceptance remains open.
- [x] Restage gated native 9be2635 through the actual family builder: 479 sources, unchanged model/runtime/configuration/receipt/interpreter and 41 scoring stages, plus 13 passing native-focused gate checks. Preserve the earlier draft unselected.
- [x] Qualify the exact supported absolute-path daylight command against the selected v1 cache under its original reader limits; match every output field except assessment time to live and preserve identical horizon bytes. Retain the initial relative-path refusal separately; no reader or source was selected.
- [ ] Complete remaining independent-domain numerical selection, original retention/ownership/lease gates, real missing-source observations and all full-plan S00–S22 requirements. Source implementation and fixtures alone do not establish completion.
- [x] Select the compatible actual UI daylight reader; preserve the first comparison refusal/restoration and verify unchanged command, limits, horizon and daylight values apart from assessment time.
- [x] Preserve the actual cycle-input handoff refusal and restored prior family; reproduce sealed v2/v3 intake transitions, permit supported additions only during pinned upgrades, preserve existing inputs/settings and pass 63 affected checks.
- [x] Stage and activate native 078479f with the existing reservation/calendar/rollback workflow, 479 sources, 41 scoring stages and unchanged fitted model/configuration/receipt/interpreter. Restore the existing timers without manually starting forecast services.
- [x] Qualify a new genuine private full writer run and equality of all nine numerical products plus original retained-candidate replay. Select the existing writer/path with additive intake watch and 31 producer records; preserve original modes, old records/aliases, model and resource limits.
- [x] Persist qualified source in the normal recurring learner command, verify all 479 selected-stage source pins and preserve configuration, schedules and limits without running learning or selecting a new model.
- [ ] Verify ordinary operation and original preservation after execution, real partial-domain source publication, paired reader/native/writer recovery and recurring-family inheritance; complete remaining full-plan S00–S22/Q01–Q34/G0–G7 acceptance.
- [x] Capture the first ordinary native/writer success, nine products, history, candidate, confirmed observational projection and live shared/daily/daylight reads; verify all 6,552 energy/1,491 history originals, protected settings/model, 2,922 package pins and original checkout index after execution.
- [x] Preserve the naturally observed scorer source-pin refusal; reproduce it with the actual loader test, update the exact operational dependency pin and pass 38 affected checks. Stage/select c0c58ae through the existing guarded workflow, preserving all model/intake settings and 42 historical stages.
- [x] Verify ordinary post-correction scoring success at 06:56 and 06:58 UTC, plus a new successful native/writer issue and exact recurring/staged source alignment. Retain the stale invocation capture refusal separately.
- [x] Verify fresh-document Energy/detail identity and geometry at both target widths, inspect screenshots and preserve zero mutation/page-error evidence. Keep the earlier cross-resize interaction timeout and independent analytics Item schedule explicit.
- [ ] Complete paired recovery, actual missing-source operation and recurring-family execution; resolve the cross-resize continuity question and finish remaining full-plan software acceptance, retention/owner/lease work and separate scientific/physical qualification records.
- [x] Implement an explicit pinned intake enable/disable contract without dropping newer scoring history or changing the fitted model; preserve default source-upgrade behavior and bind the transition in handoff v4. Pass 72 transition/model/source and 62 installer/rollback checks.
- [x] Stage an actual intake-disabled family with 479 sources and all 43 historical stages, preserving model/runtime/configuration/interpreter/receipt; retain the initial dispatch tuple refusal and unselected draft separately.
- [x] Preserve the actual pre-arm RAM-admission failure and prove no native file/timer/selection mutation. Pass 19 real-proof/rejection checks and close only that terminal attempt with its durable no-mutation receipt, preserving dispatch history and source closure.
- [x] Reproduce absent pre-arm durability against the original lifecycle; persist preparing state before verification admission, recheck before arming, and refuse changed state on recovery. Pass all 61 reservation/manager checks without changing limits, timeouts or retry budgets.
- [x] Prepare the exact paired owner/learner source-path selection with original commands/resources/schedules; verify the already scheduled 00:50 invocation is active and leave its source authority untouched.
- [x] After that specific normal invocation terminates, select the qualified paired lifecycle source, restage against the latest model and complete actual prior/forward writer/reader recovery and original-preservation observations. Keep remaining normative software/handoff requirements and scientific/physical evidence separate.
- [x] Verify the normal 00:50–00:58:52 MST fit/activation preserved cycle-v3 intake and gzip/1 GiB policy. Select matched f496ce3 owner/learner paths under exclusion with no command, budget, schedule or model-selection changes by the source update.
- [x] Exercise current-model intake disable and reenable through original 195-second guarded handoffs, preserving 44/45 scoring stages and all fitted/runtime/configuration/receipt invariants. Preserve the unsupported private lead refusal without modifying the API.
- [x] Qualify old consumer source against a genuine issue, all nine numerical products and retained-candidate replay, then observe actual prior 08:20 and forward 08:30 native/score/writer/projection/API operation. Preserve one owner/path and restore the forward v3 selection.
- [x] Verify all 6,611 energy/1,527 history originals and metadata, 2,922 package pins, protected configuration, model/profile and original checkout index after both recovery directions. No original collection or equipment control was authorized.
- [x] Resolve resize handoff with a same-document, awaited-dialog-close check at both target widths; inspect both screenshots and preserve zero mutation/error/overflow evidence plus the original timeout and later admission defer.
- [ ] Complete actual missing-source/independent-domain numerical operation, full owner/lease/retention and consumer-retirement acceptance, remaining scenarios/learning/advice/horizon work and every required revision-4 handoff record. Do not infer full-plan completion from this qualified recovery component.
- [x] Verify the genuine 07:50 geometry-deferred handoff through original gzip retention, actual source-only state/history and confirmed projection, without manual source/forecast execution. Preserve the full preceding forecast identity/expiry and nine field clock/reference entries; verify six eligible historical facts and all 75 original runtime pins.
- [x] Distinguish this natural geometry-deferred case from a physical sensor fault and fresh numerical release; record three explicitly unclocked native fields, assessment versus observation clocks and the complete-field journal acquisition correction.
- [ ] Investigate/bind the available OpenHAB native observation clocks independently of forecast preparation, then implement and qualify fresh capable-domain forecast releases through the existing owner/cadence with frozen inputs/model selections, original deadlines, no provider recollection and no inference in readers. Complete all remaining normative requirements rather than closing them from source-only operation.
- [x] Audit original indoor/north-wall/outdoor queries against restricted read-only OpenHAB persistence: all ten rows per stream match. Preserve actual receipt/storage clocks and prove that the native source schema lacks physical measurement timestamps; do not invent event times or call the sensors failed.
- [x] Refresh eight private requirement/owner/handoff/model/resource records with scoped natural geometry-deferred publication evidence, keeping original report bytes and independent numerical/physical-fault gates open.
- [x] Reproduce swallowed publication-guard refusal in the dependency graph, separate guard exceptions from model unavailability, and verify 93 affected checks plus two guard-error subtests. Preserve independent-domain continuation on a real model failure.
- [ ] Cold-package and qualify the graph guard repair with the next sole-owner publisher change; source tests do not establish deployment or natural operation. Freeze independent weather inputs/authority before the issue and remove unnecessary thermal-geometry dependency without backdating mutable selections or rerunning source collection.

## Independent weather intake and preparation

- [x] Implement and source-verify pre-issue freezing of the selected native near parent, original extended source, existing measurement context and registered model/configuration/runtime authority, without a completed thermal plan or model execution. Preserve original cutoff, missing-context semantics and the existing private weather-original byte bound; actual retention remains a separate integration gate.
- [x] Implement and source-verify weather preparation from that frozen capsule through the existing registered-model owner, prohibiting later archive selection/source acquisition and retaining model/admission/refusal checks. Pass 31 core, 18 owner/selection and 27 presentation/parity checks, including exact default-versus-frozen numerical products and repeated-call identity/clocks. Preserve the terminal combined-run timeout without raising its 90-second limit.
- [x] Isolate writer 5550c8d from the deployed 60caccab baseline, qualify its eight-file scope and 2,925 immutable pins, and pass 116 cold-package checks plus two subtests. Validate an unselected PV component profile with only its graph-runtime pin changed and actual fitted model/prior profile preserved. Read back unchanged live writer/native selections, identify the separately required weather runtime configuration update and refresh eight handoff records without treating source qualification as activation.
- [ ] Integrate capsule retention, original snapshot/receipt binding, weather-original replay and one partial bundle into the existing sole writer and cadence. Keep fast physical updates independent; preserve per-product missing dependencies, original deadlines and expiry, quota/lease/recovery and no reader inference.
- [ ] Cold-qualify compatible source/profile/configuration pins with fitted artifacts unchanged; verify private genuine-input flow, paired recovery and ordinary partial publication before declaring deployment or full-plan acceptance.

## Independent weather retained custody

- [x] Implement/source-verify pre-issue retention through the shared store's existing lock/quota, bind actual file/readback clocks and reject late completion or changed/missing originals without renewing source clocks or publishing a forecast pointer. Actual coordinator integration remains separate.
- [x] Implement/source-verify explicit weather-original v2 and storage-capsule v3 dispatch binding the source receipt, original typed snapshot, original receipt-based model context and retained frozen inputs. Preserve old original/storage formats and archive dependency resolution under existing bounds.
- [x] Pass 15 new and 30 legacy custody/archive cases: private partial-state readback/confirmation, lossless original recovery, explicit numerical replay, quota/guard/provenance and real filesystem clock checks, missing/unused context and later-snapshot continuity. Bind a retained actual outdoor query without reissuing it, and verify literal Python partial-state acceptance/expiry with the unchanged selected UI parser. Keep these scopes distinct from genuine as-issued flow and production operation.
- [ ] Wire the qualified capture/retention/preparation/publication phases into the existing coordinator, with original decoder/stage qualification, pre-issue opportunity, per-capable-domain output, coalescing/lease/recovery and unchanged resource/cadence/actuation limits. Complete all remaining full-plan gates.

## Independent energy inputs for the shared coordinator

- [x] Separate retained power/configuration interpretation from the thermal descendant, preserve original source clocks and explicit producer qualification, and verify private v8 restoration plus exact existing energy/storage-input and power-flow parity. Pass 44 source/power checks under the original resource profile.
- [x] Add the independent selected-owner adapter using existing admitted demand, component PV and profiled-storage kernels. Verify capable demand without geometry, capable PV without demand, explicit unsupported/invalid-source reasons, original expired-model fallback, one owner issue, exact kernel parity and numerical reuse across snapshot metadata updates. Pass 27 selected-component checks and 46 configuration/load-admission checks; retain failed iterations and correct the old synthetic fixture's missing horizon without changing production contracts.
- [x] Implement/source-verify common public snapshot and partial-bundle composition for independent energy outputs, optional selected weather with the same native parent, established product semantics/units, original completion clocks and independent model expiry. Pass 25 independent cases, eight legacy cycle cases and 28 existing weather/component cases plus 14 subtests; verify literal generated energy and weather/PV states with the actual selected UI parser/selectors, without claiming live publication or numerical-original replay.
- [x] Implement/source-verify independent selected-node fault isolation while preserving the existing complete receipt API. Verify PV/demand/storage/diagnostic failures through actual kernels and common bundles; latch owner verification refusals so one-shot guard failures inside callbacks cannot become partial output. Reproduce both wrong partial results with latching deliberately disabled, then verify original exception identity, no unsafe cache admission and fresh-owner recovery. Pass 34 independent, 24 legacy and 18 graph/native/thermal cases plus two subtests under unchanged limits.
- [x] Wire a common guarded forecast opportunity/cache into the existing writer, independent of the PV specialist. Verify admitted demand survives an explicitly missing PV owner, selected specialists share one cache, original deadlines/guards remain active inside kernels, and optional weather cannot absorb a shared source refusal. Pass 41 independent/common, 35 writer and 32 handoff/graph cases plus two subtests; preserve no inference in source-only intake and the initial ordering failure. Deployment and independent-intake numerical publication remain unqualified.
- [x] Wire opt-in pre-issue input capture into the existing writer/intake lease before original decoder qualification. Bind selected native deployment/cycle/configuration bytes, reuse the configured archive, and retain original cycle, optional selected model/runtime and literal geometry bytes in the existing blob store/lock/quota; avoid weather-source duplication and preserve missing-specialist/source-only behavior. Pass 138 distinct source/custody/archive/decoder checks, including actual writer control flow and both real-filesystem-clock acceptance/backdating refusal. Keep the synthetic native admission boundary, capture-only scope, failed iterations, unchanged limits and non-deployment explicit.
- [ ] Complete post-qualification numerical preparation, original numerical-input/output custody/replay and partial-bundle publication in the sole coordinator. Qualify genuine pre-issue authority capture, capacity/deadlines, domain failure isolation, leases/recovery, compatible cold packages/configurations and natural operation. Source adapters and capture-only software checks do not complete S08 or the full plan.
- [x] Source-qualify the opt-in preparation phase against original source qualification, physical-first publication, captured-owner/kernel parity, original archive exclusion, repeat-call clocks and both weather-owner verification refusal layers, including the frozen source-reader callback. Preserve synthetic native admission/clock boundaries and actual decoder/kernel/storage execution. See subsequent numerical custody/publication work and the remaining genuine-operation gates below; neither opt-in is selected in production.
- [x] Implement/source-test numerical-original custody in the existing blob bucket/quota/lock, explicit state/input/weather dependencies, and opt-in capable partial publication after physical facts. Verify missing-original/quota/predecessor/interruption behavior, recovery without inference, detached original-file/fresh-cache energy replay and optional registered-weather replay. Keep original execution-clock validation separate from replay, synthetic admission separate from genuine operation, and deployment/scientific/full-plan acceptance open.
- [ ] Cold-package the complete independent publisher with genuinely compatible source/profile/weather authority, qualify actual pre-issue capture, partial publication and original replay within unchanged resources/capacity, then complete ordinary missing-source operation and paired recovery. Complete all remaining S00–S22/Q01–Q34/G0–G7/H01–H06 requirements.
- [x] Implement/source-verify durable pre-issue receipts and exact-opportunity restart/coalescing through the existing owner/lock/quota. Requalify original decoder/selection under the original deadline, restore PV/weather expiry guards, recover retained outputs without inference and refuse unknown-execution recomputation or newer-source takeover. Verify an actual interrupted interpreter and a separate recovery interpreter, alongside synthetic-admission/clock boundaries and real filesystem-clock cases. Preserve the original common-opportunity tests after correcting a test-name collision. This does not establish genuine as-issued/ordinary lifecycle acceptance.
- [ ] Qualify the durable phase records and head against actual source/profile/weather release authority, storage/count/disk/deadline capacity and complete consumer/retention ownership; perform genuine restart, paired rollback and ordinary publication observations under unchanged limits. Complete every remaining full-plan requirement before declaring S08/S21 or the revision-4 handoff complete.

## Healthy preissue source custody and admitted load continuity

- [x] Reproduce failure-only source-handoff retention despite healthy preissue native collection. Retain the same once-only collection before prediction, with local retention failure and cached failure/deferral routing. Verify 90 integrated coordinator/handoff checks, 80 deployment checks and 62 installer/rollback checks.
- [x] Stage/select native source d2d5ca4 through the existing source-only workflow with 479 sources, unchanged model/configuration/receipt, 81 protected files, 19 native runtime files and 46 historical score stages. Preserve unscoped refusal, waiting timeout and independently verified cancellation/recovery attempts; use the original 600-second activation orchestration bound while retaining runtime-qualifier and production caps.
- [x] Preserve ordinary learner source continuity and observe the first healthy 17:25:15 issue: collection/retention at 17:25:08 and successful native completion. Retain new ordinary handoffs without extra collection or equipment operation.
- [x] Qualify genuine private independent PV preparation at 17:35:15: actual preissue retained inputs at 17:35:09, private numerical publication at 17:35:21, exact original numerical replay and unchanged protected model/configuration. Record unavailable load/storage/weather/thermal rather than claiming complete domain independence.
- [x] Verify actual baseline/candidate weather numerical parity against the same retained issue with all eight real registered models; preserve release approval and selection as separate pending gates.
- [x] Reproduce the legacy newer-physical/older-input composition gap, preserve the latest physical snapshot and original forecast inputs, distinguish publisher/snapshot producers, and pass 19 real publication/clock/predecessor checks. Temporarily restore completed-input writer mode without changing sources/models/profiles/timers/limits; verify full ordinary 17:35:15 production publication at 17:36:12.
- [x] Identify the sole actual load-admission mismatch introduced by adding 72-hour projection to the admitted 24-hour kernel. Restore the original kernel bytes, retain the conditional extension separately, and verify the actual original admission/24 demand points without changing admission clocks or models. Pass 103 affected model/horizon/custody/cold-replay/outcome/dispatch checks.
- [ ] Refresh and cold-qualify the focused writer/profile with the composition and load-kernel corrections; verify new genuine PV/load/storage and weather/thermal opportunities. Restore the early physical lane only after qualified migration, and finish actual restart/capacity/retention/ownership/scenario/learning/consumer-retirement gates plus every remaining revision-4 requirement.

Details and immutable evidence references are in `healthy-preissue-handoff.md`
and `admitted-load-kernel-continuity.md`. These advance the full original plan;
they do not close S07/S08/S21/S22 or substitute private/counterfactual checks for
operational, scientific or physical qualification.

## Genuine independent energy and shared storage-grid correction

- [x] Refresh an isolated focused writer from the verified composition/load changes, preserve every prior cold-package source pin and qualify the existing fitted PV artifact through a runtime-only private profile update. Preserve the native owner/learner, production writer, UI, model/admission bytes, timers, limits and 31-entry producer registry.
- [x] Observe genuine 17:55:15 PV/demand publication and exact replay, plus a real fresh process that coalesces the committed issue with no forecast kernel calls or state/checkpoint changes. Retain the explicit storage refusal instead of promoting the partial path.
- [x] Trace that refusal through the original immutable runtime and reproduce the second-15 calendar/elapsed-hour mismatch. Reuse the existing energy-preserving splitter for constant/profiled/raw storage, preserving PV values, the 576-step bound and closed-step/domain failure contracts. Verify the changed adapter on the actual retained facts as a separately labelled counterfactual.
- [x] Sign/package focused source 1439eb6 with 2,953 source pins and unchanged fitted artifact, and qualify genuine 18:10:15 PV/demand/storage publication from preissue-retained inputs. Retain all five actual products, original numerical replay, real fresh-process coalescing and actual deployed-UI parser acceptance.
- [x] Pass 170 affected cold-package checks across legacy worker/publication, numerical originals, checkpoint/recovery and storage/independence/horizon groups; preserve earlier failures and exact source/model/profile/index evidence separately.
- [x] Implement and qualify the released-weather-owner/coordinator boundary described in `weather-coordinator-runtime-boundary.md`, preserving actual original model/runtime/gate authority without constructor bypass or copied approval claims.
- [ ] Complete independent thermal preparation, genuine interruption/recovery and paired operational migration, sustained capacity and complete ownership/retention, scenarios/advice/learning/consumer retirement, and all remaining full revision-4 acceptance/handoff requirements. The independent writer is not operationally selected; production remains on the documented temporary completed-input mode.

## Genuine independent weather/energy custody and recovery

- [x] Preserve the released weather owner byte-for-byte; construct the real coordinated owner against unchanged configuration, release gates and eight registered models.
- [x] Reuse validated input decoding within the original intake lease while re-reading actual bytes/signatures on every access; verify genuine preissue checkpoint retention.
- [x] Replace per-point systemctl subprocesses with fresh read-only unit-property queries; latch changed ownership/disconnection and preserve all original limits.
- [x] Pass 84 affected source and cold-package reader/worker/intake checks plus 19 source restart/opportunity checks; verify actual live reader parity and descriptor cleanup.
- [x] Observe the genuine 19:25 issue publishing five energy products and ten weather days privately; verify fresh-process coalescing, exact separate numerical replay and deployed parser acceptance.
- [x] Kill the actual private 19:40 child after durable preparation and before forecast publication; restore the exact retained forecast/physical snapshot with zero calls to ten monitored numerical kernels; verify exact cold replay and deployed parser acceptance.
- [ ] Provide sustained resource/recovery headroom and complete capacity, retention and ownership qualification.
- [ ] Integrate independent thermal preparation with the existing selected model and original inputs, then complete the full graph/migration and all remaining revision-4 acceptance work.

Evidence and distinctions are in `weather-energy-private-qualification-2026-11-02.md`.
The successful kill/recovery harness used 89.593 of its original 90 seconds; it is
one successful sample, not sustained resource acceptance. Earlier refused and
timed-out attempts remain retained. Production is unchanged, the registry's final
slot is unused, and none of the complete S00–S22 task boxes is closed by this slice.

## Qualified input bindings and measured recovery headroom

- [x] Retain immutable input paths/signatures after original byte validation; keep fresh live source, runtime, ownership, inode/size/mtime/ctime and deadline checks at each point.
- [x] Pass 12 preparation plus 19 restart/opportunity source checks, including defensive reference copies, changed/replaced inputs and nested weather changes; pass all 12 affected cases cold.
- [x] Measure the actual retained-capsule metadata portion with identical 400 signature checks per branch: about 2.038 ms to 0.0122 ms per point, excluding unchanged source/runtime/ownership checks.
- [x] Qualify genuine 19:55 publication/reuse/replay/parser acceptance and 20:00 actual process-kill recovery with exact original forecast/fact/file preservation and zero monitored numerical calls; verify separate replay/parser acceptance of recovery.
- [x] Preserve previous packages/models, main index, live selections, original limits and registry count; keep this package privately unselected.
- [ ] Qualify sustained headroom/capacity/retention/full ownership and complete independent thermal intake plus every remaining original revision-4 gate.

The observed recovery harness improved from 89.593 to 84.384 seconds in these
samples under the same 90-second cap. This does not close sustained resource
acceptance. See `qualified-input-bindings-design.md` and the source audit in
`independent-thermal-intake-design.md`; the latter is design, not implemented
thermal preparation. The full S00–S22 / Q01–Q34 / G0–G7 / H01–H06 goal stays active.

## Independent thermal original-input primitive

- [x] Implement an explicit immutable thermal input capsule over the genuine serving model, original inputs, geometry, monitoring and optional weather conditioning, without invoking a thermal prediction kernel.
- [x] Retain segmented manifests and every original segment as separate immutable buffers; preserve compressed-v2 input support, original source limits, context/selected-grid replay and fresh original dependency checks. Do not inflate source bytes into the metadata JSON.
- [x] Pass 22 focused/new/native-serving/segmented-binding checks with explicitly synthetic admission/query timing fixtures; preserve the initial callback mismatch and subsequent correction as development evidence.
- [x] Replay the fixed original 20:15:15 UTC production query: manifest plus two segments, 636,926 bytes, exact three-role grid equality and unchanged original files. Keep this source compatibility check separate from model authority, preissue capture and publication qualification.
- [ ] Integrate durable thermal buffers and all references into existing quota/retention accounting, version common intake, construct the original owner in its admitted source context and qualify exact numerical/common-bundle/restart behavior plus genuine preissue operation before production selection.

This input primitive does not complete independent thermal preparation or the
common collector migration. Existing source/profile/model/live selections remain
unchanged. Continue S00–S22 / Q01–Q34 / G0–G7 / H01–H06 in full.

## Durable thermal input storage in the common archive owner

- [x] Extend the existing input-storage owner and byte format to retain thermal query buffers/capsules in the same blob directory under the original publication lock, complete byte quota and object ceiling. Admit every additional blob before the first immutable write; return the receipt after readback, with no current-pointer publication.
- [x] Restore the original byte buffers and exact frozen capsule without current query files; bind complete original inventory, digest/signature identities, original input ID and preissue receipt time. Recheck terminal signatures after callbacks and preserve separate genuine model/dependency obligations for computation.
- [x] Verify interruption/expiry recovery, immutable reuse, count/byte exhaustion, five original archive buckets plus checkpoint/interrupted objects, lock contention, changed/missing/replaced sources, resealed references and callback mutation. Preserve original weather/forecast encoding and actual filesystem birth rejection.
- [x] Pass all 65 final storage, existing forecast-intake and thermal-input checks under the unchanged 90-second/768-MiB/24-task job profile: `artifacts/shared-thermal-intake-20261102T2018.local/thermal-storage-boundary-tests.log`. Synthetic fixture admission/query clocks remain explicitly labeled; the filesystem birth-validator check uses actual file times.
- [x] Consolidate storage in `household.weather_originals` instead of adding a production module. Verify the selected native stage remains 479 sources with a 480 cap; record that the integration tree has 554 included Python sources and still requires component-authority/package reconciliation, not a larger limit.
- [ ] Bind versioned common-intake thermal references/qualification and complete dependency retention roots; connect the actual admitted original kernel, qualify coherent output and restart behavior, and observe genuine preissue operation before selecting a producer. Finish every remaining revision-4 requirement.

No production source/model selection, training, equipment action or quota/limit
increase follows from these storage tests. The full goal stays active.

## Common thermal intake parents and live constructor qualification

- [x] Add explicit frozen common-intake v2 with thermal retention; preserve original v1 bytes/readers and require matching common snapshot, original power receipt, issue, native producer stage/deployment, literal original forcing and causal capture/readback clocks.
- [x] Validate original thermal children on retain/read, including within the parent read cache; include every thermal capsule/query blob in the already-qualified per-point fresh signature checks. Keep model/publication authority separate.
- [x] Pass 57 final thermal/common-input, original capture, preparation and restart checks under unchanged limits, including the admitted weather-parent path and refusal before kernels when a bound thermal owner is unconnected. Preserve the initial fixture chronology refusal; construct all final synthetic weather training/admission sources on a compatible later timeline without bypassing gates.
- [x] Construct/read/verify the actual selected native serving model in both the pinned original runtime and the current common coordinator context. Retain unchanged original model/runtime/stage/interpreter evidence; execute no forecast, new admission, publication, training or unit selection.
- [ ] Connect the original public thermal builder through the genuine owner into the common graph, bundle/original-output/restart contracts and cold package; complete actual preissue source capture, numerical parity/publication/fault qualification, common collector/history ownership, retention/capacity and every remaining original plan gate.

Parent linkage and constructor qualification do not complete independent thermal
preparation, scientific/physical qualification or full S00–S22 / Q01–Q34 /
G0–G7 / H01–H06 rollout. The full objective remains active.

## Common thermal numerical output, custody and recovery

- [x] Invoke the genuine original thermal serving constructor/public builder through a consumer-qualified common DAG node. Bind the original model/input/adapter execution identities and fresh per-point source checks; retain one opportunity and refuse retry of started failed execution.
- [x] Add explicit thermal result/common preparation v2, hallway-air and mass-proxy model-state products, completion/parent/runtime identities, and correct thermal-only model-execution reporting. Preserve v1 originals and isolate local specialist arithmetic failures from fatal source/model/deadline refusals.
- [x] Retain/read/publish complete original results without inference; restore a prepared checkpoint with exact results and original runtime, and refuse unknown started execution. Extend complete archive edges for thermal inputs, model/conditioning originals and execution sources without new quota/buckets.
- [x] Pass twelve native graph/recovery cases, 44 original/catalog regressions, 31 targeted integration cases, fifteen consumer/energy/weather restart cases and three coupled weather/thermal cases under original bounds. These groups overlap. Keep synthetic admission/observation/fault scopes separate from genuine runtime evidence.
- [x] Replay the fixed actual conditioned/segmented native capture through its genuine original runtime, obtaining identical full capture bytes and unchanged files. Preserve the common-context conditioning-runtime refusal and identify the single provider-source difference; verify all 25 original conditioning points decode identically under the current recipe without rewriting the old context or granting a new selection.
- [ ] Qualify fresh common conditioning/source configuration and genuine raw preissue collector capture; cold-package exact complete graph/output/replay/restart, observe genuine private publication/process kill and sustained capacity, and finish all remaining original S00–S22 / Q01–Q34 / G0–G7 / H01–H06 gates before operational selection or completion.

The implemented node does not close input acquisition, actual deployment,
scientific/physical qualification, collector retirement or full-plan acceptance.
The active objective remains the complete revision-4 plan.

## Shared raw thermal collection and measured point reuse

- [x] Derive bounded current-temperature source packets from the complete existing segmented query, preserving original raw snapshots, carry rows, barriers, policy/epochs and receipt clocks. Require exact agreement with the original full-history codec for all three roles; do not substitute latent model mass for measured mass.
- [x] Add one-shot raw native collection with sticky failure and a deadline tightened to the physical collector's nonrenewable lease. Preserve original source/lock guards, request count, pacing and backend source bytes. Expose detached raw inputs for subsequent common intake.
- [x] Allow the existing common collector to consume this supplied reader while preserving its default reader and original power receipt/replay contracts. Verify all three requests use one cutoff and do not open the duplicate native database connection.
- [x] Pass 46 raw-collection/common-collector/thermal-input checks, then 29 collector checks including the added supplied-reader integration (overlapping groups), under original 90-second/768-MiB/24-task bounds. Retain the initial synthetic out-of-range fixture failure and correction.
- [x] Project the actual retained 20:15:15 native capture's three-file, 636,926-byte query into three approximately 23-KB point packets. Verify exact original selected receipts, unchanged files, no SQL or forecast execution, and 1.325-second projection. This is retrospective compatibility, not genuine fresh preissue acquisition or model qualification.
- [ ] Connect this adapter to the common preissue coordinator, select one original weather forcing for all specialists, qualify fresh conditioning and actual capture/publication/recovery, and complete the remaining full revision-4 requirements before operational selection.

Evidence: `artifacts/shared-raw-thermal-collector-20261102T2220.local/`.
The initial retrospective report serialization failure and partial JSON remain
retained; `RETAINED_POINT_PROJECTION_FINAL.json` is the completed result. Production
selections, original native source files, limits and main checkout index are
unchanged. No original S00–S22 or acceptance gate is closed by this slice.

## Common preissue raw thermal orchestration

- [x] Add common raw collection under the existing physical observation alarm and nonrenewable lease, feeding the shared native reader into the existing source collector and exposing the same raw inputs for forecast intake.
- [x] Bind raw thermal inputs, genuine serving model, prepared geometry, monitoring and optional conditioning to the newly constructed common snapshot and original power receipt; retain complete thermal children before the versioned common intake. No numerical model executes during capture.
- [x] When supplied raw thermal sources are present, reuse their exact native weather forcing in selected intake instead of reselecting from the archive; preserve native site/issue/available checks, optional specialist selection and original v1 behavior.
- [x] Pass 30 initial orchestration/original-intake checks under original job bounds. Both compressed and segmented original profiles retain/read correctly; invalid source/model/forcing/clock selections expose no forecast intake or current pointer. Admission/observation timing is synthetic in these fixtures.
- [ ] Qualify genuine common preissue acquisition and fresh conditioning, cold-package full graph/replay/recovery, migrate actual operational ownership, and finish every remaining original revision-4 requirement.

Evidence: `artifacts/shared-common-thermal-capture-20261102T2230.local/initial-tests.log`.
These checks do not establish live capture, numerical parity, production selection
or complete shared ownership. Full S00–S22 / Q01–Q34 / G0–G7 / H01–H06 remain active.

- Additional verification: 25 common capture/restart/deadline checks passed.
  The all-in-one thermal group exceeded its original 90-second cap; split runs
  passed five original graph/publication/conditioned/segmented cases and eight
  authority/recovery/fault cases. No cap was raised and the timed-out log remains.
- The first actual 22:35:15 private capture was refused at the original
  10-second common source lease, with no forecast or live configuration change.
  The new point adapter had passed the full parent source/lock callback directly
  into every original codec scalar check. Reuse the original `_SegmentedGuard`
  cadence and original binding reader: every point retains local expiry, full
  checks occur at least every 64 calls/5 ms, None-returning guards remain
  unbatched, and terminal file custody follows the last callback. Twenty-one
  raw/common capture checks pass after this correction; separately verify
  terminal expiry/mutation and repeat genuine acquisition before claiming it.

- [x] Pass all 13 final raw collector/custody checks and three coupled
  weather/thermal cases. Preserve all earlier refused/timed-out evidence.
- [x] Observe actual common raw collection within the original ten-second lease
  and fresh current-runtime conditioning with 25 confirmed production points in
  two subsequent private attempts. Preserve zero native kernel calls with
  positive monitoring controls and actual preissue source clocks.
- [ ] Complete genuine capsule/readback qualification: both attempts refused
  their unchanged 25-second private lifetime at final readback, despite retaining
  original thermal/common input objects. No successful complete capture is claimed.
- [ ] Version and qualify earlier history/thermal versus late short-lived power
  cutoffs. The actual early inverter receipt expires before issue; a successful
  early capture alone would not qualify the full energy graph. Preserve all
  original TTLs, source authority and decoder/replay gates; finish the original
  full plan and operational migration.

See `common-thermal-capture-qualification-2026-11-02.md` for exact source/test/live
distinctions and evidence paths. Production remains unchanged by this slice.

## Earlier raw temperature history and later power acquisition

- [x] Add an explicit earlier native cutoff to the existing acquisition path.
  Original v1 packets already contain target/assessment clocks and the original
  decoder already assesses those earlier packets against a later snapshot;
  preserve that schema/decoder and require a causal separation within the
  existing skew policy, capped at 60 seconds. Default acquisition is unchanged.
- [x] Detach completed shared raw acquisition into immutable retained data with
  fresh complete query/configuration custody on every later access. Do not
  renew or call the expired backend/SQL budget, or select another forecast.
- [x] Split common acquisition into explicit earlier thermal and later physical
  phases, each within its existing ten-second observation alarm/nonrenewable
  lease and the caller's unchanged overall opportunity. Preserve raw measured
  versus latent mass, hardware epochs, NULL barriers and actual expiry clocks.
- [x] Propagate a numeric issue/outer budget from common intake into the original
  segmented factory cadence; keep None-returning direct factory guards unbatched.
  Preserve final callbacks before terminal source/config fingerprints.
- [x] Pass 86 collection/power/replay/intake checks, 44 thermal input/intake guard
  checks and 45 final staged custody/collector/alarm checks (overlapping groups)
  under original limits. Retain initial mismatched-epoch and configuration-parent
  failures; fix fixtures and restrict query-directory mode checks to query files.
- [ ] Qualify actual staged raw capture, late power freshness and complete
  preissue readback; reconcile changed physical decoder source authority in the
  cold package, then complete full graph/parity/recovery/capacity/retention,
  operational migration and all original revision-4 gates.

Evidence: `artifacts/shared-staged-capture-20261102T2255.local/`. These source tests
do not establish genuine operation, numerical parity or production deployment.
Full S00–S22 / Q01–Q34 / G0–G7 / H01–H06 remain the objective.

- [x] Observe genuine 23:05:15 staged input capture/readback: one shared history
  query, zero legacy point queries and zero native forecast calls, with a
  positive control; preserve the expired original query budget at late capture.
  Verify the late inverter receipt remains valid at issue, original source
  clocks and 25 confirmed conditioning points, and complete retention before
  issue. Record 9.828-second early phase and 0.843-second late phase under the
  original ten-second allowances; do not call this sustained capacity acceptance.
- [x] Verify the original selected native model constructs with unchanged
  artifact/scientific runtime; record the 71-source physical decoder's nine
  differences from the retained selected source stage and preserve its pending
  admission status. Fourteen intake/numeric-budget checks pass separately.
- [ ] Reconcile/admit actual physical decoder sources, cold-package and qualify
  the entire graph's genuine publication/replay/interruption recovery, establish
  sustained headroom/retention and migrate/retire operational ownership. Complete
  every remaining original revision-4 requirement.

Exact source/test/live distinctions and limits are in
`staged-acquisition-qualification-2026-11-02.md`. Production is unchanged.

## Reconciled original decoder source stage

- [x] Reconcile only actual decoder/cutoff-reader/registry differences in a new
  isolated worktree based on the selected native source. Preserve every fitted
  and native scientific source and the original 479/480 source capacity.
- [x] Match all 71 physical decoder entries to the common collector and replay
  the actual retained original receipt exactly in both source contexts. Preserve
  the initial registry refusal rather than rebasing old source evidence.
- [x] Pass all 84 producer-role contracts and 26 shared-consumer handoff cases in
  their real separate source contexts. Retain inherited-mode and missing-consumer
  initial failures; do not add absent shared-consumer modules to the producer.
- [x] Prepare/verify immutable stage b788670, its same-model service-family
  metadata, actual interpreter and geometry libraries; preserve 47 historical
  scoring stages, all model/config/receipt bytes and existing limits. Leave all
  live selections and the calibrated producer registry unchanged.
- [x] Acquire a genuine new-stage private physical receipt with one shared
  current-point query; accept the genuine serving constructor and sealed
  original-process replay gate against the new stage's actual 71-source decoder.
  Preserve handoff/revision binding and exact receipt bytes, with no fit,
  numerical forecast, equipment action or original-receipt relabelling.
- [ ] Reconcile the complete shared-writer cold package, qualify combined
  full-history/all-domain graph publication/replay/interruption recovery and
  sustained headroom/retention, then complete operational migration and every
  remaining original revision-4 requirement.

Source and evidence scope: `decoder-stage-qualification-2026-11-02.md` and
`artifacts/shared-decoder-reconciliation-20261102T2310.local/`.
The stage is unselected. This does not close any complete S00–S22 or acceptance
gate; the full goal remains active.

## Complete writer and genuine combined-input qualification

- [x] Compose the complete integration writer with the original weather admission
  source closure, preserve the live UTC timer overrides and original scientific
  models/gates, and qualify actual weather/PV/native constructors separately.
- [x] Pass direct cold-package thermal recovery, coupled weather/thermal and
  archive/ownership/storage checks under unchanged resource allowances. Keep
  synthetic source checks distinct from actual publication and deployment.
- [x] Retain genuine all-domain 00:25:15 inputs before issue with one shared
  history query and no native inference. Inspect the failed private preparation's
  durable `preparing` checkpoint and forbid recomputation of that issue.
- [ ] Qualify a fresh immediately orchestrated complete graph, exact replay and
  interruption recovery; establish sustained capacity/retention and complete
  operational consolidation plus all original revision-4 requirements.

Evidence, limitations and the retained failure are described in
`full-writer-qualification-2026-11-02.md`.

## Existing-driver physical capture boundary

- [x] Replace the private-only late point collector operation with an opt-in
  entry point in the existing selected native driver. Require original stage,
  deployment, revision, config, current issue, stream/policy/epoch and file custody;
  keep the original ten-second allowance and reply bound and exclude forecasting.
- [x] Verify actual original collector reuse of measured temperature points and
  late power without another history query, request/cutoff/custody refusal cases,
  driver dispatch and unchanged cycle behavior: 64 focused and 128 existing checks.
- [ ] Complete final deadline/reply regressions, same-model immutable staging and
  genuine CLI acquisition/decoder replay; wire the complete raw capture into the
  existing coordinator and qualify actual operation, consumers and rollback.
  Retire duplicate numerical producers and complete the entire original plan.

See `operational-common-capture-2026-11-03.md`. The entry point is source work;
no operational selection, model admission or equipment action is implied.

- [x] Pass final driver deadline/reply checks and 66 checks in the actual native
  source context, with original producer-only fixtures; verify the 16 point
  cases separately in integration and retain all initial failures.
- [x] Prepare an unselected same-model 479/480-source stage and its original
  family/interpreter metadata, preserving protected/scientific bytes, model,
  receipt, configuration, historical scoring stages and live selections.
- [x] Observe the actual selected-stage physical-only CLI reuse genuine earlier
  points, retain late inverter validity at issue, exit 0 within ten seconds and
  make zero forecast/publication/temperature-query calls with a positive control.
- [x] Diagnose the original harness's file-backed-handle error using immutable
  original bytes; preserve its refusal and the later missing-interpreter refusal.
  Independently replay the actual receipt through all 71 original source pins
  after family preparation, with no reacquisition, changed clocks/files or live
  replay grant. Retain machine-readable qualification and original evidence.
- [ ] Wire the full qualified raw acquisition/preparation into the operational
  coordinator, preserve automatic source/model selection and all original gates,
  qualify normal execution, projections, horizon/scenario/advice/learning/retention
  behavior and rollback, retire duplicate numerical producers, and satisfy every
  remaining original acceptance criterion.

- [x] Reproduce missing numeric deadline propagation through the actual segmented
  builder; retain the failing regression and implement the original source/issue
  budget in the common thermal adapter. Pass eighteen preparation/replay/recovery
  cases in resource-bounded groups; cold-package the complete writer and accept
  its actual original model/decoder constructors.
- [x] Observe a fresh immediate 00:45:15 acquisition/preparation attempt; retain
  its exact source-deadline refusal and verify zero native kernel entries. Show
  why numeric propagation alone does not resolve expensive nested callbacks.
- [x] Measure actual custody callback cost and implement original byte validation
  followed by fresh immutable-file identities in the consumer. Pass 57 source
  custody/handoff/intake cases, preserve initial failures and clocks, and measure
  static callback cost without requalifying expired inputs.
- [ ] Complete affected preparation/recovery qualification for the custody
  change, cold-package it, and qualify a genuinely fresh complete graph and its
  independent numerical replay/real process interruption. Establish sustained
  acquisition/numerical headroom and retention, then finish the complete original
  operational consolidation, learning, reporting and retirement requirements.

- [x] Cold-qualify the fresh source-custody writer and observe a genuine private
  PV/storage/weather publication. Diagnose the independently expired thermal
  initial receipt; preserve its unavailable status and already-executed issue.
- [x] Implement earliest-expiry thermal preparation and an actual immutable
  internal domain handoff under the existing lock/bucket/quota. Preserve original
  source expiry checks at handoff and first product-availability clocks through
  later combined assembly; retain historical v1 numerical replay.
- [x] Verify handoff/recovery, source-expiry/guards, coupled-domain and
  original-record/energy/catalog behavior in bounded synthetic groups, retaining
  initial failures. Record the new parent→result→input-capsule dependency edges.
- [ ] Cold-package the domain handoff and qualify a genuinely complete fresh
  combined publication, independent original numerical replay, real process kill
  recovery and deployed UI parsing. Complete sustained resource/retention and
  operational ownership migration plus all original revision-4 requirements.

## Complete private graph qualification and acquisition headroom

- [x] Cold-package the domain handoff, observe a genuine complete private
  weather/PV/demand/storage/thermal publication, independently replay all numerical
  domains and verify acceptance by the actual selected UI parser. Preserve actual
  source, computation, early domain handoff, declared publication and observed
  completion clocks separately.
- [x] Retain the real interruption harness setup refusal and subsequent fresh
  acquisition deadline refusal; neither reached a process-kill qualification.
- [x] Reuse the original native publisher's pinned decoding scope during common
  acquisition and bounded retained-input decoding without caching actual reads
  or freshness. Verify 24 collector and 49 thermal-storage/intake checks.
- [ ] Complete affected recovery checks, cold-package the revised collector,
  measure genuine sustained acquisition/numerical headroom and qualify an actual
  complete-graph process interruption/recovery on a fresh issue. Finish operational
  migration, retention, learning, retirement and all original revision-4 gates.

The earlier combined handoff gate stays open because real interruption recovery,
sustained capacity, retention and operational migration are not yet proven. See
`full-writer-qualification-2026-11-02.md` and the machine-readable
`reports/shared-household-state/FULL_GRAPH_INTAKE_QUALIFICATION.json`.

## Genuine full-graph interruption recovery and repeated headroom

- [x] Pass all 14 affected handoff/recovery and seven coupled/publication cases,
  strict OpenSpec validation, complete cold packaging, original constructors and
  four cold coupled/publication cases under unchanged limits.
- [x] Observe two fresh complete private graph issues with original history
  acquisition at 4.388/4.365 seconds of ten, one history query and no inference
  during acquisition. Preserve expired query budgets, source clocks and preissue
  retention; observe exactly one original native numerical call per graph.
- [x] Kill an actual live private writer at its durable prepared checkpoint,
  observe SIGKILL return -9, recover the exact original forecast/snapshot without
  inference and preserve all immutable original files within existing limits.
- [x] Independently replay the recovered all-domain numerical output exactly,
  verify the actual deployed UI parser and observe a separate ordinary complete
  publication. Seal machine-readable v2 evidence preserving the earlier case.
- [ ] Integrate this qualified raw-input path into the actual existing numerical
  coordinator and qualify normal operation, selection authority, extended
  products, publication consumers, sustained resource/retention and rollback;
  retire duplicate numerical producers and complete all remaining S00–S22 /
  Q01–Q34 / G0–G7 / H01–H06 requirements.

The earlier combined gates remain open because operational consolidation,
sustained capacity and retention are not implied by private qualification.
Source, tests, private runtime and unselected operational status are separated in
`full-writer-qualification-2026-11-02.md`.

## Raw capture in the existing coordinator

- [x] Add an explicit separate raw-capture phase to the actual existing worker,
  using its original lock, fresh selection reader, resource guard and opportunity.
  Skip completed native predictions and prohibit numerical execution in that phase.
- [x] Wire original early raw acquisition, detached query custody, late selected
  physical CLI/interpreter, actual inverter freshness, original forcing and
  selected input owners into existing handoff/capsule/checkpoint retention.
  Preserve clocks, phase limits and original-source transport cleanup ownership.
- [x] Reproduce mixed-runtime acquisition and fix it with original runtime-byte
  validation plus continuous fresh custody checks. Pass 71 focused checks, with
  separate earlier phase/raw/staged checks and retained initial failures.
- [ ] Cold-package and genuinely qualify this actual coordinator capture function
  plus numerical restore/publication/replay. Localize normal specialist/geometry
  absence, preserve selected extended products/advice/projections and integrate
  source-family/retraining/trigger ownership, sustained capacity/retention and
  complete rollback before operational selection. Finish every original gate.

- [x] Cold-package and genuinely qualify the production common capture API with
  original owners resolved once early, the actual selected-stage physical CLI,
  bounded original decoding reuse and complete capsule/checkpoint retention
  before issue. Preserve actual phase timing, source expiry and zero numerical
  calls during capture with a positive monitoring control.
- [x] Restore that exact capsule through original live-role decoder/model gates,
  publish a complete private weather/PV/load/storage/thermal graph, observe one
  original native call, independently replay all numerical values exactly and
  verify acceptance by the actual deployed UI parser. Preserve every original
  clock and private store byte; seal machine-readable current-source evidence.
- [ ] Qualify actual installed worker/service execution and current-source
  interruption/ordinary continuity; implement normal specialist/geometry
  localization and coherent common conditioning, preserve selected extended
  products/advice/projections and retraining/source-family/trigger ownership,
  finish operational retention/rollback/retirement and every original acceptance
  criterion. Earlier composite full-scope gates remain open.

## Common capture with initially absent thermal geometry

- [x] Reproduce the all-domain abort for an initially absent prepared thermal
  geometry. Localize only this exact file's initial absence; preserve failures
  for corrupt/unreadable geometry, missing dependencies, mid-read removal and
  common source/resource/clock refusals.
- [x] Reuse the genuine detached common acquisition's forcing without a second
  query/archive selection. Keep selected-site/custody/equal-forcing checks and
  version absent thermal inputs through the existing v2 contract.
- [x] Publish capable PV/load/storage with explicit thermal unavailability and
  independently replay the actual energy values. Preserve captured weather
  originals and no-actuation authority; keep synthetic admission/source fixtures
  distinct from live qualification.
- [x] Freeze signed source `5070035`; preserve all 3,100 source-file bytes while
  correcting only the disposable checkout's inherited writable modes. Pass 122
  custody/worker/checkpoint checks, 50 cold capture/publication checks, 15 cold
  thermal/recovery checks and four cold coupled/publication checks in separate
  unchanged bounded jobs. Seal exact logs, source identities and the unchanged
  main index/live selectors; retain all earlier refusals separately.
- [ ] Complete genuine current-source full and partial qualification, actual
  worker/service integration, general specialist
  localization and coherent common conditioning. Preserve selected extended
  products, advice/projections and original family/retraining/triggers; finish
  retention, rollback, retirement and the entire original revision-4 scope.

## Completed-input dispatch in the existing coordinator

- [x] Add a durable ready signal referencing the original captured checkpoint,
  under the existing archive quota and publication lock. Preserve preissue
  custody, source expiry, monotonic phase history and all immutable originals.
- [x] Move ready signalling after actual worker-lock release. Add explicit common
  numerical mode that restores completed inputs only, refuses reacquisition and
  never falls back to completed native predictions for missing/stale requests.
- [x] Reproduce a lost active-service event with installed systemd `PathChanged`.
  Verify a temporary `PathExists` signal plus conditional acknowledgement runs
  both requests and terminates without repeated activation; remove temporary
  units. Label its private files/consumer synthetic, not numerical qualification.
- [x] Acknowledge only the handled signal under the publication lock; preserve a
  newer signal, every immutable input/checkpoint and guard/mutation refusals.
  Pass 103 custody/worker/archive checks and 31 capture/numerical checks.
- [x] Freeze signed source `a795617`; pass all 134 dispatch/capture/numerical
  checks and five original thermal restore/coupled-publication cases. Seal 3,102
  source-file hashes, both installed-systemd experiments, temporary-unit cleanup
  and unchanged live selectors/main index. Keep scientific qualification,
  whole-worker execution and operational selection separate from these checks.
- [ ] Complete real common-worker capture/restore,
  admission-refusal and crash/unknown-started recovery behaviour without expanding
  retry/resource limits, family/retraining/trigger selection and exact rollback.
  Keep the new path template uninstalled until those gates and preservation of
  existing extended products/advice/projections are qualified. Finish every
  original S00–S22 / Q01–Q34 / G0–G7 / H01–H06 requirement.

## Claim common requests before resource admission

- [x] Reproduce installed-systemd repeated activation on an injected exit 75:
  five attempts reach the original start limit. Preserve that negative evidence
  and the original five-per-ten-seconds/no-restart settings.
- [x] Add an early lifecycle entry to the existing coordinator that atomically
  claims one ready signal before calling the unchanged resource launcher once.
  Preserve its original 256–768 MiB, 24-task, 90-second production bounds and
  cancellation/pressure handling; never retry a terminal result in this entry.
- [x] Pass the exact immutable checkpoint to retained-only numerical preparation.
  Keep the last request for explicit recovery, preserve newer pending signals
  and all scientific originals, and account for the request in archive custody
  and quota. Require original source/model/clock gates in the admitted worker.
- [x] Remove pre-admission numerical imports through equivalent strict private
  readers in the existing storage owner; preserve historical reader bytes and
  verify original mode/link/size/metadata semantics. Pin both new lifecycle and
  storage source dependencies; retain writable-source refusals without weakening
  source guards. Pass 123 lifecycle/worker/custody checks.
- [x] Verify actual production claim code with real temporary systemd units and
  injected refusals: two signals create two attempts, the path stays waiting,
  original inputs/settings survive and temporary units are stopped. Preserve
  the earlier pre-admission NumPy/thread-limit failure separately.
- [x] Freeze signed `520c68a` and pass 166 lifecycle/launcher/numerical checks,
  five thermal restore/coupled-publication cases and two installed-systemd
  lifecycle cases. Observe actual supervisor SIGKILL, no automatic reactivation
  after claiming and explicit recovery of the same immutable request. Preserve
  synthetic refusal/source scope and original numerical-worker kill limitations.
- [x] Seal 3,105 source hashes, unchanged original launcher/numerical-reader
  sources, strict-reader parity, original limits, cleaned temporary units and
  unchanged live selectors/main index. Keep the path template uninstalled.
- [ ] Qualify real host-resource refusal, whole numerical-worker interruption
  and normal operation, source-family/retraining/trigger selection and rollback.
  Keep
  templates uninstalled while coherent common conditioning, extended products,
  advice/projections, specialist localization, retention/retirement and every
  original revision-4 requirement remain incomplete.

## Near-first weather preparation for common thermal conditioning

- [x] Add an explicit derived evaluation slice through the original registered
  weather owner and unchanged numerical kernels. Freeze the original source,
  context, model/admission and opportunity; evaluate the near temperature
  brackets first and the remaining unique source/target points once.
- [x] Preserve the complete original production body and identity after staged
  evaluation, including overlapping profiles with the same source. Preserve the
  original default full preparation, and project an already completed prefix
  without a second inference. Latch started failures and refuse changed source
  authority, preissue execution and elapsed original opportunities.
- [x] Pass 15 source checks with real original model constructors/kernels and
  synthetic source/admission fixtures, including raw-temperature fallback,
  independent wind, original-body parity and both repeated DST hours. These
  checks are not live release or thermal-consumption qualification.
- [x] Freeze signed source `126741d`; verify 3,108 source hashes, unchanged
  original numerical/admission/resource files and live selectors/main index.
  Pass 15 cold staged-weather, 34 frozen-capture/cycle, 22 original
  custody/selection and five coupled-thermal/recovery checks in separate jobs
  under the original limits. Retain source qualification and thermal supplement
  with literal log digests; keep genuine timing and operational claims open.
- [x] Bind an explicit versioned derived weather parent into the common thermal
  rollout and independent replay, with actual postissue computation clocks.
  Verify genuine common-input temperature parity and thermal-source expiry in
  a private API run; newly computed points remain distinct from already-issued
  preissue v2 contexts. Whole-worker timing/selection gates remain open below.

## Derived common weather parent in the existing thermal owner

- [x] Reproduce the missing common parent with a real-kernel integration case.
  Add a separate derived parent carrying the actual postissue prefix clock,
  original selected model/admission/source computation and unchanged solar
  forcing policy. Reject detached clocks, sensor epochs, providers and points.
- [x] Extend the existing thermal owner with versioned v3 preparation/v4
  handoff and a common capture schema. Keep original native fitted/runtime,
  source-helper, geometry, coefficient and dynamics bytes unchanged; reuse
  genuine serving admission and source checks. Execute one original thermal
  rollout and complete remaining weather points without repeated predictions.
- [x] Bind the derived weather parent into thermal product dependencies and
  feature identity. Preserve v1/v2 preparation/handoff readers and explicit
  independent replay. Verify ordinary common publication/readback and source
  fault localization with synthetic custody and real numerical kernels.
- [x] Freeze signed `e221660` and seal 3,112 source hashes. Pass 85 cold
  integration/native/handoff/recovery/weather-custody/selection/staging checks
  in eight jobs under original limits, including resealed numerical-tampering
  refusal. Preserve the first grouped run's exit 241 and systemd's confirmed
  runtime-limit event; split groups instead of extending 90 seconds. Verify
  original numerical/admission/resource sources and live selectors/main index.
- [ ] Qualify genuine current-source prefix/thermal first availability against
  original source expiry, complete whole-worker/service/capability and normal
  source-family/retraining propagation, then rollback/retirement and every
  original S00–S22 / Q01–Q34 / G0–G7 / H01–H06 requirement. This source work
  does not qualify scientific improvement, physical effects or deployment.

## Genuine common weather-to-thermal issue

- [x] Package signed integration `fe8bff1` with the exact qualified `e221660`
  application sources. Retain the historical weather timer only as original
  model-admission metadata; do not install it. Verify all 3,113 package hashes,
  eight genuine weather models, the original PV artifact/native constructor
  and original retained decoder custody without new model admission.
- [x] Preserve two private driver refusals outside the unchanged acquisition
  window, both before acquisition/inference/checkpoint creation. Move only the
  private driver's real-clock wait after imports; do not widen production gates.
- [x] Capture genuine `07:35:15 UTC` inputs before issue: raw history 5.675 s,
  physical phase 2.495 s under their original ten-second leases; checkpoint
  recorded at `07:35:08.287354`. Observe zero forecast-kernel calls with an
  actual monitor control, preserving source, model and clock guards.
- [x] Compute the prefix at `07:35:19.258608`, execute one original thermal
  rollout, and hand off thermal at `07:35:28.087060` with 27.239386 s remaining
  on its required initial receipts. Verify all 25 consumed temperature points
  exactly match the completed selected weather. Keep unrelated energy-fact
  eligibility at the original issue rather than inventing a global expiry.
- [x] Publish the complete private weather/load/PV/storage/thermal graph in
  60.845 s under unchanged source/job bounds. Independently replay all numerical
  values in 32.488 s with original clocks and store bytes unchanged. The actual
  selected UI parser accepts this private state; no live selection or rendering
  claim follows from that parser check.
- [x] Reproduce missing derived-parent custody with a real-kernel synthetic
  source test interrupted after the durable thermal handoff and before sibling
  work. The v1 handoff payload retains output/capture hash but no weather parent;
  retain the failing regression and exact log separately from the successful
  genuine full-root qualification. This is an injected boundary, not SIGKILL.
- [x] Retain complete derived-parent custody and original weather-input
  dependencies in the early thermal handoff; preserve old payload readers and
  qualify the injected post-handoff parent-replay boundary as recorded below.
- [ ] Complete actual whole-worker/service and
  refusal/recovery qualification, active extended products/advice/projections,
  source-family/retraining/trigger propagation, retention, paired rollback,
  retirement and every original revision-4 requirement before closure.

## Early common thermal handoff custody repair

- [x] Implement a separate v2 handoff receipt/payload retaining the literal
  derived weather parent and original preissue weather-input retention receipt.
  Bind the receipt to the actual weather capsule, add its archive dependency,
  and preserve the literal v1 payload path. Refuse already-handed results before
  writing another record; do not refresh original clocks or source expiry.
- [x] Add the post-handoff interruption regression to source with independent
  weather-parent replay, catalog dependency, rehashed forgery and late-redelivery
  checks. Parse all changed Python sources and preserve the original main index.
- [x] Run the custody regression through the original managed approval path:
  one case passed in 20.00 s, including injected interruption, independent parent
  replay, original dependency inventory, rehashed forgeries and late-redelivery
  refusal. Preserve four earlier unexecuted review requests (two capacity errors
  and two review deadlines); no approval/resource gate was bypassed or widened.
- [x] Freeze signed `af9fd61` and verify all 3,116 source hashes. Pass 64 cold
  custody/legacy/common/recovery/catalog/retention checks in four unchanged
  bounded jobs. Read the literal earlier genuine v1 handoff through current
  readers and preserve all 38 archived files and original clock/dependency
  semantics. Respect a separate resource deferral until prior jobs terminate.
- [x] Package private integration `4d07285` with exact qualified core sources
  and original weather-admission timer metadata only. Verify the original eight
  weather models, PV/native artifact and retained decoder constructors; preserve
  all fitted/numerical/admission/resource source bytes and live selections.
- [x] Capture genuine `08:35:15 UTC` inputs before issue without inference.
  Retain the complete v2 parent and literal weather receipt at
  `08:35:28.293124`, with 26.797011 s before the earliest required thermal
  expiry. Verify native and weather capsule dependencies and exact agreement of
  all 25 temperature points with completed selected weather; execute one thermal
  rollout and publish the complete private graph in 61.883 s.
- [x] Independently replay the genuine post-fix graph in 32.717 s with all
  numerical values, clocks and archive bytes preserved. The actual selected UI
  parser accepts the private state. Seal source, legacy and genuine evidence;
  this is private API qualification, not a live worker/service cutover.
- [ ] Complete actual whole-worker/service refusal/interruption and ordinary
  operation, preserve active extended/advice/projection capabilities, migrate
  source-family/retraining/triggers, and finish all learning/retention/paired
  rollback/retirement and original revision-4 requirements. No qualification
  here grants model promotion, scientific improvement or equipment authority.

## Preserve active advice in common preparation

- [x] Forward the explicit baseline-advice selection through the actual common
  worker branch. Reuse the existing coordinator over retained numerical products,
  original policy bytes and preceding reports, without a second model rollout.
- [x] Retain original advice through existing publication quota/readback custody;
  recover the literal prepared root and original advice clocks, refuse changed
  policy bytes/selection, and expose confirmation separately from publication.
- [x] Pass 18 final advice/original checks, 69 source/worker checks, one genuine
  common-kernel check and three fresh-owner recovery cases within existing job
  limits. Preserve initial harness failures and synthetic-admission scope in
  common-advice-preservation-20261103.md and private original logs.
- [x] Freeze signed `30047c1`, seal all 3,120 tracked file hashes and pass 97
  cold checks in four bounded jobs plus strict OpenSpec validation. Preserve the
  prior numerical/advice/model-admission/resource bytes and original main index;
  retain COMMON_ADVICE_SOURCE_QUALIFICATION.json with explicit synthetic scope.
- [ ] Preserve all extended-PV/multiday/projection
  capabilities, qualify unavailable/expiry transitions and actual worker/service
  operation, and complete every remaining original revision-4 requirement before
  cutover or full-plan closure.

## Capture original extended-PV inputs in the common owner

- [x] Introduce a separate v3 intake with ten original extended calendar dates,
  unchanged v1/v2 and near-term bounds, original thermal/weather references,
  literal overlap and matching selected-native authority. Read retained packets
  only; do not calculate geometry, acquire weather or execute a forecast.
- [x] Forward the explicit extended selection through preselection/capture and
  reject same-issue changed selections without reacquiring across checkpoint
  phases. Local missing/disappearing extended files preserve near-term inputs;
  original shared-source/clock refusals remain fatal.
- [x] Preserve v2 near-term numerical preparation over the v3 capsule and add
  catalog support. Pass actual-kernel near-term publication/original replay and
  archive dependency checks, with synthetic original-source admission explicit.
- [x] Pass 125 capture/routing/checkpoint/catalog checks and the actual combined
  weather/thermal v3-capture case, including original replay and confirmed advice,
  within existing limits. Retain fixture cutoff/site/schema failures explicitly;
  no production clock/site/byte/model-admission guard was relaxed.
- [x] Freeze signed `bc519ad`, retain all 3,123 tracked file hashes and pass 165
  cold source/capture/old-reader/common-numerical checks plus strict OpenSpec
  validation within unchanged job bounds. Preserve original numerical/advice/
  extended/multiday/admission/resource bytes and the dirty main index; retain
  COMMON_EXTENDED_CAPTURE_QUALIFICATION.json with explicit synthetic scope.
- [ ] Implement original independent
  extended results and same-bundle multiday retention, qualify all active
  capabilities and actual worker/source-family lifecycle, then finish every
  remaining original revision-4 acceptance, learning and rollout requirement.

## Common independent extended PV and multiday source integration

- [x] Implement typed common extended-PV originals over captured v3 inputs and
  the existing future-PV numerical kernels. Preserve consumed-value cache keys,
  literal near prefix, native suffix energy, original clocks and model/source
  guards. Retain the old input capsule through the independent backbone wrapper.
- [x] Publish extended PV in a v3 numerical preparation/common bundle while
  preserving old preparation readers and independent near-domain horizons.
  Restore extended model-use admission on prepared-state recovery and retain
  current/backbone original-input dependency edges.
- [x] Adapt the existing prospective multiday owner to committed common state,
  original load/configuration and the existing component archive capacity owner.
  Add explicit v2 original forecast-snapshot custody with v1 behavior preserved;
  support retention, archive binding, scheduling and original outcome replay.
- [x] Verify actual independent PV reuse/suffix/replay, common bundle publication,
  original 72-hour retention/parity/replay and rehashed numerical-corruption
  refusal. Pass 55 v1/v2 multiday checks, ten recovery cases and the existing
  common weather/thermal/advice case under unchanged managed limits; preserve
  all original failures and their scope in common-extended-products-20261103.md.
- [x] Freeze signed `ef66a19`, seal 3,128 tracked hashes and pass 212 cold
  foundation, v1/v2 multiday, actual extended/common/72-hour, corruption,
  recovery/child-replay/outcome and existing common cases in eight bounded jobs.
  Pass strict OpenSpec validation; preserve original numerical/advice/resource
  bytes and main index. Retain COMMON_EXTENDED_PRODUCTS_QUALIFICATION.json with
  explicit synthetic source-admission and uninstalled scope.
- [ ] Qualify actual common-worker operation;
  resolve original/current snapshot thermal-advice behavior and complete every
  active capability/consumer, source-family/retraining/trigger, resource,
  interruption, retention, learning, paired rollback and retirement gate in the
  full revision-4 plan before operational cutover or closure.

## Bind common thermal advice to original forecast inputs

- [x] Add explicit original forecast-snapshot input to the existing thermal
  comparison/coordinator, preserving the old implicit same-snapshot contract.
  Require original identity/clocks, current code/configuration/sensor applicability
  and unchanged product/policy expiry; retain fresh critical-battery priority.
- [x] Add v3 original advice custody/replay, source-lock verification against the
  actual retained independent input capsule, catalog support and exact prepared
  recovery. Pass the reference for complete common forecasts and physical updates
  carrying a valid original common forecast, without running another predictor.
- [x] Pass 49 advice, 93 recovery/archive/worker and one actual common
  weather/thermal publication case within existing limits. Verify original
  reference refusal before pointer advancement, confirmed thermal advice,
  unchanged numerical originals and no additional forecast execution; retain
  initial software-fixture failures and explicit synthetic-admission scope.
- [x] Freeze signed `3a20161`, seal 3,131 tracked hashes and pass 146 cold
  original/reference/legacy/recovery/archive/worker/common/failure checks plus
  strict OpenSpec validation within unchanged resource bounds. Verify unchanged
  numerical kernels, comparison/policy/expiry and energy/critical-priority logic,
  main index and continued preceding live service selection; retain
  COMMON_ADVICE_SNAPSHOT_QUALIFICATION.json with explicit synthetic source scope.
- [ ] Qualify genuine whole-worker timing/operation,
  then every remaining capability, consumer, source-family/retraining/trigger,
  resource/refusal/interruption, retention, learning, paired rollback and
  retirement requirement in the original full revision-4 plan.

## Select qualified physical source and exercise the entire worker

- [x] Verify both actual immutable source families and original model/configuration/
  interpreter/scientific hashes; preserve the original cycle-input contract and
  retain failed private preflight assertions separately from successful checks.
- [x] Activate the qualified physical CLI source through the existing external
  reservation and same-model handoff; verify terminal success, original timers,
  source/config/model custody and no manual forecast restart.
- [x] Fast-forward only the clean idle retraining authority to that selected source,
  retain its previous revision, and match all 479 original stage source pins.
- [x] Verify the next ordinary 11:00:15 issue against literal persisted thermal
  receipts, successful native/writer execution and matching nine-product root,
  live HTTP state and ten-date daily API. Preserve registry and main index bytes.
- [x] Seal the complete cold worker package and verify unchanged original weather
  and fitted-PV constructors; preserve a pre-admission resource deferral.
- [ ] Complete the scheduled actual two-phase worker qualification with actual
  native selection, original clocks and active advice/extended/multiday flags;
  verify literal root/products/originals, full replay and interruption recovery.
- [ ] Migrate actual projection/scoring consumers, recover normal retraining,
  qualify capacity/lifecycle and paired rollback, then close all remaining
  S00–S22 / Q01–Q34 / G0–G7 / H01–H06 requirements from current evidence.

Scope, exact evidence and remaining gates:
`operational-worker-rollout-2026-11-03.md`.

## Whole-worker timing corrections from actual entry-point runs

- [x] Execute actual capture/preparation at 11:05:15 UTC with real selected native
  authority and active advice/extended/multiday flags. Verify preissue capture
  and preserve the original post-inference source-deadline publication refusal;
  do not relabel physical-only state as a forecast or rerun unknown-started work.
- [x] Measure repeated calendar validation on literal genuine expired inputs;
  add bounded scope-only pure reuse while retaining actual file reads, source
  checks, original metadata and output isolation. Verify identical 2,880-point
  hashes and about 0.9-to-0.43-second warm read/projection improvement.
- [x] Pass 68 calendar/intake/capture and 55 foundation/original/preparation cases,
  plus all four real extended/cache/corruption/bundle/multiday cases in separate
  original bounded jobs. Retain the initial combined test timeout distinctly.
- [x] Observe a separate actual 11:20 capture refusal from a guard crossing the
  late wait boundary. Reproduce negative sleep before inference; correct both
  wait loops without changing deadlines. Pass all 41 capture/preparation checks.
- [ ] Qualify cold package 9ce3c2c at the actual 11:30:15 opportunity, including
  complete published products, literal originals, numerical replay/recovery and
  original timing; then continue projection/scorers/lifecycle/retraining/rollback
  and every remaining original full-plan gate.

## Pure weather projection reuse and actual partial-domain publication

- [x] Preserve the 11:30 completed-but-unpublished return and strict deadline
  refusal. Profile only its original structural validation, without model
  reexecution or renewed clocks, and identify repeated pure source projections.
- [x] Add bounded scope-only provider/extended-context reuse; verify corrupted
  parents, assessment-clock changes, nested scopes and isolated return values.
  Pass 32 frozen/context, 31 custody/coordinator/original and one actual coupled
  weather/thermal replay case; retain initial failures and exact profile hashes.
- [x] Execute actual 11:50 capture/preparation to terminal success. Verify its
  committed five-product energy/weather root, explicit thermal unavailability,
  empty confirmed advice and fresh retained unselected 72-hour candidate.
  Preserve the separate complete-graph verifier failure; do not narrow that gate.
- [x] Independently replay the exact published partial graph in 26.93 seconds,
  preserving all numerical values, original clocks and store bytes.
- [ ] Observe the unchanged actual worker at 12:05:15 with passive thermal
  exception events, establish complete available thermal/advice operation, and
  retain both successful and unavailable-domain evidence with original limits.
- [ ] Continue all original operational migration, projection/scorer/retraining,
  actual interruption recovery, lifecycle/capacity, paired rollback, learning
  and full S00–S22 / Q01–Q34 / G0–G7 / H01–H06 acceptance requirements.

## Actual complete specialist operation; explicit legacy product parity gate

- [x] Preserve the observer's pre-worker API failure and separately self-test its
  corrected entry/return/exception events and cleanup; keep application source
  and every original source/model/clock/resource gate unchanged.
- [x] Execute actual 12:10 capture/preparation through terminal successful CLI
  results using real native selection; verify available thermal/PV/load/storage/
  full-weather domains, exact retained input/numerical originals, confirmed real
  advice, extended-PV native prefix and fresh unselected 72-hour parity/replay.
- [x] Verify observed publication/checkpoint/candidate/CLI clocks against the
  original source deadline; record narrow remaining headroom as one observation.
  Independently replay the complete published numerical graph in 32.48 seconds
  without changed values, clocks or stored bytes.
- [x] Verify actual deployed UI parser acceptance of that private root, without
  redirecting live UI or claiming deployed common-writer operation.
- [x] Compare actual old/new product inventories and identify the omitted
  outdoor-temperature and solar-radiation selected-thermal-forcing products.
- [x] Restore both original 288-step forcing products and weather-domain status
  from literal retained forcing inputs/common parent, with unchanged kernels,
  no repeated rollout/acquisition, preserved source/availability semantics and
  versioned original/projection contracts for historical bundle compatibility.
- [x] Implement the explicit v4 forcing projection contract in signed source
  `8373f06`; pass exact coupled forcing, thermal-gap, capture/opportunity/original,
  extended-PV prefix/catalog/replay and 74 frozen-custody/catalog checks.
- [x] Read the genuine retained v3 seven-product bundle through the new reader
  byte-identically and recover its 288 original forcing samples without numerical
  reexecution, source acquisition or changed store bytes.
- [x] Package signed cold integration `328b7c0`; verify unchanged eight-model
  weather admission, unchanged fitted PV bytes and private runtime-only profile.
- [x] Preserve actual 12:50 and 12:55 successful partial publications and the
  failed strict complete-product gates. Record the exact 12:50 thermal receipt
  expiry exception; do not extend original source clocks or label either partial
  result a full product parity qualification.
- [x] Complete actual nine-product publication, independent original numerical
  replay and deployed-reader acceptance at 13:05 UTC under unchanged gates.
  Preserve both earlier partial cases and the passive source-expiry evidence;
  a single passing slot does not establish sustained serving capacity.
- [x] Qualify actual owned-worker SIGKILL after numerical work begins and the
  subsequent unknown-outcome recovery without numerical reexecution, changing
  original scientific evidence or replacing confirmed physical observations.
  The genuine 13:00 worker was killed after ten weather-prediction entries;
  recovery retained the same preparing checkpoint and physical root, made zero
  kernel calls and removed only the acknowledged operational ready signal.
- [ ] Complete actual writer/trigger/projection/scorer migration, normal training
  recovery, numerical OS-interruption recovery, sustainable retention/external
  root inventory, paired rollback, H01–H06 learning artifacts and all original
  S00–S22 / Q01–Q34 / G0–G7 requirements before claiming the full plan complete.


## Shared scorer publication custody and original outcome inputs

- [x] Identify the legacy calibrated scorer's dependence on plan/receipt parents;
  preserve that path and its historical cohort/index bytes during migration.
- [x] Add explicit whole-root readback confirmations from the existing publisher,
  independent of weather/advice. Keep first confirmation clocks immutable; admit
  the new bucket under the existing object, byte, disk and publication-lock caps.
- [x] Verify candidate/superseded-root refusal, corruption, quota, post-commit
  failure, original-byte preservation and catalogue closure (56 source checks).
- [x] Add confirmed shared energy origins and matched outcome receipts directly
  from retained independent predictions; preserve actual confirmation-time
  freshness, original source/issue/expiry and calibrated/raw/hold baselines.
  Verify no model re-evaluation, missing-source statuses, future-label refusal,
  consistently rehashed corruption and original outcome replay (30 combined
  custody/origin/outcome/monitoring checks; 44 original/dispatch/recovery checks).
- [x] Check the suspected AC unit error against independent SI arithmetic. The
  original seconds/3,600,000 formula is correct; remove the disproved schema,
  arithmetic, index and UI edits and keep only the passing dimension regression.
- [x] Qualify cold integration `0ffc227` / source `c4d554a` at actual production
  priority: genuine 14:15 capture/preparation, nine products, original confirmation
  and score-origin readback, independent 32.16-second replay and deployed parser
  acceptance; preserve source/model bytes, original clocks and all caps.
- [ ] Collect the first actual mature matched outcome for retained private state
  `4737798cff66882ab17e0b3ac89c3ed0f35690ed07325fb4f10b9afaa9816ec6`: its
  one-hour endpoint is 15:15:15 UTC, with five-minute observation maturity. Keep
  earlier outcome status not_mature and the original private publication scope.
- [ ] Connect these contracts to the existing bounded score lifecycle, retain
  matched real outcome evidence, migrate performance/readers and complete full
  scorer/trigger/production migration and every remaining original plan gate.


- [x] Reproduce and fix retirement rejection for auxiliary candidates newer than
  the frozen assessment time: conservatively retain their stages, preserve clocks
  and complete original dependency checks; 57 history regression tests pass.
- [ ] Qualify actual bounded history inventory and normal scheduled retraining
  after the timestamp fix, then complete remaining scorer/owner/retention rollout
  and every original S/Q/G/H requirement. Source tests do not close these gates.

- [x] Remove duplicate JSON parsing within one history audit while rereading and
  hashing every original; qualify real 48-reference archives inside the unchanged
  bound and the exact cold controller branch (59 tests). Select signed f2f6199
  for the idle normal learner under its existing lock, without triggering a run.
- [ ] Verify the next normal scheduled learner completes packaging and guarded
  activation; retain all remaining shared-state rollout and S/Q/G/H obligations.

- [x] Add opt-in shared-origin scheduling to the existing calibrated scorer:
  separate hourly index, immutable outcomes, source-query/capacity limits and
  failed-source backoff. Pass 35 regressions and actual immature-origin CLI
  qualification with all original archive bytes preserved.
- [ ] Complete shared scorer performance view/readers and external retention
  roots; qualify real mature outcomes and select the complete frozen-source
  scorer through the existing owner. No production scorer change is yet made.

- [x] Integrate a separate v4 shared performance view into the existing scorer
  and reader; qualify 12 backend/35 frontend checks and actual CLI-to-parser
  output while preserving original archive bytes and expiry.
- [ ] Finish shared-score retention roots and mature actual outcomes; qualify
  and select the complete scorer/UI runtime, then verify ordinary operation.

- [x] Connect actual shared-score and pending-origin roots to the archive planner,
  including unindexed retained revisions; qualify mutation refusals, actual
  index replacement/reinventory and the immutable 896591d scorer package.
- [ ] Qualify real mature shared outcomes and complete production writer/scorer/
  reader selection plus global retention/capacity and remaining full-plan gates.

- [x] Qualify the real first mature shared SoC/load outcome, exact replay,
  actual frontend parsing and retained score/pending roots; retain actual clocks.
- [x] Expose shared consumer roots in the existing archive audit CLI and support
  generic independent confirmations in daily PV scoring; qualify regressions.
- [ ] Resolve the installed daily PV scorer's intermittent ValueError with
  observed evidence; complete frozen consumer selection and ordinary operation.

- [x] Cold-qualify and select the independent-compatible daily PV scorer, retain
  old-score replay and all 46 affected regressions, and increase only its memory
  allocation to 768 MiB based on the actual failed scope's 512 MiB peak.
- [x] Observe the next normal daily PV scorer run on release 28c10a5: 08:55 MST
  succeeded at 642.2 MiB; verify its retained score and SQLite binding. Independent
  writer, energy scorer/UI, capacity, rollback and full-plan gates remain open.

- [x] Qualify actual common capture dispatch and explicit expired-request recovery
  with preserved scientific bytes; record the 40-ms terminal margin as insufficient
  evidence for sustained operation.
- [x] Connect independent weather publication to the existing scoring declaration
  and qualify confirmation failure/recovery without changing original clocks.
- [x] Admit forecast, weather and thermal decoding within the existing byte budget;
  verify changed-blob refusal and measure identical retained real outputs.
- [x] Finish the actual a934d7a private opportunity and verify weather declaration,
  existing queue acceptance and deadline margin; production selection remains open.

- [x] Complete the actual a934d7a private capture/dispatch: nine products, actual
  weather readback declaration, existing queue acceptance, unchanged minute-30
  target policy and 2.020183-second terminal deadline margin.
- [ ] Verify exact cold numerical replay, then finish sustained capacity,
  family/retraining/thermal-score migration and the remaining full-plan rollout.

- [x] Independently replay the exact a934d7a full numerical graph in 31.50 seconds,
  preserving original clocks and all shared-store bytes.

- [x] Resolve actual confirmed shared thermal origins without legacy delivery
  conversion; preserve original model, sensor phase, hourly points and clocks.
- [x] Score shared thermal outcomes with native raw-query validation and the
  original recent-cycle comparator; pass all nine horizon/custody/replay tests.
- [x] Freeze e7ce92e and qualify the real 14:15 forecast against its mature 1-hour
  indoor outcome, exact replay and unchanged forecast bytes under existing guards.
- [ ] Integrate shared thermal outcomes into the existing scheduled owner,
  performance readers and external retention roots; finish the full rollout.

- [x] Add fixed hourly shared thermal scheduling to the existing native owner's
  current slot, with one due horizon per invocation, independent horizon retries,
  exact original-query acquisition and separate immutable outcome history.
- [x] Verify 25 scheduler/coordinator regressions and 57 retained-reader/query
  regressions; repair the stale historical reader source pin left by 94e362d.
- [ ] Qualify the shared thermal scheduled path with an actual frozen package,
  add performance and retention consumers, and select it through the owned native
  family lifecycle; no new thermal production selection has occurred.

- [x] Bind thermal pending origins and all retained score revisions to shared
  archive roots, and inventory external raw-temperature query dependencies under
  the existing native lock; expose this in the existing read-only audit CLI.
- [x] Pass 18 thermal/energy retention tests, including no-write inventory,
  missing/changed query refusal, old unindexed score protection and isolated
  report output. This does not qualify global collection or native cleanup.
- [ ] Freeze and qualify the scheduled thermal entry point with actual queries;
  complete performance readers, native cleanup protection and owned deployment.

- [x] Freeze ae6521b and qualify the native shared thermal scoring entry point
  with actual read-only temperature queries, exact replay, repeat suppression,
  and shared/external retention dependencies under the original native lock and
  before-preparation deadline (09:21 MST, private evidence owner).
- [ ] Complete thermal performance consumption, full family/CLI selection and
  native cleanup protection; private entry-point success is not deployment.

- [x] Add separate shared thermal performance publication to the current owner
  path, with mature/pending counts, per-baseline coverage, MAE/bias, explicit
  cohort separation and UTC sampling with Denver day counts.
- [x] Validate retained thermal arithmetic and recent-cycle receipts before
  aggregation; pass 21 combined performance/scheduler/retention tests and one
  explicit missing-history report test.
- [ ] Qualify the thermal aggregate from actual retained scores; complete its
  operational consumption, native family selection and remaining rollout gates.

- [x] Freeze 4b0e883 and generate the thermal aggregate from the actual retained
  shared score: one 1-hour outcome, matching errors, unmatured horizons null,
  zero acquisition/inference, all 51 original files unchanged.
- [ ] Select and verify complete native family/common-capture and shared consumer
  operation, including performance consumption, retraining and retention/rollback.

- [x] Bind optional shared thermal scoring to the verified native family and
  preserve that selection in the normal/retry successor packaging path; require
  staged scorer capability and complete shared helper files.
- [x] Measure the current native package (577 sources, 6,404,153 bytes before this
  change) and raise only its source-count ceiling to 600; test acceptance at 600,
  refusal at 601, and retained-byte mutation refusal. Runtime limits unchanged.
- [x] Pass 49 deployment/family tests and 77 family/retraining/activation tests;
  shared and legacy successor-family roundtrips preserve verified selections.
- [ ] Migrate common capture and its earlier timer through the owned family,
  handoff, activation and rollback contracts; qualify real complete stages and
  ordinary scheduled operation before declaring lifecycle rollout complete.

- [x] Add pinned common-capture routing to the native forecast command and bind
  its configuration into the native family; require the same shared scoring store.
- [x] Add owned forecast timer override for :04/5:18 UTC, inherited through
  successor packaging; reconcile its create/replace/remove and rollback paths.
- [x] Pass 64 family/handoff/install tests and 58 capture/physical-driver/install
  regressions, including capture-only routing, mutation refusal, timer deletion
  rollback and preservation of concurrent replacements in disposable directories.
- [ ] Build and qualify the complete actual native capture/scorer family under
  its rendered runtime limits; qualify old/new handoff and rollback, then select
  the independent writer and consumers with sustained ordinary operation.

### 2026-11-03 production consumer follow-through

- [x] Select the v4-capable calibrated-performance reader in the actual UI,
  preserve public config/runtime limits, and verify existing v3 compatibility.
- [x] Select shared-energy scoring in the existing owner without changing its
  timer or legacy outcomes; verify its first ordinary run and matching live UI
  API v4 report (19:26:07Z generation, 19:26:49Z readback).
- [x] Confirm an actual nine-product shared forecast/advice cycle and OpenHAB
  readback from the deployed 5e90a08 release (19:15 origin).
- [ ] Verify mature shared energy/thermal outcomes from their original target
  observations. The first selected energy origin is due at 19:50:15Z; an
  unscored v4 report is not predictive-skill evidence.
- [ ] Complete the publication-validation rollout and demonstrate sustained
  ordinary publication with both fresh and retained prior forecasts.
- [ ] Complete retention/retirement/rollback and the original full acceptance
  audit. The current archive is about 971 MB across 1639 state objects and
  retained weather/advice evidence; no pruning or bounded-lifetime claim follows
  from its 2-GiB admission ceiling alone.

- [x] Repair the verified 19:40 publication deadline failure while the prior
  forecast is valid; require consecutive actual scheduled confirmations.
  The c1fce16 21:20/21:25 pair was followed by a 21:30 failure. Successor f78624f
  passed all four 22:15/22:20/22:25/22:30 cycles; all three transitions preserve
  exact valid prior forecasts through successor confirmation. This is the
  measured four-cycle qualification, not an indefinite reliability guarantee.
- [ ] Resolve transitive predecessor retention and unknown lifecycle expiry
  with explicit replay/consumer/rollback roots before enabling collection.
  The 19:43 structural walk retains 1642 states / 596131597 bytes by ancestry.

- [x] Observe the first mature one-hour shared energy outcome and exact UI API
  readback (ordinary 19:51 UTC score, November 3); longer horizons and scientific
  qualification remain unproven.
- [ ] Complete normal learner activation: 19:50 fit succeeded but activation
  reservation never armed; retain normal automatic retry and diagnose refusal.

- [x] Reject the identical-source fallback and prepare a same-model reverse
  package that actually passes the changed-source guard against 5d70013.
  This is preflight evidence; execute and verify reverse rollback separately.
- [ ] Complete the prepared paired capture-reuse rollout while preserving the
  normal learner/retry ownership and original fitted-model authority.

- [x] Select the successor c1fce16 original-validation release through the paired
  native/writer cutover; align idle learner/controller source paths without
  fitting or changing retry counters. Verify consecutive 21:20/21:25 scheduled
  confirmations, exact prior preservation, valid prior through the second
  confirmation, and deployed UI readback. Evidence:
  `artifacts/shared-original-validation-rollout-20261103.local/`.
- [x] Cold-replay the retained 21:00 multiday candidate with its pinned original
  source/interpreter and exact receipt/clocks; retain separate evidence without
  claiming horizon accuracy or selecting the candidate.
- [x] Prepare and qualify an unselected forward-return family with all 57
  historical scoring stages and a verified changed-source transition from the
  retained fallback; preflight both activation predecessor bindings.
- [x] Fix acknowledgement failures discarding the common worker's completed
  publication result; pass 96 worker/dispatch tests without relaxing guards.
- [ ] Deploy the acknowledgement result fix and diagnose the remaining 21:30
  numerical deadline failure; execute paired reverse/forward rehearsal and
  verify ordinary operation in both directions.
- [x] Bind the failed 21:30 working set to current, prior and reused-backbone
  origins: nine input entries / 15,822,510 content-and-buffer bytes exceed the
  six-slot cache but fit its unchanged 32 MiB byte bound.
- [x] Extend input and pure-projection slot counts to nine while preserving
  their respective 32/16 MiB byte bounds, original reads, identity checks,
  exception cleanup and explicit cold replay. Verify the same retained read
  sequence improves from 18.55 to 12.99 seconds with identical outputs and all
  72 original-blob reads preserved; this is not whole-worker timing proof.
- [ ] Select the combined result/cache fixes after the refused 48071d6 cutover;
  verify sustained valid-prior publication and normal lifecycle headroom.
- [x] Select combined f78624f result/cache fixes through guarded paired deployment
  d963aec4 at 22:14:19 UTC; independently verify exact writer/path/registry bytes
  and restored schedules. Align idle lifecycle sources without retraining,
  model changes, resource increases or retry resets.
- [x] Verify the first ordinary 22:15 forecast from f78624f is confirmed at
  22:16:08 UTC. Four-cycle observation remains running; this first cycle alone
  does not resolve the sustained valid-prior publication requirement.
- [x] Verify the 22:20 successor confirmation and exact retention of the 22:15
  forecast through its physical predecessor, with original validity extending
  beyond successor confirmation. Verify live UI HTTP 200 and exact first-cycle
  state/bundle readback; four-cycle qualification remains pending.
- [x] Replay the actual mature 20:40 one-hour shared thermal score through its
  original c1fce16 scorer code and eight retained query originals. Receipt and
  arithmetic match exactly; no new query, model run or skill claim follows.
- [x] Complete four-cycle observation of f78624f, verify all three exact
  valid-prior transitions, and read back the fourth confirmed state from the
  live UI with HTTP 200. Preserve full remaining rollback/lifecycle acceptance.
- [x] Remove the unused compatibility-weather conditioning dependency when the
  common weather owner is selected; verify source and retained numerical paths,
  then qualify deployment separately before retiring any old producer.
- [x] Implement the common-owner capture branch and preserve optional legacy
  conditioning when no common owner is selected. Pass 41 capture/owner checks,
  exact common-parent numerical replay, and prefix-failure domain isolation
  in separate jobs within the existing limits. Historical originals unchanged.
- [x] Execute the same-model reverse switch to c1fce16 fallback deployment
  894d59b9, independently verify the selected native family and exact legacy
  writer/path, and verify its natural 22:40 publication using its original
  component/weather/advice confirmations plus OpenHAB and live UI readbacks.
- [x] Complete the forward return to f78624f deployment 5dbfa4df and verify
  the naturally confirmed 22:55 shared publication, OpenHAB projection and live
  UI readback. Record the missed 22:50 capture and actual no-forecast availability
  sample during recovery; do not claim an uninterrupted handoff.

- [x] Add exact-sample resource-admission refusal diagnostics, preserving the
  decision and fixed failure reason and excluding command arguments; verify
  no resampling or spawn on refusal and preserve refusal on a broken log pipe.
- [x] Deploy the resource diagnostic with the next qualified source package;
  resolve conditioning-rollout headroom and verify its natural shared thermal
  inputs before claiming removal of the compatibility dependency in production.

- [x] Distinguish historical predecessor identities from required replay edges
  in catalog v2; retain current-state and within-opportunity recovery closure.
  Verify actual retained opportunity/advice replay without historical reads.
- [ ] Qualify a complete consumer-root and lifecycle policy for catalog v2,
  then implement and verify bounded collection/recovery without deriving
  evidence expiry from display validity or dropping unknown consumers.
- [x] Capture and revalidate the actual v2 archive within original limits;
  qualify and compose actual shared energy/thermal scorer roots, retaining all
  unknown lifetimes. Record measured headroom and a clearly bounded capacity
  scenario without claiming global consumer or collection qualification.
- [x] Recognize existing shared-energy score files in the calibrated immutable
  namespace; keep indexes, malformed names and thermal files protected. Verify
  all five score originals in the pinned consumer proof by actual byte hashes
  and ownership checks, without granting lifecycle or collection authority.
- [x] Add explicit thermal archive-owner/lock recognition without expanding
  query or index collection authority; qualify the pinned five actual thermal
  scores, 40 original query files and all 40 dependency edges by byte hashes.
- [x] Compose pinned shared-state, energy/thermal score and query custody with
  all ten exact score-to-state/confirmation bindings, preserving 7,614 nodes,
  25,850 dependencies and original bounds; keep current-pointer/global-consumer
  and collection qualification separate from recorded graph closure.
- [x] Verify five consecutive 7b57367 issues (23:30–23:50), all nine products
  available, four exact valid-prior transitions, and the latest live UI state.
  This is a bounded observation window, not indefinite reliability.
- [x] Implement a bounded, SELECT-only repeatable-read census of continuing
  analytics publication references; pass 39 inventory/binding checks and capture
  all 575 source/metric references in 36 pinned pages at 00:00:08 UTC, without
  changing services, source selection, resource limits or collection authority.
- [ ] Bind the complete analytics census and reproduced immutable parents into
  current retention custody; qualify protection of later inserts, consumer
  lifetimes and reader coordination before authorizing collection.

- [x] Reproduce all 575 census projections from immutable state parents in five
  bounded jobs; qualify the final reader's 576-row census by exact preservation
  of those rows/signatures and reproduction of its one added original. Preserve
  the failed combined attempt and all original evidence; no collection follows.
- [x] Implement explicit census-page binding into the existing protected
  retention planner, reproducing original states and rejecting detached roots;
  pass 52 census/binding checks without changing unknown lifetimes or limits.
- [ ] Coordinate analytics acquisition through database commit with archive
  collection, including in-flight references absent from a repeatable-read
  census. Qualify successful inserts, failed inserts and process-exit recovery.
- [x] Qualify census page 35 against a fresh 7,675-object live catalog and the
  existing protected planner: 16 exact roots, all objects retained, zero
  collection candidates, 78.87 seconds under unchanged bounds. This does not
  qualify the other 35 pages or a later mutable pointer.

- [x] Deploy the analytics acquisition-through-commit reader lease on the
  existing publication lock. Pass 112 cross-repository/cold checks, verify real
  contention refusal/restoration, successful selection and natural 00:17 UTC
  acquisition, and independently reproduce actual database rows from originals.
  Preserve all failed attempts and unchanged resources/UTC cadence.
  Collector-side coordination and other consumers remain unqualified.
- [x] Implement the exclusive analytics collection-view context; verify that
  database snapshots begin after exclusion and that the lock spans caller work,
  exceptions and process exits. Capture the actual 580-row census under a
  0.663-second lease and verify the deployed reader refuses during exclusion.
  This qualifies the coordination primitive, not a collector or all consumers.
- [x] Implement full nonempty-census reference binding without conflating
  reference protection with numerical replay. Pass 61 checks for complete page
  coverage, original byte/parent custody, cross-page key uniqueness, detached
  binding rejection and preserved strict numerical replay failure semantics.
- [x] Bind all 580 frozen analytics references across 37 pages to a fresh
  7,761-object catalog and reconstruct the protected plan in 6.76 seconds.
  Then capture and bind all 582 current database references and reconstruct
  their plan under one 6.748-second exclusive lease. All objects remain retained;
  other consumers, lifetimes, numerical replay and actual collection/recovery
  remain outside this qualification.
- [x] Audit selected UI and shared scorer read boundaries and existing owner
  locks. Preserve scorer schedules/runtime; qualify ordered nonblocking
  collector exclusion of the energy, thermal and publication owners with 26
  tests and a live 583-row read-only census under a 0.655-second lease.
- [x] Compose scorer-root inventory capture under already-held owner leases,
  with explicit verified ownership and no recursive acquisition or lock bypass.

- [x] Qualify composed analytics/energy/thermal roots against the live archive
  under one 45.13-second owner-exclusion lease: 587 database references, seven
  energy and five thermal score revisions, 40 query files and 7,873 protected
  objects. Preserve failed lock-contention and private-directory attempts;
  keep unlisted consumers, lifetimes and collection/recovery explicitly open.

- [x] Keep the last valid Home SoC visible across missing/invalid updates without
  adding a visible label; retain original freshness for alerts and chart data.
  Nine focused tests pass, including rendered disappearance/recovery coverage.
- [x] Deploy and verify the Home SoC continuity repair: immutable release
  `ui-1226a3505f1e` selected at 01:01:23 UTC; exact changed modules served,
  five routes successful and existing runtime limits/configuration preserved.

- [x] Audit selected native training/feature source boundaries and capture the
  existing seed/raw-part references under the learner lock: 15 indexes, 80
  distinct input files, 96 physical objects and 110 original dependency edges.
  Verify the complete protected graph; keep datasets, fits, geometry, activation
  and rollback roots explicitly outside this limited input qualification.

- [x] Bind the effective native model, retained pending fit and that checkpoint's
  original previous selection to verified runtime/original/activation inputs.
  Preserve the exhausted retry count. Revalidate and compose with raw training
  references: 1,978 objects, 2,026 edges and 76,951,326 bytes all protected;
  historical experiments, assembly lineage and global collection remain open.

- [x] Resolve the selected/pending fits' two original v2 assembly bindings to
  five/six raw snapshots and verify exact measurements and temperature grids
  with the native assembly validator. Compose 1,982 protected objects and
  2,043 edges without inferring original paths, fitting or live acquisition.

- [x] Close S11 evaluator eligibility defects: retrospective/unknown datasets
  cannot qualify forecast candidates; fixed-policy targets must match the
  dataset and all thresholds must be typed, finite and bounded. Reproduce
  failures before the fix and pass 41 learning/feature/demand/charge checks
  plus 25 subtests. Preserve comparison metrics and no action/model authority.

- [x] Reproduce and fix dataset admission of predictive targets before origin
  and measured labels before target completion. Preserve explicit exclusions,
  valid nowcasts, maturity cutoffs and frozen feature transformations; pass
  36 feature/learning/demand/charge tests plus eight subtests.

- [x] Refresh actual OpenHAB persistence, action journals and installed shade
  mapping before issuing current H02/H03/H05 insufficient-evidence decisions.
  Preserve separate predictive/effect status, per-target-zone support and
  concrete missing observations. Pass 51 existing action/episode/history tests
  and 24 subtests; keep unimplemented candidate hooks and full S13 open.

- [x] Add observation-qualified thermal-action candidate feature preparation
  using the shared v2 library, explicit source mappings, missing-input proxies
  and sensor-epoch cohorts. Pass 42 checks and 15 subtests; keep native model
  integration, durations/angles, later-episode comparisons and full S13 open.

- [x] Bind thermal-action candidate vectors to exact retained native solar
  altitude/azimuth with knowledge-cutoff checks and explicit no-overhang
  glazing incidence. Pass 25 candidate/calendar checks, preserving separate
  forcing/absorbed-heat claims and unchanged production geometry/models.

- [x] Add observed shade/vent position-duration lower bounds with original
  validity, knowledge-clock and source-epoch barriers. Pass 38 tests and seven
  subtests; do not infer action onset or turn missing duration into zero.

- [x] Join original shared thermal outcomes to exact-origin candidate vectors,
  preserving baseline, target, cohort and maturity. Pass 23 focused tests.
  Exercise five retained scores with an explicitly empty feature map: zero
  rows and five missing-vector exclusions, not a historical-input census or
  candidate-skill qualification. Record evidence and remaining S13 work in
  `docs/operations/household-state-thermal-action-dataset-20261104.md`.

- [x] Connect retained native geometry and observed position-duration receipts
  to the versioned thermal candidate dataset input. Share one bounded original
  history read per source, preserve missing values and stable policy/geometry
  cohorts, and refuse duration-window substitution for missing current position.
  Pass 30 focused tests. Native forcing-sequence/model integration and later
  action-episode evaluation remain open; production models are unchanged.

- [x] Add the thermal candidate evaluator hook using original baseline rows
  and retained artifact/cohort prediction receipts. Reject training cutoffs
  overlapping the whole declared test episode and require explicit limits
  for both overprediction and underprediction tails. Pass nine evaluator and
  original-dataset tests, including improved mean with worse overheating miss.
  Real candidate skill, training custody and physical episode independence
  remain unqualified; no fit or model activation executed.

- [x] Correct thermal evaluator review eligibility to require evidence beyond
  statistical criteria; expose missing custody/replay/episode/season/ablation
  evidence and retain the baseline. Refuse duplicate original dataset targets.
  Pass ten focused tests and record a read-only retained-data result: five
  scores, five missing-vector exclusions, zero candidate predictions/matches.

- [x] Correct the thermal dataset join to require the original forecast
  `input_snapshot_id`, preserving the separate published-state snapshot ID.
  All five inspected retained score revisions distinguish those snapshots.
  Pass ten dataset/evaluator tests including rejection of later state features.

- [x] Trace five retained thermal scores through confirmed state roots and
  validated retained original forecast input capsules. Bind the evidence and
  report exact feature support: six available energy fields per capsule;
  three temperature fields unavailable for missing native observation clocks;
  wind/glazing/action/fan fields absent in these snapshots. Preserve the
  separate native receipt-context semantics; do not infer missing measurement
  clocks or claim this is a census of all OpenHAB history.

- [x] Inspect the actual scheduled thermal scorer failure and correct loss of
  its original pressure-failure category across latched callbacks. Preserve
  refusal, diagnostic filtering and all resource limits. Pass 11 pressure
  tests; record the current 512 MiB peak and unresolved root cause. Immutable
  packaging/deployment and successful scheduled scoring remain open.

- [x] Isolate selected model-loading memory under the existing 512 MiB cap:
  101,460 KiB peak RSS, 0.897 seconds, no forecast/replay/fit. Trace the failed
  01:38 scorer invocation to its battery slot rather than thermal outcome
  scoring. Preserve the unresolved inner failure and whole-job memory scope.

- [x] Measure battery-slot startup through all 59 historical dispatch references
  at 98,148 KiB peak RSS under the original cap/pressure guards. Preserve the
  empty-current-plan probe failures as setup failures; no replay was executed.
  Solar/profiled/captured-PV inner workloads and final verification remain open.

- [x] Reproduce worker-limit refusal in private profiled-energy scoring with
  database readers disabled. Measure historical discovery's file-cache growth:
  411 full reads and 321,404,928 bytes file cache in the detailed deadline run.
  Reject incompatible immutable forecast headers before opening large plans;
  preserve full replay for admitted candidates. Pass nine header/scoring tests.
  Repaired real-workload qualification and immutable rollout remain open.

- [x] Qualify repaired profiled scoring on retained inputs with private outputs
  and disabled database queries under the original cap. Isolate minimal source
  `8dc73a2`, correct cold-checkout source permissions and pass 20 tests. Prepare
  the unselected immutable same-model stage `4e8207c9...`: 585 sources and 60
  historical entries preserved. Closed-stage private scoring succeeds at
  128,168 KiB peak RSS with zero outcomes. Family/activation/natural verification
  remain open.

- [x] Prepare and activate minimal same-model scorer stage `8dc73a2` through
  the guarded source handoff; read back deployment `4e8207c9...`. Preserve the
  initial owner admission failure and verified restored cleanup. Retry with
  lower orchestration memory, preserving all service limits, timer authority,
  common-capture/interpreter selection and exact exhausted retry file bytes.
  Natural forecast and next battery-slot scoring verification remain open.

- [x] Observe terminal natural forecast preparation and 02:11 thermal-slot
  scoring success after source activation. Verify actual OpenHAB readback of
  the 02:10 source-only state retaining the 02:00 forecast and original expiry.
  Preserve the fresh-publication probe's missing-marker refusal; new numerical
  publication and repaired battery-slot natural scoring remain unverified.

- [x] Trace 02:10 source-only publication to an actual preissue-capture refusal.
  Add existing bounded preparation diagnostics to that branch while preserving
  fresh-fact publication and fixed unavailability reasons. Pass both focused
  capture-miss tests. Diagnostic rollout, root-cause correction and fresh
  numerical publication remain open.

- [x] Verify the actual common-capture/writer revision mismatch and align the
  writer with selected source `8dc73a2` under original learner/writer locks.
  Preserve exact override rollback bytes and verify equal numerical manifests;
  restore the existing path trigger without manually starting the writer.
- [x] Observe the natural 02:18 repaired battery slot succeed, including the
  production profiled report refresh with two matched outcomes. Preserve the
  distinction between matched report count and newly matured outcomes.
- [ ] Enforce paired common-capture/writer revision consistency during native
  source upgrade and add a regression preventing unpaired source activation.
- [x] Implement the source-only upgrade pairing check before qualification and
  final family selection. Pass 38 source-upgrade tests and read-only checks
  accepting the effective aligned writer and refusing its saved old override.
  Package/deploy the guard and cover other transition entry points before
  closing the enforcement task.
- [x] Apply writer/capture pairing in the common installer before and after
  owned replacements, including model and reverse-handoff paths. Prove no
  mutation on mismatch and original-byte rollback on mid-install pairing drift.
  Pass 44 handoff/source tests and 31 serving-upgrade tests. Closed rollout and
  selected learner/activation entry-point verification remain open.
- [x] Isolate minimal guard release `c73052e` from deployed `8dc73a2` and pass
  all 75 regressions. Prepare unselected same-model stage `6870c9b2...`, service
  family and paired writer/rollback bytes; prove current writer refused and
  planned writer accepted for the new revision with equal numerical manifests.
  Audit installed learner/external-owner source bindings: both still use older
  unguarded source. Coordinated activation and source-binding verification remain open.
- [x] Exercise paired guard-release activation and preserve refusal/cleanup
  receipts. Verify restoration of selected `8dc73a2`, exact writer bytes,
  active path and restored reservation after the geometry-window refusal.
  Trace the last refusal to repeated full 61-stage dispatch verification during
  installation. Keep the guard release and learner/owner overrides unselected.
- [ ] Reduce repeated installation verification within original geometry and
  resource budgets, requalify custody/change detection, then retry paired guard
  rollout and verify all selected entry points and subsequent natural operation.
- [x] Implement transaction-local historical dispatch verification reuse with
  first and mandatory final full checks inside the install rollback boundary.
  Pass 48 scope/handoff/source tests and 13 dispatch/capacity tests. Measure
  identical four-read results for 61 real roots: first 5.631 seconds, reused
  reads about 0.214 seconds, final cold pass 4.971 seconds. No install or live
  state change; closed full-install qualification and paired rollout remain open.
- [x] Qualify minimal optimized release `933649c` with all 92 tests and prepare
  unselected same-model stage `60f40693...` (586 sources, 61 historical roots).
  Verify reuse using the closed package's own modules and mandatory final cold
  pass; prepare its unchanged-interpreter/common-capture family and paired
  writer/rollback bytes. Full-install deadline and live rollout remain open.
- [x] Complete optimized paired `933649c` activation under the original handoff
  guard and read back matching writer/native selection `60f40693...`. Bind idle
  learner and external owner to guarded source; compare effective paths and
  exact installer module bytes with the stage. Preserve service limits, model
  and exact retry bytes (attempts two). Natural publication/scoring and learner
  lifecycle verification remain open.
- [x] Verify post-alignment natural numerical recovery: the 02:20 forecast
  published with original 02:35 expiry, whole-root confirmation and validated
  retained preparation; thermal artifact remains unchanged. No cold numerical
  replay or sustained-performance claim is inferred from this single cycle.
- [x] Verify optimized release's natural one-hour thermal outcome scoring and
  whole-root numerical publication, preserving explicit unavailable thermal
  status in the 03:15 bundle rather than claiming all-domain success.
- [x] Verify retained capture configuration without data acquisition; reproduce
  nested learner admission refusal with a no-data child under original budgets.
  Preserve the distinction between this current defect and unproven historical
  failure attribution. Caps, reserves and activation retries are unchanged.
- [ ] Fix and qualify phase/child budget coordination and bounded deferred-worker
  reporting; diagnose unavailable thermal numerical preparation and verify the
  next normal learner run without manual fitting or retry resets.
- [x] Add conservative planned-child headroom to job admission and the canonical
  learner template, preserving caps/reserves/minima and default behavior. Retain
  collection exit 75 as normal learner deferral. Pass 85 regressions and a no-data
  parent/child probe under original budgets. Immutable deployment, effective
  installed child flag and normal scheduled capture/fitting verification remain open.
- [x] Add bounded operator-only thermal preparation diagnostics without changing
  numerical receipt/status contracts or independent-domain fallback. Pass seven
  focused actual-kernel and publication regressions in 76.27 seconds under the
  original managed test budget. Production diagnosis and root-cause repair remain
  open; the next immutable rollout needs matching component runtime/profile pins.
- [x] Qualify minimal release `a81a8ba` (85 admission and nine diagnostic cases),
  stage the unchanged model with 62 historical roots, and verify matching
  runtime-only contexts/family/writer plan. Preserve all source-upgrade refusals.
- [x] Diagnose actual owner rejection caused by the previous source-binding
  drop-in. Consolidate identical effective source/commands/caps in the full
  template; explicitly reconcile the proven prearm refusal and observe a later
  real reservation and manager restoration. Preserve the strict topology guard.
- [ ] Complete the single-thread guarded diagnostic rollout, verify effective
  learner child flag and full-template owner binding, then diagnose a natural
  thermal failure and verify normal scheduled learner behavior. Preserve the
  import-time pressure cancellation and actual resource-event evidence.
- [x] Retain actual 512 MiB limit-event evidence; remove overlapping outer
  orchestration imports using the existing lightweight reader and original
  quiet-window helper. Measure the next actual handoff at 325,906,432-byte peak
  with zero limit events under the same cap. Preserve its geometry refusal and
  verified original-family/writer/timer/retry restoration.
- [x] Extend installer history reuse through effective verification, preserving
  cold passes before reload and before completion inside rollback. Pass 53
  installer/lifecycle/dispatch and 91 source/serving/handoff regressions, including
  post-reload history-drift rollback and preparer-lease cleanup. Closed packaging,
  full-family timing and actual source activation remain open.
- [x] Qualify signed `9effd7b` in isolation (53 + 91 tests); stage unchanged model
  and 62 historical references; verify literal existing runtime descriptors.
  Measure real old/new family reads plus pre-reload/pre-commit cold passes in
  18.390 seconds with equal repeated reports and zero limit events.
- [x] Activate the complete reload scope through the original reserved geometry
  handoff; verify selected deployment `d298a711...`, matching writer revision,
  external restored receipt and active path. Peak 288,083,968 bytes with zero
  limit events under the unchanged 512 MiB cap. No model fit or manual starts.
- [x] Bind idle learner/full-template owner to the clean signed release and
  verify the effective learner child minimum of 256 MiB, exact original config,
  limits, retry bytes/attempts two and matching staged critical sources.
  Natural preparation, actual thermal diagnosis and normal learner verification
  remain open; awaiting common capture is not forecast publication.
- [x] Verify the first natural `9effd7b` capture/writer completion and exact
  confirmed 04:30 origin, original 04:45 expiry and original preparation.
  All nine products/eight component statuses are available, including thermal;
  preserve conditional quality and the unchanged fitted artifact. No replay ran.
- [x] Verify five live route responses and shared-state/performance APIs after
  activation, including selected producer revision and 400,631-byte public
  envelope. This does not claim browser geometry or sustained reliability.
- [x] Observe the next normal learner workflow (installed timer next due
  2026-11-04 07:50 UTC), retaining any real admission deferral separately from
  fitting/activation failure. Do not manually fit or reset retry counters.
  Reconciled from the original receipt and matching historical journal: 07:50
  deferred before fitting; 08:05/08:20 retried naturally and 08:35 hit the
  preserved start limit. No fit/activation success is credited to these attempts.
- [x] Qualify the two selected UI public-copy reads against absent historical
  originals, in-flight archived-file removal, namespace mutation and atomic
  pointer replacement. Pass 18 focused checks with zero limit events; bind
  128 source/config files and actual shared-mode HTTP responses to the selected
  UI. Preserve current/control files and all semantic dependency/lifecycle gates.
- [x] Qualify the analytics client-loss/server-COMMIT completion boundary before
  collection: existing process-exit tests prove file-lock release, not whether
  a repeatable-read census can miss a later server-side commit. Use a disposable
  PostgreSQL probe; do not delete originals or alter production rows to test it.
- [x] Reproduce a client-loss/late-COMMIT omission with the selected file reader
  and a disposable PostgreSQL 18.6 instance: exclusive file acquisition succeeds,
  the census stays at zero and a fresh reader later sees one committed row.
  Preserve experimental provenance, zero limit events and verified server stop.
- [x] Implement the shared writer transaction lock and separate read-only
  autocommit collector drain; pass 59 cross-repository checks. Verify actual
  candidate persistence/collector code refuses a census while COMMIT is in
  flight and includes the marker afterward in a second disposable cluster.
  Keep collection authority false and all production data untouched.
- [ ] Package/select the matching analytics transaction protocol, reconcile old
  writer sessions and verify roles/database identity and natural publication.
  Finish other consumer roots, lifetimes and collection/recovery qualification.
- [x] Cold-package separate publisher/collector roles, pass 69 checks and the
  closed PostgreSQL client-loss probe; verify actual privileges/database identity.
  Select the source environment at 05:35 UTC under job/publication exclusion with
  zero old writer sessions and unchanged commands, timer and resource limits.
- [x] Verify natural idempotent 05:37 completion separately from the new 05:42
  insertion (marker 1948659), reproducing exact immutable projection and clocks.
  Capture the live 633-reference/40-page census after server drain and verify
  deployed-reader refusal during 0.708-second exclusion. Delete nothing.
- [ ] Bind every live analytics parent and other consumer root into retention,
  qualify evidence lifetimes and collection/recovery. A dated census and
  selected transaction protocol do not authorize deletion or close S20/S22.
- [x] Qualify all 633 dated census projections: revalidate the pinned proofs and
  original signatures for 575 unchanged rows and reproduce all 58 added original
  projections in 10.287 seconds. Preserve the ended lease and lifecycle limits.
- [ ] Correct historical scorer dispatch compatibility: actual 05:36 refusal
  came from an old weather-context runtime entering a current worker despite
  equal fitted runtime and model helper. Include conditioning source closure
  in both selected-worker dispatch and current-worker history admission;
  qualify source, closed package and actual natural historical operation.
- [x] Reproduce changed provider/v1 conditioning-source misdispatch; require the
  full declared conditioning closure in both historical admission paths. Pass
  49 dispatch, lifetime, retained-worker and shared thermal schedule regressions
  in 26.62 seconds under unchanged limits. The production repair is not selected.
- [x] Stage signed minimal release 264805d with 586 sources and all 63 historical
  stages, preserving fitted artifact, receipt, protected/native sources and
  literal runtime descriptors. Pass all 49 checks against the sealed package
  (27.29 seconds; 170,823,680-byte peak; zero limit events), prepare its family
  and matching writer plan, and verify refusal of the actual old conditioning
  manifest. Preserve the first genuine admission deferral and unchanged limits.
- [ ] Activate the paired scorer release through the existing guarded handoff,
  verify effective writer/learner/owner bindings and observe natural historical
  scoring. Do not confuse sealed-package or metadata checks with deployment.
- [x] Verify the first guarded refusal occurs before reservation publication,
  preserves old selection/writer/path and has zero limit events. Correct only
  the new checkout's inherited group-write modes, preserve all bytes/Git state,
  and pass its strict 575-file owner snapshot before the independent retry.
- [x] Activate 264805d with the paired writer at 06:17:46 UTC, verify effective
  family and external restoration, and resume the publication path. Peak
  257,060,864 bytes with zero limit events under unchanged caps. Bind idle
  learner/full owner template and verify exact config, retry count two and
  critical source hashes. No model fit or manual forecast start occurred.
- [x] Refresh the stale private full-plan ledger from actual service bindings,
  retaining previous bytes and all 34 requirements/23 tasks. Keep completion,
  natural historical scoring and remaining scientific/lifecycle gates false.
- [ ] Verify natural publication from the new common capture and observe actual
  current/historical scorer operation, keeping scoped waiting and resource
  deferrals separate from numerical success. Observe the normal 07:50 learner.
- [x] Verify confirmed natural 06:20:15 issue/06:35:15 expiry from exact retained
  originals after the new writer completes. Record five available products and
  local thermal/forcing unavailability; no numerical replay or renewed clocks.
- [x] Locate the intermittent thermal handoff refusal at origin_capture:126.
  Compare exact failed/available retained temperature clocks: limiting receipt
  has 23.608 versus 35.943 seconds after issue; the available handoff took
  27.067 seconds. Preserve both capsules, original expiry and failed diagnosis.
- [x] Retain separate natural current/historical admission deferrals (06:21,
  06:26, exit 75) without claiming dispatch ran; distinguish the later successful
  06:28:20 battery waiting/performance slot from historical thermal scoring.
- [ ] Fix and qualify the early-temperature/late-handoff freshness margin using
  genuinely later original initial points through the existing collector and
  reused earlier history, or proven timing improvements. Preserve exact replay,
  original receipt expiry, acquisition budgets and default component isolation.
- [ ] Resolve sustained natural scorer admission timing under original guards
  before claiming current/historical operation or complete learning feedback.
- [x] Move the single native history/point query into the existing idle interval
  at issue minus 25 seconds; retain its ten-second lease and release the source
  lock before the unchanged late power phase at minus 15 seconds. Reproduce the
  early-query failure first; pass 112 affected collection/phase tests and 155
  recovery/dispatch checks, preserving all original clocks and query counts.
- [x] Review the exact 9effd7b/264805d scorer-only retention-policy equivalence;
  keep other/future sources unknown and protected. Pass 71 retention/lifetime
  checks. Assess actual 64 references/2,722 originals in 13.10 seconds: retain
  61 and prove three eligible for rotation retirement, with no archive deletion
  or selected-service change. Keep the incumbent in the next bounded dispatch.
- [ ] Cold-package the later-acquisition source with the original history proof
  and matching runtime-only descriptors. Verify optional proof forwarding in
  source-only handoff, complete guarded paired activation and demonstrate fresh
  actual thermal handoff before original receipt expiry. Preserve every other
  remaining revision-4 requirement and the normal scheduled learner workflow.
- [x] Stage minimal a91bb61 with 586 sources/62 history selections and unchanged
  model/receipt/configuration. Bind only the changed component runtime field;
  preserve weather/conditioning/gates. Pass sealed phase/history/recovery/handoff
  groups (112/71/155/91), zero limit events and exact source pins. Prepare its
  family/writer plan without selecting production.
- [x] Reproduce stale staged-proof refusal after normal index advancement. Add
  source-only derived proof refresh after scoring is paused; preserve the staged
  original and reject immutable drift/new retired dependencies. Pass six actual
  index/refresher cases. Preserve the a91bb61 package; the new helper needs its
  own immutable package and cold handoff qualification before rollout.

- [x] Stage the same-model fb08935 refresher package (586 sources/62 history
  selections) and compare every pin against the cold-tested parent. Only the
  source-upgrade helper differs; all runtime component sources match. Pass 97
  fresh sealed handoff/refresher/rollback tests in 70.86 seconds, zero limit
  events; preserve parent evidence and keep deployment separately unproven.

- [x] Verify fb08935's actual sealed component/weather/conditioning owners and
  prepare its real service family in 37.95 seconds. Validate exact paired writer
  acceptance and old-writer refusal; preserve all config/retry/resource bytes and
  exact learner/full-owner rollback material. Keep activation and real filtered
  handoff verification open.

- [x] Complete fb08935's real eight-step family/cold benchmark (18.93 seconds,
  zero limit events). Preserve the actual filtered private preview's 80-second
  deadline refusal and its unverified output; no installation attempted.
- [x] Reproduce repeated historical verification in private preparation with
  three failing cases; reuse the existing bounded transaction scope and retain
  a final cold pass. Pass 92 affected preparation/source/proof/install/rollback
  checks in 50.24 seconds. New immutable package and real preview remain open.
- [x] Observe the genuine 07:50 learner admission defer before fitting and its
  unchanged 15-minute automatic restart policy. Preserve evidence and include
  pending restart timing in private qualification-window observation.

- [x] Stage signed 6eb3f00 with unchanged model/configuration and 62 historical
  selections. Compare every pin to fb08935: only native handoff preparation
  differs. Pass 100 fresh cold handoff and 155 cold recovery tests, zero limit
  events, source pins unchanged; prepare the real family in 38.14 seconds and
  verify actual runtime owners, paired writer and original invariants.
- [ ] Complete real filtered preflight and guarded activation for 6eb3f00; verify
  natural later-temperature capture and full thermal handoff before expiry.

- [x] Complete the actual scoped private preview (60.28 seconds), family/cold
  benchmark (21.15 seconds), and separate production-pressure rehearsal (51.72
  seconds, 381 MB peak, zero limit events); retain combined-job limit events.
- [x] Attempt guarded paired activation and preserve the actual pressure refusal
  during post-geometry history refresh (25 memory.max events; no OOM). Verify old
  selection/writer restored, path/timers active, external owner terminal/restored,
  original config/retry/resource/entrypoint bytes preserved.
- [ ] Diagnose and correct the full geometry-plus-history process footprint under
  original caps/guards; repeat actual guarded activation only after qualifying
  that combined path. Standalone history rehearsal is insufficient.

- [x] Measure capped qualification/geometry/history with the original guard:
  40.45 seconds, 498.7 MB peak, zero limit events; identify substantial history
  file-cache footprint and distinguish missing full-controller topology.
- [x] Census the proof's 534 MB originals and implement immutable audit-read
  cache advice without changing bytes/custody/caps. Reproduce three failures;
  pass 83 affected checks plus six final focused checks. Keep source-only status.
- [x] Package and qualify the audit-cache candidate in the complete controller
  plus staged-worker topology before another activation attempt.
- [x] Observe existing learner start limiting at 08:35 after three admission
  deferrals; preserve the 13:50 normal timer without a reset/manual restart.

- [x] Stage signed 36e168c with 586 sources/62 history selections and unchanged
  model/configuration. Verify exact one-file production delta and unchanged
  retirement functions; pass fresh sealed history (83), handoff (100) and
  recovery (155) groups, zero limit events and unchanged source pins.
- [x] Verify staged numerical owners, real family (37.83 seconds), paired writer
  and original config/retry/resource invariants for the cache package.
- [x] Complete the inherited audit-cache repair through the full resident-controller
  rehearsal and final 8cf4fde guarded activation/natural before-expiry publication.

- [x] Complete the full resident supervisor/paired/native-controller/staged-worker
  rehearsal under original 512 MiB/24-task/600-second caps: 131.03-second worker,
  241 MB total peak, zero memory/task limit events, exact sealed modules. Preserve
  original lock/cancellation/pressure and 195/150-second opportunity gates; verify
  private handoff and all eight family/two cold checks without installation.
The unsuccessful 36e168c installation is superseded by the qualified 8cf4fde
descendant below; its original refusal/recovery evidence remains retained.

- [x] Verify actual 36e168c activation's resource correction (258.9 MB, zero limit
  events), preserve original geometry-cutoff refusal, and prove complete previous
  selection/writer/owner/timer/config/retry/resource recovery.
- [x] Reproduce duplicate full history scanning during file installation; return
  verified continuous custody instead. Pass installation/rollback (36), final
  custody/handoff (31), and remaining upgrade/refresher (75) checks while retaining
  proof/dependency drift refusal, every original guard and serialized schema.
- [x] Qualify and deploy the custody optimization with 8cf4fde; verify natural
  original-expiry thermal handoff. The complete shared-state plan remains open.

- [x] Stage signed 8cf4fde custody package with 586 sources/62 history selections;
  compare every source pin, preserve model/config and verify only two control
  files changed. Pass 100 sealed handoff checks (72.56 seconds), zero limit events.
  Retain the byte-identical history source's pinned 83-check inherited result.
- [x] Finish sealed custody/recovery, full-process and original-cutoff installation
  qualification for 8cf4fde; preserve the original full-plan scope and all guards.

- [x] Pass 161 sealed custody/recovery checks for 8cf4fde, zero limit events;
  verify actual runtime owners, real family (37.26 seconds), paired writer and
  original invariants. Preserve the first full-rehearsal private warm-cutoff
  refusal and zero-limit-event resource report.
- [x] Complete the distinct selected-family full rehearsal with the same stricter
  cutoff; input/test-report references are inherited, not new test executions.
  Preserve the separate earlier-window admission expiry without execution credit.

- [x] Retain bounded earlier-window admission expiry and selected-family setup
  refusal before worker launch; verify original owner restoration, writer bytes,
  publication path/timers and zero limit events.
- [x] Complete corrected selected-family reservation rehearsal using a separate
  guarded lead wait and unchanged approved helper; verify its full benchmark,
  recovery and unchanged selection before actual rollout.

- [x] Complete corrected 8cf4fde full rehearsal in 163.79 seconds, peak 273 MB,
  zero limit events; verify eight family/two cold checks (20.21 seconds), original
  family/timer restoration and terminal owner. Pin exact successful references
  separately from preserved failures and activation operator sources.
- [x] Complete actual guarded 8cf4fde paired activation with a conservative
  pre-reservation idle opportunity; retain all original source gates, limits and
  cutoff, then verify natural publication and normal learner/control bindings.

- [x] Select 8cf4fde through actual paired source/writer lifecycle at 11:08:53 UTC:
  peak 271.6 MB, zero limit events, original cutoff passed, owner restored and
  terminated, path/timers active. Verify normal/control bindings, exact critical
  source bytes and unchanged model/config/resource/retry budget at 11:09:17 UTC.
- [x] Verify genuine post-activation thermal preparation/publication before
  original expiry and subsequent normal learner/scorer operation; retain all
  remaining full-plan acceptance gates.
  Reconciled against original 8cf parser/model/root/confirmation and retained
  normal scoring/learner receipts. Initial-receipt handoff expiry and later
  bundle publication expiry are verified separately; later normal retraining
  uses its own source/model evidence. Sustained/full-plan gates remain open.

- [x] Verify first genuine 8cf4fde scheduled 11:10:15 UTC publication: confirmed
  original state, all nine numerical products/components available, unchanged
  thermal model; late initial query 25 seconds before issue, thermal handoff
  27.99 seconds after issue with at least 11.95 seconds original receipt margin.
  Keep later root commit distinct; no clocks/expiry renewed or manual restart.
- [ ] Observe subsequent normal scoring and the unchanged 13:50 UTC learner
  workflow; complete every remaining original full-plan requirement.

## Historical time-weighted feature support

- [x] Add explicit v3 held-time mean through the common feature/dataset entry
  point; preserve v1/v2 replay, native units, exact source/availability/expiry,
  bounded predecessor reads, invalidation barriers and source epochs.
- [x] Reproduce 13 absent-transform failures; pass 67 affected tests and 19
  subtests, including exact serving-vector reconstruction and microsecond
  coverage conservation, within original resource limits.
- [ ] Qualify actual retained-history v3 reconstruction and eventual model
  serving integration; complete remaining S10 and full-plan acceptance.

- [x] Add strictly read-only ledger access with original/index verification and
  SQLite mode=ro; reproduce eight absent-mode failures and verify no repair or
  mutation in missing/corrupt/pending/contended cases. Pass final 77 affected
  tests and 11 subtests under original resource limits.
- [x] Reconstruct v3 from actual retained 11:10 issue and 10 battery-power facts:
  exact replay equality, explicit null for 2,417.665 seconds missing coverage;
  retain originals/pins and unchanged native selection. Do not claim as-served
  vectors, continuous thermal history or fitted-model improvement.

- [x] Verify actual 11:31 UTC scheduled shared thermal report by exact retained
  reconstruction: 18 indexed origins, four current-cohort one-hour scores, two
  pending one-hour and one pending six-hour job; later horizons not mature.
  Preserve pending status and separate runtime continuity from skill promotion
  or raw-query replay qualification.

## Typed temperature receiver context

- [x] Trace actual retained temperature clocks; preserve unknown physical
  observation time and bind distinct derived receiver-proxy fields from the
  existing original source, without acquisition or numerical-input changes.
- [x] Add v2 native fact identity with first-interpretation/source retention,
  query-wrapper deduplication, conflict/backdating refusal, explicit corrections
  and unchanged v1 behavior; integrate the existing opt-in history path.
- [x] Pass 95 focused tests/19 subtests and 84 handoff/physical-driver/feature/
  episode tests/11 subtests (overlapping groups); qualify three real retained
  contexts in an isolated history with exact repeat/read-only replay, no
  physical-clock inference and no historical availability backdating.
- [x] Finish complete profile/intake/original verification after immutable-mode
  correction: 50 profile/intake/preparation checks (64.59 seconds) plus all 17
  retained-original/replay checks (39.74 seconds), each within 90 seconds.
  Preserve the combined timeout without passing credit or cap increases.
- [ ] Cold-package/review the expanded source profile, qualify v2 consumers,
  perform guarded rollout and observe natural context ingestion before claiming
  installation; all original full-plan gates remain open.

- [x] Prepare signed clean 9dc0a1d source on actual selected 8cf4fde baseline:
  exact eight-production/seven-test port, all other tracked content unchanged;
  pass 104 cold-source tests and 20 subtests (2.45 seconds). Keep source
  profile rebinding, full cold profile/original checks and deployment pending.


- [x] Cold-package 9dc0a1d with all 63 historical selections and 588 sources;
  preserve fitted model/configuration and review runtime-only profile rebinding.
  Pass 50 complete cold profile/intake tests and 17 original/replay tests under
  original independent 90-second limits; prepare the matching real family.
- [x] Qualify old-reader v2 index-rebuild refusal on an isolated retained ledger;
  verify new-reader exact recovery and original preservation. Prepare rollback
  writer with only optional history ingestion withdrawn; no production rollback.
- [x] Complete sealed receiver/recovery/handoff checks and full resident-controller
  rehearsal, then guarded activation and genuine natural context ingestion;
  preserve all remaining S00–S22 requirements and original rollout gates.


- [x] Pass sealed 9dc0a1d receiver (57), recovery (161), and handoff (100) groups
  with exact sealed imports, unchanged 588 source pins and zero limit events.
  Keep the byte-verified 83-check native-history result explicitly inherited.
- [x] Complete full-controller/external-owner rehearsal and actual guarded
  source/writer activation; observe natural v2 ingestion and normal workflows.


- [x] Verify exact staged component/weather/conditioning owners; account for the
  installed user-unit shared-history reference in a scoped consumer inventory.
- [x] Pass full resident-controller rehearsal: 78.678-second worker, scope peak
  248,840,192 bytes, zero limit events; eight family/two cold checks in 19.310
  seconds. Preserve full history, original cutoff/gates/caps and selected family;
  verify external owner restoration/termination and restored timers.
- [x] Finish guarded paired activation and actual natural v2 context ingestion;
  retain complete plan scope, remaining serving integration and operational gates.


- [x] Activate 9dc0a1d source and matching writer at 13:42:19 UTC through the
  existing paired reservation lifecycle: peak 224,550,912 bytes, zero limit
  events, original model/cutoff/caps preserved; verify owner restoration and
  path/timers active. Bind idle normal learner/full owner template; verify
  original configuration, retry bytes and service properties at 13:42:33 UTC.
- [x] Verify first genuine post-activation v2 context ingestion, original-clock
  numerical publication, and subsequent normal learner/scorer operation.


## Home freshness presentation

- [x] Remove telemetry-freshness alerts from Home's header winner, count, list
  and live announcements; retain existing freshness computation and alerts on
  other pages. Keep battery faults and other operational alerts visible.
- [x] Verify Home-to-Energy route changes and battery-fault priority in focused
  header/console tests; package/build and live release selection remain pending.
- [x] Deploy the isolated Home freshness presentation and verify served source,
  original configuration/resources and live route behavior.


- [x] Verify first genuine 9dc0a1d 13:45:15 UTC issue: confirmed shared state,
  all nine products/components available, unchanged thermal model and original
  thermal expiry margins. Read-only reconstruction proves three naturally
  ingested derived v2 receiver facts, no inferred physical measurement clocks.
- [x] Observe unchanged 13:50 UTC learner invocation and original admission exit
  75 (reserved shared headroom); retain exact journal without fit/promotion
  credit, manual restart, counter reset, timer change or ceiling increase.
- [ ] Resolve sustainable normal learner admission/operation within the original
  budgets and complete every remaining original S00–S22/Q01–Q34/G0–G7/H01–H06
  acceptance item; no full-plan completion is implied by this rollout.


- [x] Deploy signed Home freshness UI 20fc336; preserve exact configuration and
  service limits. Pass 20 focused tests/build and actual Home/Energy/Home browser
  checks at 1280×720 and 1340×800: zero errors/mutations/overflow, ten Home weather
  icons. Retain failed custom 64-task browser attempts; original runner default
  96-task profile passes at 78 tasks, 472,961,024-byte peak, zero limit events.


## Sustainable normal learner admission

- [x] Trace actual scheduled/retry admission and quiet windows from read-only
  kernel counters; preserve original 512–2048 MiB/256 MiB child request.
- [x] Reproduce missing bounded-wait behavior with 17 failing checks; implement
  explicit default-zero wait capped at 120 seconds, unlocked resampling,
  cancellation and no retry after spawn or terminal child exit.
- [x] Finish CLI/cold-source/benign-process qualification, deploy only the
  reviewed normal-learner launcher option without numerical source/model,
  timer/counter or ceiling changes, then observe normal operation.


- [x] Pass 71 affected and 71 cold admission checks; qualify an actual benign
  process after genuine prestart refusal with unchanged native import resolution
  and zero limit events. Retain source-only numerical/model boundaries.
- [x] Bind signed launcher b3110f1 and explicit 120-second wait at 14:22:13 UTC;
  preserve selected 9dc0a1d numerical source, all original properties/counters,
  exact 14:35 restart and original model. No service manually started/restarted.
- [x] Observe actual original automatic retry, admitted execution, model/fit
  disposition and serving continuity; keep every full-plan acceptance gate open.
  Original 14:35 retry disposition is start-limit refusal before launcher/fit.
  The follow-up admitted execution is the later unchanged 20:06 automatic retry:
  bounded-wait launcher, native fit/activation and natural 20:20 complete issue
  verify independently. No original refusal is relabeled as a successful run.


- [x] Verify original 14:35 retry was blocked by unchanged systemd three-start/
  three-hour limit before launcher execution; retain terminal observer/journal
  without fit/wait credit or resets. Next regular timer remains 19:50 UTC.
- [x] Refresh installed rule/Item originals (44/467); capture all eleven actual
  installed JS files including ten opaque REST callback declarations. Parse
  38 JS sources with an audit-method fixture and no target-code execution.
- [ ] Resolve 164 dynamic Item operations, the inline DSL source, and remaining
  service/HTTP/analytic consumers before claiming complete inventory/retirement.
  Normal admitted training and all other original plan gates remain open.


- [x] Add bounded, non-executing immutable-string binding evidence with lexical
  scopes/hoisting/shadowing and explicit unknown mutable/runtime targets;
  reproduce 17 missing-module test failures and pass final 18 method checks.
- [x] Requalify all 39 retained sources: resolve 50 of the original 164 operation
  records, retain 114 unresolved; review the exact native MPPT DSL mapper as
  preserved source integration. Keep expanded diagnostics/counts separate.
- [ ] Qualify remaining dynamic bindings/call graphs and service/API consumers;
  complete migration/retirement, normal admitted training and every remaining
  original full-plan requirement before claiming completion.


## Archive retention continuation, 2026-11-04

- [x] Reconcile the approved 4c16de3 recovery against retained activation/natural publication evidence and a fresh read-only status; keep source, deployment and bounded observations separate.
- [x] Qualify inherited explicit lifecycle proposals and segmented catalog capture with affected regression checks; preserve the original dirty implementation worktree.
- [x] Verify callbacks cannot change captured custody metadata; check complete directory coverage and pointer classification; refuse incomplete or changed scans without writing archive bytes.
- [x] Deliver a reproducible read-only archive audit command, exact test evidence and remaining-work report; do not select lifecycle durations, collect originals or claim full-plan closure.


Recovery reconciliation: the earlier approval refusal above was superseded by
`artifacts/shared-archive-recovery-release-20261104-v2.local/USER_APPROVAL.json`
(17:01:49Z), successful guarded rehearsal and paired activation (17:38:50Z).
The first fresh 17:40:15 issue and 18:01:14 readback establish restored numerical
publication within the approved 4 GiB budget. No new activation was performed
by this continuation. See `docs/operations/household-state-resumption-20261104.md`.
The lifecycle/scan source inherited from the dirty implementation worktree is
qualified in this isolated continuation; its original files remain unchanged.
The original S00–S22 milestone boxes remain open.

Final continuation checks: 129 archive/audit checks and 52 existing retention
consumer checks pass under unchanged resource admission. A complete optimistic
live scan refused concurrent namespace mutation and produced no catalog;
full stable live inventory/consumer/lifecycle/collection acceptance stays open.


## Stable archive evidence and dated roots

- [x] Add bounded private archive snapshot capture through the existing read lock; preserve original bytes/metadata, refuse contention or source mutation, and release exclusion before parsing.
- [x] Verify snapshot completeness, copy identity, partial-failure behavior and frozen catalog parity with meaningful source tests and unchanged resource limits.
- [x] Capture and parse a complete dated production archive snapshot without modifying production; bind available complete analytics census parents and report ended-lease/unknown-consumer limitations explicitly.
- [x] Record exact source tests, real capture/catalog/root evidence, preservation and remaining retention/collection gates; retain all original S00–S22 acceptance requirements.

- [x] Measure live host/pool/sibling usage and qualify the user-authorized adaptive audit memory increase, preserving the 3-GiB host reserve, 6-GiB pool ceiling, no-swap policy and original time/task limits; retain original pressure evidence.
- [x] Qualify partitioned archive metadata within the existing 16-MiB document limit and unchanged graph/object bounds; preserve the dated flat catalog and dependency closure before further growth prevents flat capture.

Dated snapshot evidence: 11,467 objects / 2,202,514,929 bytes, all 745 census
parents bound, every object retained and zero collection candidates. All 23
parse jobs have zero memory/PID-limit events; original copy/readback pressure
is retained separately. The user-authorized 1,536-MiB adaptive audit rerun has
zero limit events and minimum host available memory above 5.04 GiB. The ended
source lease, unknown other consumers/lifetimes, tight metadata bound and all
original full-plan gates remain open. See the archive snapshot runbook.


## Catalog pages implementation

- [x] Implement bounded catalog pages and manifest with exact v2 logical identity, complete dependency closure, failure refusal and historical flat compatibility.
- [x] Assemble paged catalogs from bounded capture segments without rebuilding a giant JSON document; preserve original source/namespace checks and total graph/object bounds.
- [x] Verify protected planning and full analytics census binding give exact flat/paged parity; qualify changed/missing pages, large metadata and interrupted outputs with source tests.
- [x] Qualify actual retained catalog/root parity and resource use under measured adaptive admission, retain frozen source/evidence, and report remaining live consumer/lifetime/collection gates separately.


Paged catalog qualification: signed source c3f12a3 retains exact flat identity,
rows, 745 old bindings and original protected-plan equality. The fresh logical
catalog is 16,978,176 bytes, correctly refused by the unchanged flat guard, and
successfully assembled as 46 documents no larger than 938,983 bytes. All 753
fresh census references bind; every one of 11,637 objects remains retained and
there are zero collection candidates. Parse/assembly/binding/planning/operator
jobs have zero limit events; copy/readback cache-pressure results remain
explicit. Current HTTP state/marker and daily API readback are verified. See
`docs/operations/household-state-catalog-pages-20261104.md` and its private
qualification package. No production deployment, policy selection or collection
occurred; every remaining original live-consumer/lifetime/recovery and S00-S22
gate remains open.


## Full-plan continuation: receiver bindings

- [x] Add bounded immutable Item receiver alias proofs; verify shadowing, mutable/reference/factory refusal, cycles and depth bounds with the complete method suite.
- [x] Reanalyze the same hash-verified 39 retained sources; account for every original dynamic operation and retain missing-target and remaining-consumer results without execution or retirement claims.


## Full-plan continuation: typed receipt meaning

- [x] Reproduce explicit receipt entity/scope/unit contradictions, reject them before normalization, and verify matching receipt declarations preserve existing field bytes.
- [x] Verify affected contract/source-adapter/legacy-snapshot/evidence regressions plus retained expiry clocks and field-group skew; keep source and deployment qualification separate.


## Full-plan continuation: comparison policy custody

- [x] Reproduce the omitted comparison-policy identity; retain a bounded detached full policy and digest in versioned comparison reports, with explicit unverified freeze custody and no model selection.
- [x] Verify affected H01/H04/H06/thermal evaluator regressions; deterministically replay original H01/H06 datasets with identical original metrics/folds/decisions and unchanged original bytes.


- [x] Observe the unchanged 19:50 UTC learner invocation; distinguish its admitted AC-profile fit from incomplete native training, retain original result/journal evidence and preserve automatic retry without manual starts or counter resets.


## Full-plan continuation: closed helper calls

- [x] Add bounded non-executing closed local helper argument proofs with correlated callers; refuse escaped/mutable/unknown/recursive/script-mode/dynamic cases and qualify the complete method suite.
- [x] Reanalyze all 39 hash-verified retained sources with final method identity; account for original operation groups, retain remaining diagnostics and verify every resolved Item against the captured registry without migration/retirement claims.


## Normal automatic retraining qualification

The 20:06 UTC automatic retry completed fitting/activation and subsequent
normal scoring. Its first 20:15 issue had explicit unavailable extended PV;
the 20:20 issue recovered all components naturally. The exact retained proof in
`docs/operations/household-state-normal-retraining-20261104.md` closes only the
launcher and receiver workflow follow-ups above. All original full-plan
requirements and unresolved consumer, scientific, horizon and retention gates
remain normative and open wherever not independently proven.


## Shared thermal residual candidate continuation

- [x] Add identified retrospective prediction receipts without weakening prospective availability checks; reuse the existing residual fitter for H02/H03 air-endpoint candidates with mature whole-day folds and matched ablations.
- [x] Retain original forecast-origin/cohort metadata; qualify explicit baseline-family comparison across routine refits while isolating runtime/sensor/target epochs and protecting immutable inputs from callbacks.
- [x] Deliver the bounded private read-only experiment CLI; verify deterministic replay and revalidate retained source support without substituting observations, selecting a model or claiming full S13 acceptance.


## Original-input thermal reconstruction continuation

- [x] Reconstruct registered receiver-temperature context from original retained input bytes with separate interpretation time, unchanged physical-clock uncertainty and no history fact creation or backdating.
- [x] Add v3 mixed provenance vectors with explicit unbound roles and strict measured position/duration gates; verify existing v1/v2 output bytes and affected feature/dataset/experiment regressions.
- [x] Deliver the bounded private reconstruction CLI; join and replay all five pinned original scores against confirmed archived inputs, retain exact custody, and evaluate the reconstructed dataset without fitting or production changes.

See `docs/operations/household-state-thermal-reconstruction-20261104.md`.
The five-row reconstruction supplies three receiver-context inputs per origin.
Action roles remain explicitly unbound by its declared policy; source absence
and scientific or action qualification are not inferred. Every remaining
original full-plan requirement stays open until independently proven.


## Later natural scoring and retained horizon proof

- [x] Verify a later normal all-component issue against API, immutable state, whole-root confirmation and same-state daily-PV response, preserving actual model/source/expiry identities.
- [x] Retain normal energy/thermal scope results and service exits; replay original naturally scored 1/6/12/24-hour shared thermal outcomes through the deployed parser using retained target/comparator queries without acquisition or inference.

The 21:30 issue and four-horizon receipt replay are documented in
`docs/operations/household-state-normal-retraining-20261104.md`. These are
finite natural-operation and original-receipt proofs, not new-model skill,
full lifecycle/recovery or full-plan acceptance. All remaining original gates
stay open.


## Closed-helper spread correctness

- [x] Reproduce positional parameter misbinding from spread callers and mixed literal/spread call sets; refuse spread calls without evaluating target code.
- [x] Verify all 37 analyzer tests and reanalyze the same hash-verified 39 sources, preserving the 74 unresolved original operations and all remaining consumer/retirement gates.


## Exact historical lifecycle milestone reconciliation

The three older fulfilled follow-ups are now checked against their retained
evidence rather than being left open alongside their completed successors:

- Runtime-only archive-health profile binding: revalidate the original profile
  hash and activation, then the dated 01:25:15 natural state/health result for
  source `2f0aed9`. This does not extend that historical headroom observation.
- Bounded terminal receipt acquisition: revalidate the original pin and replay
  all 557 retained receipts to identical report bytes and the original censored
  899.949/900-second accounting. The held-power semantics remain explicit;
  measured interval means, charging milestones and capacity are still unproven.
- Analytics client-loss boundary: revalidate the original omitted-COMMIT probe,
  candidate refusal/inclusion counter-case and closed-package counter-case.
  Each disposable PostgreSQL instance stopped, no production database was
  contacted by those probes, and collection authority remains false.

Private pins, assertions and exact receipt replay are retained in
`artifacts/shared-lifecycle-checklist-20261104.local/RECONCILIATION.json` and
`PROFILE_BINDING.json`. Current consumer roots, lifetimes, collection/recovery,
full S20/S22 and all other remaining original requirements remain open.


## Collection transaction and recovery implementation

- [x] Implement bounded no-clobber quarantine, durable decision and recovery after explicit qualified selection/authorization; preserve default refusal of current unqualified plans and actual owner exclusion.
- [x] Qualify disposable archive collection, byte-preserving rollback, committed completion and real process-loss boundaries; verify metadata/namespace/input-change refusals and affected retention regressions without production collection.
- [ ] Integrate the engine with complete live roots, analytics drain, approved lifetimes and collection authority; qualify operational quota, recovery and rollout before selecting a collector or closing full lifecycle gates.

See `docs/operations/household-state-collection-transactions-20261104.md`.
The 178 warm and 178 closed-copy checks include 38 new engine cases and eight
actual abrupt-child-exit boundaries. The dated real 11,637-object plan is
refused before any operational callback or mutation. Current unqualified flags,
unknown lifetimes, complete live root/authority integration and every broader
original lifecycle, retirement and full-plan gate remain unchanged.


## Analytics session to collection integration

- [x] Expose a backward-compatible live analytics collection session, bind its exact pinned census including complete empty snapshots, and retain actual owner exclusion through engine invocation without qualifying current false authority flags.
- [x] Verify ended-session/stale-census/root-removal refusals and the real disposable PostgreSQL late-COMMIT/drain/census/collection sequence; retain original nonempty binding behavior and production state.
- [ ] Qualify complete operational root/lifecycle/authority admission and select the coherent collector/runtime only after all existing collection and recovery gates are satisfied.

See `docs/operations/household-state-analytics-collection-session-20261104.md`.
The 241 affected and 241 closed-copy checks, byte-identical dated 753-row
binding and final closed PostgreSQL/engine probe qualify this scoped bridge.
Complete current roots, lifetime/authority admission, deployment, operational
collection and all remaining original lifecycle/full-plan gates stay open.


## Closed scalar configuration records

- [x] Add bounded non-executing constant-record property proofs only for closed scalar records; refuse writes, escapes, aliases, dynamic keys/scope, accessors, methods and unsupported constructors.
- [x] Verify the full analyzer method suite and reanalyze the same pinned installed-source capture; retain every unresolved operation and loaded-runtime/service/retirement boundary.

See `docs/operations/household-state-consumer-inventory-20261104.md`.
All 50 method checks pass. The same 39 pinned sources account for 100 of the
164 original dynamic records, leaving 64 original records and 76 expanded
diagnostics unresolved. This source inventory does not change actual owners,
qualify runtime loading, migrate consumers or retire any producer. Every
remaining original full-plan requirement stays open.


## Closed Item-return helper flow

- [x] Follow synchronous closed one-return Item helpers through receiver calls and immutable aliases, preserving exact caller correlation and refusing escaped, mutable, recursive, asynchronous, generator and unsupported bodies.
- [x] Verify complete analyzer regressions and same-original source accounting; retain unknown receiver/mutation/runtime/retirement boundaries without executing installed code.

See `docs/operations/household-state-consumer-inventory-20261104.md`.
All 63 method tests pass; the same captured sources resolve 106/164 original
operations with no regression, leaving 58 originals and 70 expanded diagnostics
unresolved. This qualifies source analysis only; runtime, migration, retirement
and all remaining original full-plan gates stay open.


## Shared numerical execution monitoring

- [x] Measure actual common-cache graph invocations, inference attempts/completions/failures, reuse, missing dependencies, guard refusals and elapsed monotonic graph-call time with bounded identified records; preserve numerical wires, keys and guards.
- [x] Verify cache reuse, independent replay, failures/restarts and actual common specialist paths with instrumentation; document measurement scope and leave API/queue/drift, operational alarms and full S20 acceptance open.

See `docs/operations/household-state-graph-monitoring-20261104.md`.
The final graph has 97 warm and 97 closed-copy checks with two subtests each;
26 additional closed-copy restart/custody/monitoring checks pass. The old weather
restart fixture fails the same namespace gate under the parent graph; its repair
uses a literal staged source and removes its byte-validator stub. Current graph
results, keys and guard behavior remain unchanged. Production selection,
monitor persistence/API/queue/drift/alarms and all original S20/S21/full-plan gates
remain open.


## Persist measured numerical execution in existing worker results

- [x] Attach bounded identified opportunity observations to existing component/common worker result reports and last-result persistence; preserve result/publication status, numerical originals and clocks, with explicit truncation and observation failure.
- [x] Verify normal, partial, post-publication failure and retained recovery paths, including zero new inference after recovery and report-save failures; keep production selection and remaining full S20 gates open.

See `docs/operations/household-state-execution-results-20261104.md`.
The final 111 cold unit, 26 cold restart/custody and nine independent cold thermal
cases pass. Actual private CLI checkpoint bytes and report identity are retained.
The execution report is bounded to 8 KiB and the existing result checkpoint to
16 KiB; unknown API/query counts, failure/delivery distinctions and process-local
restart semantics remain explicit. Production selection and every remaining
original S20/S21/full-plan requirement stay open.


## Execution monitoring runtime qualification

- [x] Prepare a signed minimal deployed-source candidate and unselected same-model immutable stage, matching runtime-only descriptors and exact paired entry-point/rollback artifacts; preserve current models, inputs, lifetimes, limits and originals.
- [x] Verify minimal and closed-stage execution/recovery checks, original numerical parity and read-only family/controller qualification before any selection change.
- [ ] Select the coherently qualified monitoring runtime through the existing guarded release owner and verify normal persisted observations, consumer continuity and actual rollback boundaries before claiming operational monitoring acceptance.

See `docs/operations/household-state-execution-runtime-20261104.md`.
Minimal signed source `d1c74ad` and the original-source rollback package preserve
the same model/configuration. Closed-stage 111 unit, 26 restart and 124 family
checks pass, with seven dated original outputs matching exactly and repeatable
real three-family/cold-dispatch verification. The rollback retains the candidate
among its unchanged-bound 63 references. No source selection or unit mutation
occurred. The real bounded full-controller/reservation rehearsal, guarded paired
activation, normal live observations and all remaining original gates stay open.


## Closed Item receiver parameters

- [x] Follow proven Item receivers through closed helper parameters and immutable receiver aliases, preserving caller correlation and rejecting mutation, missing/unknown/spread callers, recursion and escaped helpers.
- [x] Verify complete analyzer regressions and reanalyze the same original source capture without executing installed target code; keep loaded-runtime, migration and retirement acceptance separate.

See `docs/operations/household-state-consumer-inventory-20261104.md`.
All 75 method checks pass. The same 39 sources resolve 111/164 original records,
with five new resolutions, no regression and 53 originals/65 expanded diagnostics
still unresolved. This is source analysis only. The operational controller
rehearsal separately awaits explicit approval after automatic review rejected
its live timer pause before launch; no service action was performed.


## Closed function-local Item aliases

- [x] Prove one initialized function-local let/var Item alias only when captured-source references follow its initializer within the same function/declaration scope and no writes, redeclarations, loop initialization or dynamic scope occur; retain unknown mutable scalars and globals.
- [x] Verify positive and refusal cases plus same-original inventory accounting without target-code execution or runtime/migration/retirement claims.

See `docs/operations/household-state-consumer-inventory-20261104.md`.
The 87 method checks pass. The same captured source set now resolves 113/164
original operations with no regression, leaving 51 originals and 63 expanded
diagnostics unresolved. No target code or live service action was executed;
all broader loaded-runtime, migration, collection and original gates remain open.

## Current registered rule-source custody

- [x] Capture bounded GET-only rule/Item metadata around a stable installed-JavaScript file inventory, compare current execution definitions to the original capture, and preserve actual observation clocks and source signatures.
- [x] Inspect registered configuration source texts against exact captured function spans, retaining ambiguity and unbound closure/module authority; document current evidence separately from historical source analysis and retirement eligibility.

See `docs/operations/household-state-rule-source-custody-20261104.md`.
Both scoped custody tasks are complete; loaded runtime, full consumer inventory,
migration, retirement and all original acceptance gates remain open.


## Native quantity source review evidence

Continued the existing open installed-rule helper/consumer review without closing
its broad task. The exact retained native MPPT scaler contains 30 literal raw to
scaled paths; all 60 endpoint declarations match their expected Number/dimension
metadata. Full source review preserves its measured acquisition/scaling owner,
conditional state writes and separate status Item. Source-specific evidence also
records numeric-prefix parsing, missing local freshness validation and DC-bus
energy semantics. Generic analyzer unknowns remain unchanged; loaded runtime,
consumer migration and all-source inventory completeness remain open.
See `docs/operations/household-state-native-quantity-review-20261105.md`.


## Projection parent custody and S19 integration checks

- [x] Reject a withheld advice envelope that loses either its original advisory identity or expiry, while preserving paired expired advice references and independently available storage.
- [x] Verify the six named S19 projection invariants through source checks and real disposable committed-state/delivery/transport/reader integration, without claiming live consumer migration or production activation.

45 affected checks pass; initial two orphan-reference failures are retained.
See the November 5 source-qualification section of
`docs/operations/household-state-projection-rollout-20261101.md`.
This closes the two scoped source tasks only; production selection and full
consumer migration/retirement remain open.

## Observation-clock and epoch monitoring

- [x] Preserve original field clocks/source and mapping epochs in state-health output, distinguish original expiry/native-age/missing-clock reasons, and compare only an exact retained predecessor without treating registered-field availability as qualified predictive coverage.
- [x] Add read-only state-health inspection to the existing audit command; verify missing/corrupt predecessor and pointer/mode refusals, unchanged original files and existing monitoring, then retain a dated live sample separately from production monitor activation.

92 affected checks pass. One read-only live sample retains the exact predecessor
and original clocks: forecast valid, six field validities expired and three
physical observation clocks unavailable. This is dated committed-snapshot health,
not proof of live telemetry failure or continuous monitor deployment.
See `docs/operations/household-state-observation-monitoring-20261105.md`.
All remaining S02/S05/S20 and full-plan gates remain open.


## Current observation cadence finding

The existing open S02/S05 fresh-observation integration remains incomplete.
Read-only capture at 01:17:12 UTC proves five valid newer same-stream native
energy observations while their committed counterparts had expired. Effective
path properties show only forecast-capture readiness; the source-only consumer
still receives a bounded original forecast handoff. Preserve its 85-second gate
and original receipts; neither stale trigger restoration nor expiry extension
qualifies a fast observation route. Implement and separately qualify that route
through the existing sole publication owner with complete source/archive custody.
See `docs/operations/household-state-observation-cadence-20261105.md`.
No production changes or broad task completions are claimed from this diagnosis.

## Observation-only preparation from acquired originals

- [x] Prepare an immutable observation-update capsule from the existing complete PowerSnapshot receipt and original declared energy configuration, replay exact original decoding and preserve source clocks without any forecast opportunity, acquisition, model evaluation or publication authority.
- [x] Preserve explicit incomplete-source fields only under opt-in, keep existing default adapter bytes and closed public context, and qualify independent current-snapshot assembly with exact original forecast preservation plus declared-runtime/predecessor replay refusals.

162 affected tests and two subtests pass; one actual retained source frame has
byte-identical default adapter replay against the selected immutable version.
This completes preparation source work only. Shared archive custody, actual
readiness/publisher integration, source selection and natural fast observation
updates remain mandatory under the existing open S02/S05/full-plan tasks.
See `docs/operations/household-state-observation-update-20261105.md`.

Actual retained-input qualification for the observation preparation additionally
produced a private 190,229-byte capsule and exact separate-interpreter replay.
At its actual later clock all nine physical fields remained unavailable; no TTL
was refreshed. Exact old forecast preservation and stable source/pointer checks
pass. This is diagnostic source evidence only, without a fresh source feed,
executing-runtime qualification, production history/advice or publication.

## Observation-update archive custody

- [x] Retain/read exact observation-update capsules through existing shared blob storage, publication exclusion and aggregate byte/object/disk bounds; return identified actual-clock custody receipts without pointer/readiness/source-selection changes.
- [x] Register self-contained observation capsule dependencies in the archive catalog, preserve unknown lifetimes, and qualify ordinary quota/custody refusals, real interrupted-process recovery, flat/paged/segmented compatibility and exact actual-capsule cold readback in disposable archives.

166 affected checks pass; the 36-check custody suite also verifies the new
capsule itself through segmented catalog capture/reassembly. Actual private
capsule retention adds exactly 24,926 bytes, preserves the disposable pointer,
and has exact separate-process readback. No production archive or pointer changes.
See `docs/operations/household-state-observation-custody-20261105.md`.
State-to-capsule publication binding, current source/decoder selection, history,
advice, readiness/recovery and natural fast observation integration remain open.

## Observation-original publication binding

- [x] Bind an observation-derived snapshot to exact retained originals before existing-owner pointer exposure, enforce original availability/predecessor/producer/native ordering and shared quota/disk accounting, and inherit custody across unchanged-snapshot forecast/advice continuations.
- [x] Qualify missing/mixed/corrupt originals, dropped dependencies, competing preparations and actual pre/post-pointer process exits; preserve as-issued forecasts, public context and default legacy publication behavior without production activation.

271 affected checks pass, including 25 transaction cases and real exits before
and after durable pointer replacement. Original custody survives unchanged-
snapshot continuations; mismatch/quota/native-order failures leave the old pointer.
See `docs/operations/household-state-observation-publication-20261105.md`.
Fast-observation scheduling must still preserve a common forecast opportunity
when the current physical frame has advanced; no production source is activated.

Actual retained-receipt qualification additionally verifies marker-before-pointer,
unchanged custody on a second isolated state publication, exact original native
clocks/references and flat/paged catalog identity. All nine physical fields remain
unavailable at the actual later clock. The actual older packaged reader accepts
the public body read-only; old writer/archive rollback remains unqualified.
No production source, archive, device or service changed.

## Captured forecast with newer committed observations

- [x] Preserve a completed original forecast capture when a newer snapshot has verified observation-original custody, retaining current facts as the exact publication predecessor while qualifying/consuming only the frozen original model inputs.
- [x] Verify distinct current/original SoC, captured/preparing/prepared recovery, already-selected reuse, missing/unbound capture refusal and in-flight predecessor-race refusal with no numerical recomputation; keep original source/deadline guards and production selection unchanged.

## Existing-owner observation consumption

- [x] Consume a retained observation capsule through the existing publisher with explicit caller source/resource guards, original runtime/producer/predecessor checks, actual-clock history ingestion and policy-bound advice using the retained forecast original without numerical recomputation.
- [x] Qualify first publication, already-committed recovery without duplicate history/advice, changed-predecessor refusal, original/native expiry preservation, source/policy/custody/resource failures and separate publication-confirmation outcomes in disposable archives; leave scheduling, live selection and paired rollout open.

## Fresh observation mode of the existing worker

- [x] Reuse the bounded original native/power collector without a forecast issue, preserve before/after source-epoch and configuration/runtime checks, and omit forecast/weather-model/owner-control work from observation acquisition.
- [x] Add an explicit observation-only mode of the existing component worker using its existing worker exclusion, native selection and resource guards; acquire, prepare, retain, ingest history/advice and publish through the common owner without consuming or acknowledging forecast dispatch.
- [x] Qualify explicit mode boundaries, original collector regression, end-to-end disposable acquisition/publication and source/resource/predecessor refusals; preserve original limits and leave production scheduling, durable dispatch/recovery, compatible release packaging and natural cadence acceptance open.

- [x] Qualify the committed observation mode with actual bounded read-only source acquisition into an isolated archive/history under a private worker lock, preserve unsupported-field reasons, verify zero numerical execution and unchanged dated production pointer/selection reads, and cold-replay exact originals/root/history without claiming production writer or cadence acceptance.

## Exact observation request recovery

- [x] Retain identified immutable observation requests binding original custody, selected deployment, producer, source/configuration fingerprint and original publication deadline under existing archive exclusion/quota/disk bounds; register exact original dependencies in flat/paged catalog scans.
- [x] Add explicit request recovery to the existing observation worker mode, reconstruct and compare current source bindings without physical acquisition, preserve original deadline for unpublished work and return already-committed truth without history/advice/numerical reruns.
- [x] Qualify missing/mixed/corrupt request/originals, source/producer/selection/deadline refusals, quota/custody/catalog boundaries and actual process interruption before/after pointer exposure; keep automatic readiness/claiming/scheduling and production activation open.

- [x] Qualify committed exact-request retention with bounded actual source collection into an isolated archive/history and cold existing-worker recovery under reconstructed real source bindings, forbid new physical acquisition and verify unchanged archive/history bytes and dated production pointer/selection reads without claiming operational dispatch or cadence.

## Observation readiness and bounded dispatch

- [x] Add bounded observation ready/claimed metadata pointing to exact retained requests, register both controls and hard dependencies in shared inventory/catalog paths, and preserve originals, request deadlines, forecast signals and newer operational pointers across claim/acknowledgement.
- [x] Add explicit capture-only and lightweight dispatch modes of the existing worker: release worker exclusion before ready exposure, claim before one unchanged production admission attempt, recover only the exact request inside the admitted worker and acknowledge operational metadata separately from publication truth without automatic retry.
- [x] Qualify capture-to-claim-to-existing-worker publication, lock and metadata races, quota/expiry/custody refusals, interrupted lifecycle boundaries and launcher outcomes; leave coupled cadence, installed scheduling, immutable compatible releases and production activation open.

- [x] Qualify committed capture-only readiness with actual read-only sources and private unpublished state, then exact claim/publication/acknowledgement in a separate admitted audit with reacquisition forbidden and an explicitly injected production-launch boundary; retain original-expiry/latency evidence and unchanged dated production reads without claiming installed cadence.

## Observation release closure

- [x] Measure the complete committed observation source archive against the current selected native stage, preserve all protected/native model hashes and establish a finite source-count bound with actual closure size/byte evidence and boundary tests.
- [x] Stage the complete immutable source with the original selected model/configuration/receipt and preserved historical dispatch references without installing or selecting it; qualify its actual source closure and declared runtime descriptors separately from live activation.
- [x] Cold-qualify observation lifecycle, exact recovery and original worker behavior from the staged package with all source hashes rechecked; leave compatible rollback, paired operational selection, coupled cadence and full original acceptance gates open.

The complete `a8101cf` source is staged with unchanged current native model and
all 63 history references. 305 closed-stage checks pass with no production
import leaks and all 616 hashes rechecked. The paired-descriptor task remains
open: reviewed weather runtime mismatches the candidate timer, admission runner
and site-calibration source. No release/profile was relabelled or selected.
See `docs/operations/household-state-observation-release-20261105.md`.

- [x] Reconcile the three weather-runtime deltas against reviewed release/model/authorization contracts while preserving the full plan, trained/reviewed artifact bytes and qualified outer admission behavior; qualify coherent descriptors and compatible rollback before operational selection.

- [x] Prepare exact pending-review weather descriptors for the complete observation stage, verify retained numerical/model/admission/gate custody and the actual owner's refusal of unapproved descriptors, and qualify the three source deltas without rewriting approval or selecting a release.

The exact runtime review preparation verifies 25 unchanged numerical files,
eight original model/admission pairs, ten unchanged original gate files and all
616 staged sources. 71 staged-source tests and two systemd calendar checks pass.
Private pending-review descriptors are correctly refused by the actual weather
owner; original approval is not transferred to new bytes. Full runtime review,
combined descriptors, compatible rollback and all operational gates remain open.

- [x] Prevent native handoff preparation/readback from selecting an observation-incompatible component writer or redirecting the existing shared store; qualify the gate against disposable lifecycle tests and actual retained source packages, without claiming a fully qualified rollback release.

65 source/fixture checks pass. The actual 588-source old writer reads a new
synthetic observation state but drops its custody declaration on continuation
and omits its marker from archive accounting; the new gate refuses that target
and accepts the complete 616-source writer closure. All source hashes and prior
immutable private state bytes are rechecked. No live shared store or unit was
changed. The existing immutable package is unchanged; fresh packaging and the
full rollback/descriptor/operational gates remain open. See
`docs/operations/household-state-observation-storage-rollback-20261105.md`.

- [x] Stage the signed storage-compatible source against the actual newly selected native model, cold-qualify its handoff path, and use fresh complete history assessment/revalidation to reserve rollback dispatch capacity within the existing bound without deleting originals or changing live selection; independently check component/conditioning/weather descriptor boundaries.

Source `1c318c6` is staged with 616 sources and the actual incumbent's unchanged
native artifact `96c717d7`. A fresh assessment plus pre/post staging revalidation
allows one unnecessary reference to leave only the new unselected dispatch,
which retains 62 references and reserves rollback capacity within 63. All original
files remain. 65 cold checks pass with no production import leaks; component and
conditioning runtime checks pass while weather review remains pending. Exact
handoff proof binding/revalidation, complete rollback/combined descriptors and
all operational gates remain open. See
`docs/operations/household-state-observation-rebased-release-20261105.md`.

- [x] Preserve completed original forecast computations across verified observation-only advances before candidate assembly, retain an explicit versioned predecessor-chain checkpoint with complete archive dependencies and exact recovery, and qualify refusals/restarts without changing source clocks, deadlines, resource limits or production selection.

135 distinct final cases pass. The immutable parent fails the new in-flight
publication case as expected, with all 616 parent hashes rechecked and no
production import leaks. Prepared checkpoint v2 explicitly retains all required
observation predecessors; ordinary v1 and exact durable-candidate recovery remain.
No inference, acquisition, clock or limit is renewed. New packaging/compatible
rollback, installed exclusion/cadence, weather review and natural coupled
operation remain open. See
`docs/operations/household-state-observation-inflight-20261105.md`.

- [x] Let the existing observation worker acquire/publish during explicit retained-forecast numerics while preserving global non-observation exclusion, a durable preparing claim, exclusive publication/projection and deadline-bound owner reacquisition; qualify actual locks, worker wiring, frozen computations and failure/restart paths without changing production selection.

141 final cases pass. Real process-level lock probes preserve global exclusion
while observations use the short owner exclusion. Publication/projection require
reacquisition; a failed numerical scope cannot publish its in-memory result.
All 30 numerical statements match the parent AST. The actual immutable parent
fails the new concurrency test at its global lock, with 616 source hashes
rechecked and no production import leaks. Installed cadence, preissue capture
exclusion, delayed observation requests overtaken by forecast-only continuations,
new packages/rollback, weather review and all operational gates remain open.
See `docs/operations/household-state-owner-phases-20261105.md`.

- [x] Deliver an original captured observation across a forecast-only same-physical-frame continuation using retained predecessor context, preserving original capsule/request/source bindings and expiry, immutable prepared markers, current forecast and archive dependencies; qualify source/recovery/refusal paths separately from deployment.

173 distinct cases have final passing outcomes. Source implementation and
disposable qualification are recorded in
`docs/operations/household-state-observation-predecessor-20261105.md`. Coherent
packaging, compatible rollback, paired installed scheduling and natural coupled
operation remain separate open release gates.

- [x] Stage the combined observation-concurrency source against the actual incumbent native model, preserve original model/configuration and reserve scoring-history rollback capacity, cold-check the focused request/predecessor/forecast/handoff paths and independently verify component/conditioning/pending-weather descriptor boundaries without production selection.

132 distinct cold cases have final passing outcomes, with all 617 source hashes
rechecked and no production import leaks. Component and conditioning checks pass;
the weather graph matches the pending review without transferring approval.
The unselected 617-source candidate and retained evidence are documented in
`docs/operations/household-state-observation-concurrency-release-20261105.md`.
Full rollback/family and combined descriptor qualification, external weather
review, installed cadence and natural coupled operation remain open.

## Observation schedule packaging

- [x] Extend the existing native-family packager with explicitly requested, reconstructible observation capture/delivery units using the same verified family, original profile/store/quota/interpreter, normal admission and claim-before-admission dispatch; qualify malformed/unpaired/changed originals and final guard refusals without installation.
- [ ] Cold-package and independently qualify the complete observation schedule with coherent descriptors, parent/child resource/startup/refusal behavior and compatible rollback/forward recovery; integrate the existing installation/restoration lifecycle before enabling triggers, then verify actual cadence, original expiry and natural coupled operation.

48 affected source/fixture checks pass, including the actual systemd calendar
evaluator. The schedule is unselected and explicitly has no install authority.
Source, qualification scope and remaining release gates are recorded in
`docs/operations/household-state-observation-schedule-20261105.md`.

- [x] Stage the complete scheduling source against the actual unchanged incumbent model with bounded scoring-history rollback capacity; cold-check the schedule/handoff/storage paths and independently reconstruct an actual unselected native family and schedule, preserving the component model and pending weather-owner refusal without installation.

The complete `454521b` package has 617 rechecked sources and 48 passing closed
cases with no development production imports. Actual family/schedule readback
and matching component runtime pass, while the weather dependency remains
explicitly unapproved. No full rollback, combined admission, live cadence or
remaining original acceptance gate is closed by this package.

- [x] Bind selected/previous observation schedules to exact native families in a versioned handoff, extend the existing file transaction and undo log to their four fixed targets, refuse unpaired installed namespaces and actor/enablement drift, and qualify interrupted replacement/removal and concurrent edits without enabling v5 activation before external lifecycle support.

142 final source/fixture cases pass with identical source hashes and zero
memory/task limit events. The actual read-only manager-shape guard also passes
against absent observation units. This qualifies file reconciliation/undo only;
external reservation/recovery coordination, fresh closed packaging, approved
descriptors, complete backward/forward operation and natural cadence remain open.
See `docs/operations/household-state-observation-handoff-20261105.md`.

- [x] Extend the existing external reservation/recovery owner with explicit original/selected observation schedules, trigger quiescence and deadline-bound worker drain; require exact live v5 reservation/target binding inside installer undo, verify inactive effective units, and qualify independent-process recovery, mixtures, changed references, operator/worker drift and ordinary native lifecycle regressions without production selection.

294 final source/fixture cases pass against unchanged final source bytes, with
zero memory/task limit events. The private manager double survives mutation-owner
process-group loss and restores only coherent families. Ordinary controller/
retraining inheritance, closed packaging/latency, approved paired descriptors,
real owner rollout/recovery, first enablement, linked retirement, capacity and
natural cadence remain open. See
`docs/operations/household-state-observation-external-lifecycle-20261105.md`.

## WeatherNext forecast icon audit

- [x] Audit the deployed WeatherNext condition mapping, assets and all forecast views against the application's exact selected source; separate successful glyph rendering from missing daylight and unsupported condition-type inputs.
- [ ] Retain and pass qualified original Astro context through the shared selected-weather capture/provider/replay path; verify source/availability/expiry custody, frozen/restart behavior, correct hourly day/night icons and daylight-summary precipitation timing without borrowing another issue or inferring unsupported precipitation types.

- [x] Implement a bounded original Astro read before common numerical acquisition, bind private configuration, retain qualified raw bytes/availability in a versioned frozen weather capsule and restore the exact source through provider/replay while preserving v1 capsules and fatal source/resource refusals.
- [x] Qualify Astro capture, cold-process/frozen/phased preparation, common intake, shared publication/readback and numerical replay with the existing compatibility and icon/timing cases; separately verify actual Astro Item availability without publishing or changing services.

41 existing mapping/render cases and 164 actual live SVG checks pass, but the
held shared product has null daylight for all 232 hours and reports solar
`NOT_PROVIDED`. The audit attributes that gap to the existing selected-publication
call omitting optional Astro context. That audit changed no source or deployment. See
`docs/operations/household-state-weather-icon-audit-20261105.md`.

The subsequent source repair passes 228 distinct Python and 41 UI cases. A
read-only actual Item observation verifies ten qualified days and the original
expiry; it is not a forecast-cycle or UI-delivery receipt. Subsequent cold
packaging is recorded below. Reviewed combined release/rollback and actual
common-owner/UI qualification remain open, so the encompassing Astro acceptance
task remains unchecked. See
`docs/operations/household-state-weather-astro-capture-20261105.md`.

## Combined Astro and observation source package

- [x] Stage the complete committed Astro and external observation lifecycle source with the actual selected native model/configuration/receipt, original protected source maps and qualified dispatch-history/rollback capacity, preserving all originals and recording any candidate source-mode preflight refusal separately.
- [x] Cold-qualify original Astro capture/replay, compatibility and complete native/observation lifecycle tests from the immutable 618-source namespace; recheck every source and original review/fixture input, reject production checkout imports and retain exact resource/case evidence separately from actual manager operation.
- [x] Prepare exact pending weather and matching component/native/observation schedule drafts for this package, preserve original model/gate/authorization fields, verify the actual owner refuses unapproved weather, and inventory the complete shared-runtime review scope without transferring approval or selecting a release.

Source `9ceb66f` passes 524 distinct closed-stage cases with all 618 hashes
unchanged, no production checkout imports and zero memory/task limit events.
The complete review delta is 30 added and 31 modified production sources.
Controller/retraining inheritance, approved coupled descriptors, compatible
rollback, actual paired owner lifecycle/latency, live cloud/daylight icons and
all wider acceptance requirements remain open. No service/selector was changed.
See `docs/operations/household-state-astro-observation-package-20261105.md`.

## Native controller observation inheritance

- [x] Capture and retain only a complete reconstructible installed observation schedule for the pinned previous native family, verify original definitions/effective properties/links with no lifecycle mutation, and preserve ordinary empty-namespace behavior while refusing partial or foreign state.
- [x] Carry original schedule ownership/options through native successor construction, the existing reservation/quiesce/v5 activation path and versioned retained-retry custody; preserve inactive-installation gates, original source/model/history/retry limits and operator-change refusals.
- [x] Qualify actual activation-caller propagation, schedule/reservation mismatch, concurrent retry-scope change and all affected native/observation regressions; separately observe the actual empty installed namespace without creating a reservation or claiming natural schedule migration.

405 distinct source/fixture cases pass with final source bytes rechecked. The
read-only real namespace observation confirms the current ordinary absence case.
The new controller revision is not cold-packaged, installed or naturally used;
the older immutable 618-source package remains unchanged. Complete fresh source
closure, reviewed coupled descriptors, compatible rollback, real owner/latency
and scheduled migration/cadence, live weather icons and every wider plan gate.
See `docs/operations/household-state-observation-training-20261105.md`.

## Controller package and authorized verifier calibration

- [x] Cold-package controller inheritance and the staged daily loader with the original selected model/configuration/receipt; qualify all 619 source hashes and 635 distinct cold-stage cases, retaining pending descriptor/review scope and original verifier refusal separately.
- [x] Calibrate read-only verifier timing from the complete retained history following explicit user budget authorization; contain worker/leaf budgets in acknowledgement/cleanup waits while preserving memory/task admission, original expiry and geometry cutoffs, and full final historical/source/request checks.
- [x] Run the actual admitted read-only preflight against the complete family/observation package and affected source regressions; retain the 12.37-second result and 190 passing cases separately from immutable packaging, effective installed readback and natural cadence.

The earlier immutable `31125ef` package retains its original lifecycle bytes.
The calibrated revision needs fresh cold packaging, coupled descriptor review,
compatible rollback, actual owner/effective timing and natural operation before
runtime acceptance. No service or selector changed. See
`docs/operations/household-state-controller-verifier-budget-20261105.md`.

## Immutable observation scheduling recovery chain

- [x] Package the exact reviewed history-policy source with forward/reversal/recovery dispatches of 61/62/63 references, preserving the selected model/receipt/configuration, all predecessor references and originals; retain a final-check refusal caused by the seven-day boundary and reconcile the same immutable candidate through existing proof refresh with all aged-out originals preserved.
- [x] Prepare exact native/schedule scopes for the full scheduling chain, cold-qualify 558 distinct affected cases from its 619-source namespace and pass normal admitted read-only preflights for all three packages; recheck original review inputs, complete source closure and preserved checkout fingerprints without installation or approval transfer.

The scheduling recovery capacity gap is resolved in unselected package metadata.
Full source rollback, approved coupled descriptors, external runtime review,
actual owner/effective operation, natural cadence and every wider plan gate remain
open. See `docs/operations/household-state-observation-recovery-chain-20261105.md`.

## Immutable source-activation package and scheduling fallback

- [x] Stage the committed source-upgrade observation caller with the original selected model/configuration/receipt and preserved dispatch capacity; cold-qualify all affected lifecycle paths from the 619-source namespace with 408 unique passing cases and recheck all package/review bytes.
- [x] Prepare an unselected same-model, storage-compatible scheduling-reversal package preserving all forward history plus its stage; qualify exact family/activation scope and actual admitted read-only verifiers for both packages, retaining refused two-slot/recovery proposals and complete review boundaries separately from installation.

The forward/reversal packages retain 62/63 historical references. Both normal
verifiers pass in about 12.43 seconds under unchanged 256-MiB limits. The real
producer refuses the further recovery's 64 references; recovery capacity and
full source rollback remain unqualified. External runtime review, approved
coupled descriptors, actual owner/effective operation and natural cadence are
still open. No installed state changed. See
`docs/operations/household-state-source-observation-pair-package-20261105.md`.

## Exact frozen retention-policy qualification

- [x] Review both complete eleven-field policy snapshots covering seven frozen stages, verify original bytes and native/auxiliary dependency semantics with strict AST projections and eight method checks, and recognize only the exact original/current identity pairs without widening windows or approving numerical/storage equivalence.
- [x] Qualify hybrid/missing/future-source refusals and retained native-binding races with 159 passing source cases; assess and revalidate actual original history under existing bounds, retaining all preliminary diagnostic/environment refusals and proving seven additional eligible nonincumbent references without changing a dispatch or archive.

The dated read-only assessment finds eight eligible nonincumbents among nine
retired references, while preserving all 63 original references and excluding
the incumbent. Fresh immutable source, actual-clock reassessment, recovery-chain
packaging, full rollback, approved coupled descriptors and live operation remain
open. See `docs/operations/household-state-history-policy-review-20261105.md`.

## Retained consumer module-reference inventory

- [x] Extend the existing non-executing Item analyzer to retain module/host-class references and distinguish native availability probes, keeping unknown specifiers, shadowed/escaped loaders and dynamic evaluation explicit under existing bounds.
- [x] Qualify the dependency method with 105 passing cases and reanalyze all 39 hash-bound retained sources, rechecking original inputs/method and exact previous Item-operation results without executing target code or claiming loaded namespace/retirement acceptance.

The captured source inventory identifies 37 `openhab` references, 66 Java class
references across 19 classes and ten Java availability probes. Recognized loader
unknowns are zero; the 51 original unresolved Item operations remain unchanged.
Loaded host/OSGi paths, actual bundled scripting namespace, complete service/API
inventory and migration/retirement remain open. See
`docs/operations/household-state-consumer-module-references-20261105.md`.

## Observation transitions in the source-upgrade caller

- [x] Carry explicit first-enable/preserve/remove schedule references through the existing source-upgrade activation, reservation, quiesce and v5 handoff; bind exact original context/native-family/unit bytes and refuse scope changes before installation while retaining ordinary activation and all full verification gates.
- [x] Permit only an explicit schedule-presence toggle to reuse identical qualified numerical sources, preserving exact model/runtime/original-receipt/configuration checks and the existing no-op/intake gates; qualify actual caller propagation, post-pause/preparation changes and affected lifecycle regressions with 408 distinct passing cases.

This is source/fixture qualification only. Fresh immutable source closure,
coherent descriptors and compatible paired rollback, actual manager readback,
normal observation cadence and all wider plan requirements remain open.
See `docs/operations/household-state-source-observation-activation-20261105.md`.

## Calibrated verifier immutable release

- [x] Stage calibrated revision `ef3cbdb` without changing selected models or prior packages; cold-qualify all 619 sources and 637 unique cases, run the actual admitted preflight from staged source, prepare pending coherent descriptors/schedule and recheck original review inputs and preserved checkout fingerprints.

The staged verifier passes in 12.374 seconds under the unchanged 256-MiB cap.
All cold groups finish with zero memory/task limit events. Qualification remains
source/package/read-only only: external runtime review, approved descriptors,
compatible rollback, actual owner/effective readback and natural cadence remain
open. See the fresh package section of
`docs/operations/household-state-controller-verifier-budget-20261105.md`.

## Baseline computation fallback source candidate

- [x] Qualify a separately branched baseline preparation/predecessor implementation retaining current custody, capture, worker exclusions and execution-health adapters; pass original/restart/race/refusal regressions and execute forward/fallback/forward publishers on disposable state, preserving original source/package bytes and dirty checkout fingerprints without installation.

296 distinct source/fixture cases pass. The literal-source probe checks all 619
runtime source hashes, with only the intended computation adapter differing,
and preserves observation originals, snapshot clocks and quota accounting.
Immutable fallback packaging, reviewed profiles/descriptors, installed paired
ownership/restoration and natural operation remain open. See
`docs/operations/household-state-baseline-fallback-20261105.md`.

## Immutable baseline computation fallback chain

- [x] Package the separately qualified baseline source between fresh same-model forward/recovery stages with 61/62/63 dispatch references; cold-qualify the immutable fallback, prepare exact target-owned profiles/families and explicit schedule removal/restoration, pass normal admitted read-only preflights and literal staged-publisher custody transitions, and independently reconcile current history while preserving original packages/proofs and checkout fingerprints without installation or approval transfer.

260 distinct cold-stage cases pass. Every package preserves the actual incumbent
model/receipt/configuration and protected source maps; only the qualified
baseline computation adapter differs. Final history revalidation passes after
existing refresh reconciles one naturally replaced mutable score index, with
all immutable originals and the original proof preserved. Runtime review,
approved combined descriptors, installed paired ownership/effective readback,
restoration/expiry/latency and natural coupled operation remain open. See
`docs/operations/household-state-baseline-fallback-package-20261105.md`.

## Native quantity consumer binding qualification

- [x] Add a bounded complete-AST review of the native quantity scaler with literal typed mappings, preserved source locations/units and refusal of modified/dynamic/escaping inputs; pass method and existing analyzer regressions, recheck all retained inputs without changing other source results, and independently confirm current rule/type identity through fixed read-only captures without executing target code or changing any owner.

124 method/regression cases pass. All 30 mappings and 153 potential operation
records reproduce against current metadata. Four original unresolved groups
close: 117/164 are resolved and 47 remain; expanded diagnostics remain a separate
58. The other 38 retained source analyses are unchanged. Loaded runtime,
remaining dynamic consumers, complete roots, migration/retirement and all wider
plan gates remain open. See
`docs/operations/household-state-native-quantity-consumers-20261105.md`.

## Closed record iteration consumer bindings

- [x] Add bounded native record iteration with const loop bindings, complete string alternatives and correlated entry/caller contexts; qualify mutation/escape/namespace/iterator/scope/type refusals and existing regressions, reanalyze the retained corpus without losing prior groups or module evidence, and reproduce the new bindings from unchanged installed source and stable current Item declarations without executing or enabling a policy.

140 method cases pass. Three original shade-policy groups now resolve to the
same four declared Switch Items: 120/164 original groups are resolved and 44
remain. Expanded diagnostics remain a separate 55. Only that source's retained
analysis changes; every previously resolved group and module/host result is
preserved. Loaded callbacks, remaining consumers/roots, migration, retirement
and all wider plan gates remain open. See
`docs/operations/household-state-record-iteration-consumers-20261105.md`.

## Const helper consumer binding qualification

- [x] Extend bounded complete-caller evidence to direct const arrow/function initializers, preserving lexical identity, typed receiver and invocation contexts with escape/export/mutation/unknown/depth refusals; pass affected regressions, preserve all prior corpus groups/module evidence and reproduce the new read binding from stable installed source/current Item declarations without executing or enabling a policy.

152 method cases pass. The remaining recognized policy lookup resolves to the
manual OverrideSwitch read: 121/164 original groups are resolved and 43 remain,
with 53 expanded unresolved diagnostics kept separate. The policy source's 30
recognized potential Item operations now resolve over seven declared targets;
all other retained source results and module/host references are unchanged.
Loaded runtime, remaining consumer roots, migration, retirement and all wider
plan gates remain open. See
`docs/operations/household-state-const-helper-consumers-20261105.md`.

## Empty sensor-policy consumer evidence

Continued the existing open remaining-helper/consumer inventory without closing
its full acceptance task. The installed sensor-supervision source still has
the retained empty literal physical-device policy. A bounded nonexecuting
analyzer extension now preserves operations in supported closed empty-record
loops as explicit source-inactive evidence, separately from resolved Item
targets and unresolved groups. No target identities are manufactured.

160 affected method cases pass, including eight new before/after cases. All 39
retained sources and the original 164-group denominator are preserved: 121
resolved, 9 source-inactive and 34 unresolved groups, with 12 inactive and 41
unresolved expanded diagnostics kept separate. All prior resolved targets and
module/host/loader evidence remain present. Two stable current 467-Item metadata
GETs and unchanged installed source reproduce the retained result. Recorded
capture/analysis peak is 62,705,664 bytes with zero memory/task events under the
unchanged admitted profile. Dirty checkout/index fingerprints remain unchanged.

Source qualification is complete for this narrow extension. Loaded host
intrinsics/callback eligibility, RTL-SDR station-outage behavior, remaining
consumer roots, migration, retirement and all broader gates stay open. No
production selection, service, Item, policy, resource limit or physical action
changed. See
`docs/operations/household-state-empty-policy-consumers-20261105.md`.

## Exact circadian consumer source review

Continued the existing open consumer inventory with an exact-byte, typed Item
review of the installed circadian rule. All six remaining original groups in
that source resolve through three literal bulb records and two literal helper
status targets. Raw TP-Link device request identities/methods remain explicit
outside the Item inventory. No target code or device request was executed.

169 source cases pass after nine source failures before implementation. An
initial parallel Node task-limit failure is preserved; sequential files pass
within unchanged limits. All 39 sources, prior resolved targets, inactive
proofs and module/host results are preserved: 127 resolved, 9 source-inactive,
28 unresolved original groups; 31 expanded unresolved and 12 inactive records.
Four current GET responses independently reproduce the retained review with
stable 467-Item metadata and matching action/trigger definitions. The capture
helper's terminal action-id selection failure remains recorded separately.

No production, service, Item, policy, resource limit or equipment change was
made. The full remaining-consumer task and all broader gates stay open. See
`docs/operations/household-state-circadian-consumers-20261105.md`.


## Forecast wind and dry precipitation display

User follow-ups: add forecast wind to the UI, hide precipitation below 0.01 inches, and indicate windiness in weather icons when supported.

- [x] Show wind from the selected forecast in daily cards, the hourly strip and shared weather views, retaining source statistics and mph; add wind badges without replacing sky/hazard icons, hide precipitation amounts below 0.01 inches without changing source values or treating missing data as zero, and qualify components, forecast mapping and supported browser geometry.
- [x] Package the UI change against its actual selected production base and complete the documented install/review gate, then verify wind and dry precipitation behavior in the naturally served UI; source checks alone do not complete deployment.

Source/fixture qualification: 91 unit/component cases and 28 supported browser cases pass; the revised UI-only package builds with all other backend/config bytes preserved. Selection and natural browser evidence remain separate. See `docs/operations/forecast-wind-ui-20261105.md`.

Deployment/live qualification: the production-base UI overlay (`8174d7f`, `4018d09`) passes 114 component/selector/station cases and 28 supported browser cases. Final v5 is selected and active, preserving backend/config/resource bytes and the original working selector. Four natural Home/Weather viewport checks match shared forecast issue/bundle identity, wind values, rain suppression and badge decisions; every card/modal fits, with no page errors or HTTP mutations. Current winds are below badge thresholds; fixtures prove breezy/windy glyphs. Initial selector packaging/rollback, stale station-fixture failures and measured row-spacing corrections remain recorded separately. The full plan stays open. See `docs/operations/forecast-wind-ui-20261105.md`.

## Night Load Override consumer target review

Continued the existing unchecked remaining-binding/call-graph/service/API task
with an exact-source review of the Night Load Override owner. Its helper domain
is five Switch Items; override matrices address only the dishwasher and Shureflo,
while the separately validated manual-device path retains the camera target.
Request/result Items remain Strings, and FeederOverride is read-only in this
owner. No controller code or command is executed, altered or enabled.

178 method cases pass after nine new before/after cases. All 39 retained sources,
prior resolved targets, inactive proofs and module/host/loader records are
preserved. Seven more original groups resolve: 134 resolved, 9 source-inactive
and 21 unresolved of the same original 164; 23 expanded unresolved and 12
inactive records stay separate. Four current GETs verify matching action/trigger
definitions and stable 467-Item metadata, independently reproducing the review.
Recorded capture/analysis peak is 59,760,640 bytes with zero memory/task events
under unchanged admission; original dirty checkout/index fingerprints persist.

Source qualification is complete for this owner target review. Upstream request
generators, remaining consumers/roots, loaded host/callback eligibility,
migration, retirement and broader gates stay open. No production service, Item,
configuration, controller, model, policy or UI selection changed. See
`docs/operations/household-state-night-load-consumers-20261105.md`.

## Installed SouthOutlet consumer target review

Continued the existing unchecked remaining-binding/consumer task against the
actual two-pump REST action, not the repository's older staged single-pump
rewrite. Four GETs confirm its retained source/trigger definitions and stable
467-Item metadata. A clearly nonexecuting text fixture and exact-source reviewer
preserve that distinction; the older source is explicitly refused. Neither
controller version was changed or installed.

188 method cases pass after ten new before/after cases. Both cycle callers,
the two-target selector, captured timer receiver, helper inputs, atomic receipt,
existing timing expressions and actual Item dimensions are retained. Thirty
expanded operation records close six original groups: 140 resolved,
9 source-inactive and 15 unresolved of the same 164; expanded diagnostics keep
16 unresolved and 12 inactive records separate. The source has 62 potential
operations over 14 declared targets. All other sources, prior bindings/inactive
proofs and module/host/loader results remain unchanged.

Recorded capture/analysis peak is 60,063,744 bytes with zero memory/task events
under unchanged admission. Original dirty status/index fingerprints and staged
controller bytes remain preserved. No code under review was executed and no
command, update, service/configuration/model/policy/UI selection change occurred.
Loaded host/API eligibility, upstream owners, remaining consumers/roots,
migration, retirement and every broader gate stay open. See
`docs/operations/household-state-southoutlet-consumers-20261105.md`.

## Separate feeder receiver inventories

Continued the existing unchecked remaining-binding/consumer task with exact
legacy and v2-fixture source reviews. UID/hash/Item namespaces, v1/v2 ledgers,
counter validation, ownership and pulse code remain distinct and unchanged.
Nullable/captured actuator, counter and ledger receivers retain fixed targets;
six state reads omitted by the ordinary analyzer are now recorded separately.
The fixture's name/type declarations do not establish physical isolation or
permission to pulse, activate or migrate it.

198 method cases pass after ten new before/after cases. All 39 retained sources,
previous targets/inactive proofs and module/host/loader records are preserved.
Eight original groups resolve: 148 resolved, 9 source-inactive and 7 unresolved
of the same 164. Expanded diagnostics retain 8 unresolved and 12 inactive
records; the six recovered reads are not new original groups. Legacy source
has 23 potential operations over four targets; fixture source has 16 over four
accessed targets and a separate String request-event contract.

Six GETs verify both current action/trigger definitions and stable 467-Item
metadata, independently reproducing the retained review. Recorded capture/
analysis peak is 60,055,552 bytes with zero memory/task events under unchanged
admission. Original dirty status/index fingerprints and controller bytes persist.
No reviewed source, pulse, command, update, migration, service/configuration/
model/policy/UI selection change occurred. Loaded/runtime/linkage/physical,
upstream/API/persistence, remaining roots and retirement gates stay open. See
`docs/operations/household-state-feeder-consumers-20261105.md`.

## Observation consumer target review

Continued the existing unchecked remaining-binding/consumer task with exact
source reviews of Schneider telemetry, two distinct canary persistence loops
and the installed battery icon file. Five original groups resolve, retaining
all 39 sources and the original 164-group denominator: 153 resolved,
9 source-inactive and 2 unresolved. Expanded diagnostics retain 2 unresolved
and 12 inactive operations. Two omitted battery state reads are recovered
separately; event-only Schneider inputs and canary persistence references retain
their distinct meanings.

The baseline finishes with 198 passes and ten new failures; all 208 final cases
pass. Eight fixed GETs and stable battery file bytes/signature establish the
captured definitions and 467 declared Item types. Independent captured-input
analysis exactly reproduces all four reviews. Prior resolved targets, inactive
proofs and dependency references remain preserved. No controller execution,
command, persistence write, runtime selection or equipment action occurs.

The remaining shade-history factory bindings, broader consumers/roots,
loaded registrations, migration and retirement remain open. Evidence and
qualification boundaries:
`docs/operations/household-state-observation-consumers-20261105.md`.

Follow-up root evidence: all eleven installed JavaScript files (42,811 bytes)
have stable signatures/bytes and match the retained inventory. Explicit
shade-history factory references occur only in the factory source. External,
aliased/computed and REST callers remain unqualified; the two dynamic bindings
are not reclassified as inactive merely because the default mapping is empty.
The completed privileged read-only scan supersedes a permission-limited attempt
without changing installed source or permissions.

## MainUI deliverable reconciliation, 2026-11-05

Closed two earlier deliverables only after checking their later implementation,
immutable packages, selection and browser evidence: summary UI rollout through
identified MainUI page embedding, and the expiry-safe read-only weather route
through guarded Weather page migration. All 2,887 summary-package files and
2,891 weather-package files match their retained manifests. Historical private
and live all-six-page/two-tablet checks and held-state summary/weather expiry
proofs remain valid evidence of those releases, not new all-page runs.

Six current fixed GETs confirm all three MainUI definitions still match their
published migrations. A new Weather browser run passes at both tablet sizes
with ten dates, matching served bundle/weather IDs, only the shared reader,
no legacy forecast subscriptions and no mutations. Screenshots were inspected.
Blocked external icon requests, the existing icon/- 404 and subscription cleanup
diagnostics are retained; this is not a claim of zero network diagnostics.
No runtime source/selection, page, Item, service or equipment state changes.

Evidence: `docs/operations/household-state-mainui-task-reconciliation-20261105.md`.
All compound full-inventory/algorithm/scenario/learning/lifecycle/retirement
requirements and the two external shade-history bindings remain open.

## Observation absence race correction

Continued the open observation/controller/retraining lifecycle requirement.
Reproduced a late manager-state race in empty-namespace capture: all sixteen
new cases fail while 103 existing controller/retry/schedule cases pass. Recheck
all four manager definitions before returning the ordinary native-only path;
retain guarded file/link checks and every later lifecycle ownership gate.
All 119 affected cases and 70 lifecycle/installer cases pass, 189 distinct
final cases with no skips. No test executes actual installation or equipment.

A read-only host probe verifies eight actual manager reads, the current empty
namespace and unchanged selected native family in 0.279 seconds; no reservation
or live state change. Main/original checkout fingerprints remain preserved.
The broad runtime-review/packaging/activation/rollback/natural-operation task
stays unchecked. Evidence and exact source/deployment limits are in
`docs/operations/household-state-observation-absence-race-20261105.md`.

## Corrected controller cold package

Staged signed `c4d0b95` as a new unselected 619-source package with the actual
incumbent model/receipt/configuration and protected/native maps unchanged.
Compared with the previous forward candidate, only the observation-training
helper differs among those 619 sources. All 217 distinct cold controller/retry,
lifecycle/installer and family/common cases pass with staged production imports,
no checkout production leaks and full source-hash rechecks. Test bytes match
their signed source commit.

Fresh history assessment and final derived revalidation retain the incumbent
and 61 dispatch references, reserving two existing slots without deleting any
original. Matching component profile, native family and observation schedule
reconstruct. Fresh weather review preparation rechecks 25 numerical files,
eight original model/admission pairs and ten gate files; pending descriptors
are correctly refused by the actual owner. No approval is transferred.

No live unit, selector, pointer, Item, service or equipment changes. Combined
runtime review/approval, corrected compatible rollback, effective installation
and natural coupled cadence remain open under the existing unchecked lifecycle
task. Evidence: `docs/operations/household-state-observation-controller-package-20261105.md`.

## Corrected fallback and forward recovery

Ported only the signed observation-discovery fix/tests to the separate baseline
fallback branch, preserving its computation worker exactly; source `2d156d5`
passes 125 affected cases. Staged corrected fallback and exact forward-recovery
packages against the unselected `c4d0b95` forward stage. All three have 619
sources and the unchanged incumbent model/receipt/configuration/protected maps.
History counts remain 61/62/63, retaining predecessor stages without deleting
originals or changing the 63-reference bound.

All 379 distinct fallback cold cases pass with staged production imports and
complete hash rechecks. The separate literal forward/fallback/recovery probe
preserves disposable observation originals, clocks and quota accounting. Matching
role descriptors/schedule removal/restoration reconstruct; all three normal
admitted family preflights pass under their unchanged child limits.

Preserved missing-dependency/partial-test-store diagnostics, the isolated new
checkout mode refusal and aggregate closing timeout. Bounded role/history audits
and final byte/identity checks pass without changing guards or installed state.
All 65 source differences per role remain explicitly pending runtime review;
no approval, operational rollback or natural cadence is inferred. The broad
activation/lifecycle/retirement and full-plan requirements remain open.
Evidence: `docs/operations/household-state-corrected-fallback-chain-20261105.md`.

## Runtime review: unmanaged cached observation actors

Partial source review found that the reservation/watch/recovery unmanaged gate
checked only files and enable links. Reproduce 19 failures/one pass for cached
manager actors, complete absence, read failure and pre-pause watch refusal.
Require all four effective definitions to be absent before taking this path;
preserve explicit managed scheduling and every later ownership gate.
All 172 distinct affected manager/reservation/capture and observation/installer
cases pass. Private manager fixtures explicitly model absent definitions and
perform no real manager operations.

A read-only host probe verifies four real definition reads in 0.032 seconds,
with unchanged native selection and no reservation or live mutation. Bind the
finding to the identical lifecycle source in all three staged roles and record
SOURCE_CORRECTION_REQUIRED. Those immutable packages remain unchanged and do
not acquire the new repair. Complete runtime review/approval, coherent corrected
packaging and actual activation/cadence remain unchecked. Evidence:
`docs/operations/household-state-unmanaged-observation-review-20261105.md`.

## Runtime review: initial managed observation definitions

Reproduce eighteen actual-watch failures for cached actors on first enablement
and mismatched effective existing schedule definitions. Add an initial ownership
boundary before reservation/status creation and again before arming: prove
absence without a previous schedule, otherwise bind installed file identities
and exact effective definitions to the pinned previous family. Preserve the
separate existing worker drain and inactive installation checks.

All 251 distinct affected cases pass across initial/unmanaged/observation
lifecycle, ordinary reservation/manager/capture and installation/source/handoff
groups. A read-only host probe verifies ordinary and first-enable absence in
eight definition reads with unchanged native selection and no reservation or
manager mutation. Bind the finding to all three staged candidates using their
actual relevant AST/source identities; retain SOURCE_CORRECTION_REQUIRED.
Full runtime review, corrected coherent packaging and operational acceptance
remain unchecked. Evidence:
`docs/operations/household-state-initial-observation-review-20261105.md`.

## Runtime review: original definitions during recovery

Reproduce sixteen pre-handoff recovery failures for changed original effective
service commands/CPU limits, cached services in an absent namespace, and changes
at serving-lock acquisition. Reuse the unchanged initial-definition proof before
closing/restoring the original state and immediately before timer restarts.
Preserve completed handoffs' admitted effective verification and all existing
source, target, domain, dependency and timer-epoch checks.

All 267 distinct affected restoration/initial/unmanaged/observation, native
reservation/manager/capture and installation/source/handoff cases pass. No live
recovery or manager mutation is attempted. Bind the finding to the exact
original recovery AST/source in all three staged roles; preserve immutable
packages and SOURCE_CORRECTION_REQUIRED. Full runtime review, coherent corrected
packaging and operational acceptance remain unchecked. Evidence:
`docs/operations/household-state-observation-restore-review-20261105.md`.

## Runtime review: weather admission spawn deadline

Review the three standalone weather-runtime differences. Reproduce five cases
where a positive optional admission wait expires during the admission attempt
but the spawn callback still runs. Check the deadline at spawn, preserving
zero-wait defaults, original budgets and started-work handling. All 79 affected
launcher/resource cases and 57 calibration/historical cases pass, 136 distinct
cases with no skips. No live launcher or package changes.

Retain four installed-parser calendar evaluations: explicit UTC preserves
hourly spacing across the observed November fold, where the local expression
skips 08:47 UTC; the tested March window matches. Prove the retrospective helper
is the only calibration AST addition and retains explicit non-prospective
claims. Recheck original numerical/model/gate input bytes without transferring
approval. Bind SOURCE_CORRECTION_REQUIRED to the exact runner in all three
staged roles. Remaining shared review, corrected coherent packaging and real
activation/cadence stay open. Evidence:
`docs/operations/household-state-admission-spawn-review-20261105.md`.

## Runtime review: observation custody and publication

Review nine observation modules and four shared publication/storage/field
changes against exact forward/fallback/recovery bytes. Retain per-file contract
notes and a finite 65-path review ledger. Original source clocks, immutable
custody, aggregate admission, bounded requests, physical predecessor semantics,
publication CAS and separate confirmation remain intact; no additional runtime
correction is identified in these thirteen paths.

An old integration expectation incorrectly rejects an intervening publication
with identical physical input. Retain its isolated failure, then qualify both
allowed same-physics continuation and refused changed-physics replacement while
proving the shared fixture and other test AST unchanged. All 260 distinct cases
pass in bounded batches. Retain three actual scope runtime expiries separately;
partial logs are not passing evidence. No runtime/package/selection changes.

The ledger records thirteen scoped reviews, three prior standalone weather
reviews, six partial lifecycle reviews and 43 pending paths. Existing findings
keep SOURCE_CORRECTION_REQUIRED. Full review, coherent corrected packaging and
operational acceptance remain unchecked; task totals do not change. Evidence:
`docs/operations/household-state-observation-source-review-20261105.md`.

## Runtime review: shared owner, acquisition and weather

Review fourteen additional exact staged paths, including the distinct fallback
worker. Preserve original forecast-worker exclusion, durable preparing custody,
short-owner reacquisition, bounded observation successor checks, original model
inputs/clocks, optional Astro replay and bounded monitoring. AST proofs retain
the original numerical statement body in all three roles, original fallback
locked consumption/publication semantics and the graph kernel apart from
measurement branches. Component PV changes only its explicit runtime manifest.

All 316 distinct affected cases pass. Retain the combined Astro scope timeout
separately; split frozen-input tests complete close to their existing 90-second
bound, so future cold qualification needs smaller batches. Preserve actual
admission deferral, original resource limits, private inputs and dirty checkouts.
No runtime source/package/installed selection changes.

The cumulative ledger has thirty scoped reviews, six partial lifecycle reviews
and 29 pending paths. Existing corrections keep SOURCE_CORRECTION_REQUIRED;
full review, corrected coherent releases and operational acceptance remain
unchecked. Task totals do not change. Evidence:
`docs/operations/household-state-owner-source-review-20261105.md`.

## Runtime review: archive, readers and analytics census

Review eighteen additional exact staged paths: original dependency/historical
semantics, paged/segmented custody, lifecycle proposals, live reader/owner
exclusions, separately authorized recoverable collection, database transaction
drain and complete census/root binding, energy/thermal roots and isolated audits.
Current protected plans remain ineligible; dated census/snapshot/receipts do not
grant live collection authority. No additional runtime correction is identified.

All 334 distinct cases pass in five original bounded resource scopes. Keep
modeled database protocol and disposable filesystem/synthetic-authority evidence
separate from live server pairing, operational consumer coverage and collection
approval. Recheck prior owner/observation references and preserve dirty checkouts.
No runtime source/package/installed state changes or real collection attempt.

The cumulative ledger now has 48 scoped reviews, six partial lifecycle reviews
and eleven pending paths. Existing findings keep SOURCE_CORRECTION_REQUIRED;
remaining native/scientific source review, coherent corrected packaging and all
operational acceptance remain unchecked. Task totals do not change. Evidence:
`docs/operations/household-state-archive-source-review-20261105.md`.

## Runtime review: all 65 source differences reviewed

Complete the final nine scientific/feature and eight native lifecycle/training/
history source reviews. Retain original clocks, proxy/measurement distinctions,
whole-day chronological comparisons, explicit missing causal/serving evidence,
exact schedule inheritance, inactive installation, external recovery, bounded
drain and paired complete history-policy identities. No further correction is
identified beyond the recorded lifecycle/admission findings.

All 92 new feature/experiment cases and eleven subtests pass. Separately recheck
the retained 267 corrected lifecycle, 159 history-policy and 119 cold controller
cases against their actual original source/evidence bindings; do not present
them as one new corrected-package execution. Recheck all 619 sources in each
frozen role. Exactly two current forward-runtime files differ: native lifecycle
and the admission runner. The remaining 617 match.

The finite 65-path source ledger has no pending/partial reviews. Existing frozen
packages still need both source corrections, coherent descriptors and fresh
cold qualification, preserving the fallback worker and every original approval
boundary. Source review is complete; release approval, installation/rollback,
natural operation and broader plan acceptance remain unchecked. Task totals do
not change. Evidence:
`docs/operations/household-state-complete-source-review-20261105.md`.

## Reviewed corrections in a fresh source chain

Port the exact reviewed lifecycle/runner corrections to an isolated baseline
fallback branch, preserving its worker byte-for-byte, and pass all 272 distinct
source cases in completed bounded batches. Stage fresh forward/fallback/recovery
namespaces of 619 sources and 61/62/63 history references against the actual
unchanged selected model, config, receipt and protected maps. Preserve original
packages, omitted references and proof bytes.

All 535 distinct cold cases pass from the target namespaces with no checkout
production imports and every source hash rechecked. Separate actual read-only
stage/model/history checks pass. Retain two test-scope expiries and three audit
wrapper failures separately; correct the premature unprepared-family reference
without changing a runtime source or treating incomplete output as a pass.
Accepted staging/audit/cold scopes record a 203608064-byte peak and zero recorded
memory/task limit events. Existing admission and source deadlines remain.

Matching reviewed descriptors, family/schedule preparation and normal preflights
remain open, followed by actual coupled selection, rollback/recovery, effective
operation and natural cadence. No installed state or original approval changes.
Do not close the encompassing release/operational tasks from this source-chain
qualification. Evidence:
`docs/operations/household-state-reviewed-source-chain-20261105.md`.

## Reviewed descriptor and package closure

The two observation-release source/descriptor tasks above now close against the
corrected `9b2b021` / `e3b33dc` chain, superseding their historical pending-review
status. Fresh reviews identify the actual reviewer as Codex source review and
bind exact source bytes; original model/admission clocks, numerical files,
authorization and gate evidence remain unchanged. Actual weather/component
loaders accept all three role descriptors. These are scoped runtime reviews,
not independent human approval of the combined operational cutover.

All three normal admitted family/schedule preflights pass in 12.423, 11.394 and
13.445 seconds under unchanged child bounds. Literal staged publishers pass a
disposable forward/fallback/recovery custody transition. The closing seal checks
all 619 source hashes per role, evidence, actual unchanged selection and original
dirty checkout/index fingerprints. Retain the original private-directory refusal
and exact-byte resume separately from successful preparation.

This is descriptor and package compatibility only. Actual paired activation,
effective readback, installed rollback/recovery, capacity/retention, original
expiry and natural coupled cadence remain open, including the encompassing
observation-schedule task. No installed source or numerical/equipment authority
changes. Evidence:
`docs/operations/household-state-reviewed-descriptors-20261105.md`.

## Aggregate object-capacity outage and same-model recovery

A fresh read-only census finds the installed archive at exactly 16,384 objects,
with byte quota and disk space still available. Actual new-object reservation
refuses and the selected forecast is expired. Prioritize this live outage.
Recovery revision `c03a180`, based on the exact selected source, separates a
32,768 aggregate serving ceiling from unchanged 16,384 directory/planner bounds.
The final affected source and immutable stage each pass 146 checks. Both normal
preflights pass under the original 8/10-second and 256-MiB/24-task limits.

The guarded paired source switch completes with effective family readback,
unchanged model/byte quota/resource properties and exact scoring-timer
restoration. First natural capture/publication and exact OpenHAB projection
readback succeed; the actual Home/Weather browser passes at both widths, and
the daily-PV API returns HTTP 200. A second scheduled publication and projection
readback succeed; the closing seal verifies current validity and preserved
originals after the expected nonblocking publication-lock refusal. Keep original failures,
reviewed packages and all retention/operational/full-plan tasks open. The sealed
619-source observation chain needs fresh incumbent/capacity reconciliation
before selection. Task totals do not change from this recovery record.
Evidence: `docs/operations/household-state-object-capacity-recovery-20261105.md`.

## Aggregate collector inventory prerequisite

Port the exact aggregate-only capacity distinction into the successor source
and extend segmented/paged inventory to cover the aggregate archive plus its
bounded uncharged root controls. Keep directory/local graph, flat/document,
page/batch, byte/edge and authority limits unchanged. One new large fixture
reproduces the original count refusal, then preserves all 16,384 interrupted
originals plus state/control rows through complete paged assembly and reopen.
Separate 120-check and 96-check scopes pass existing reader/consumer and
snapshot/history contracts. These do not complete the encompassing live-root,
lifetime, operational collection or full-plan tasks; totals do not change.
Fresh dated actual capture and bounded partition integration remain next.
Evidence: `docs/operations/household-state-aggregate-catalog-20261106.md`.

## Catalog-to-partition protection bridge

Add an explicit bounded partition option to the existing protected catalog and
census planners, reusing all original rows, consumer/lifecycle assignments and
confirmation-pair edges. Validate named roots before slice filtering, preserve
16,384 local nodes including imports and the existing 64-partition/byte/edge
guards, and leave default outputs and all authority qualifications unchanged.
The final 113-check affected scope passes after retaining the missing-API and
malformed-root diagnostics. Actual retained-catalog and closed-source execution
remain separate next gates; complete roots/lifetimes/collection and every
remaining original requirement stay open. Totals do not change.
Evidence: `docs/operations/household-state-catalog-partition-plan-20261106.md`.

The current dated 16,525-file / 3,592,934,003-byte copy and all 33 segments now
qualify. Complete 65-page assembly closes internal paths; every one of the 959
dated analytics rows binds to exact parents. The explicit protected plan passes
from the frozen 619-file namespace in five partitions, at most 8,323 local nodes,
with all originals retained and zero candidates. All 113 affected checks pass
again from that closed namespace. Source, dated data, resource outcomes and
continued natural forecast readback are recorded separately. No policy,
collection authority, producer or service is selected. Other current roots,
lifetimes, operating collection/recovery and all remaining original gates stay
open; task totals are unchanged. The `c079bbb` parser worktree remains frozen.

## Original weather confirmation lifetime proposals

Continue the open approved-lifetime/retention requirement by registering exact
weather-emission v1/v2 receipt rules anchored to actual confirmation, validated
through the existing original-state/weather/score-declaration reader and exact
canonical receipt bytes. Preserve unknown lifetimes for other schemas and all
policy/collection authority gates. The final affected scope passes 50 checks;
the frozen 619-source namespace passes 82 overlapping catalog/lifetime checks,
with all source hashes rechecked and no production import leakage or limit
events. Retain fixture-setup and command-path failures separately. Actual dated
data qualification is recorded separately in
`docs/operations/household-state-weather-lifetimes-20261106.md`. This is progress
within the existing compound retention tasks, not completion of those tasks;
task totals remain unchanged and no collector or policy is selected.

## Bounded lifetime workers and protected-plan integration

The real 270/840-second weather-lifetime attempts reach their guards without a
qualified result. Preserve both as terminal diagnostic evidence. Continue the
existing incomplete retention requirement with exact source/catalog/policy/time
pinning, at most 64 eligible originals per worker, complete nonoverlapping
assembly and original-byte/clock revalidation. Integrate complete batches with
the existing flat and partitioned protected planner; preserve default calls,
unknown lifetimes and all authority gates. The final affected scope passes 126
overlapping checks. Cold-source fixture setup failures and actual data results
are tracked separately in
`docs/operations/household-state-lifecycle-segments-20261106.md`. This does not
complete the compound live-root/lifetime/operational collection requirement or
change task totals. No collector, source runtime or policy is selected.

The corrected frozen-source run passes all 126 checks with all 620 source
hashes and relative fixture inputs rechecked and zero memory/task limit events.
The complete dated 1,888-receipt index and first real 16-receipt segment pass;
the remaining separately admitted batches, full assembly and protected-plan
execution remain pending. Original source/index fingerprints and current
natural forecast publication are preserved. These facts extend the same open
retention tasks; no compound completion or operating authority is inferred.

All 31 actual lifetime segments now pass with complete 1,888-receipt coverage;
assembly and the protected five-partition plan pass from the unchanged 620-file
namespace. All indexed source signatures/hashes and zero scope limit events are
checked at closure. Preserve the earlier checkpoint and failed full attempts.
The unselected demonstration plan's candidates are not removal permission and
do not include a later consumer census. Complete evidence:
`docs/operations/household-state-lifecycle-segments-20261106.md`.

## Shared-weather database and recovery consumer binding

Continue the same open domain/root requirement with an existing-database,
query-only consistent census and exact registration/target/attempt/all-scope
score binding. Retain every registered receipt as a cross-store dependency and
every not-yet-discovered receipt through recovery namespace roots; do not infer
release from expiry or a cursor. Explicit protected-plan integration preserves
dated-only, unresolved external observation and false global/live/collection
qualifications. The final affected source scope passes 65 overlapping checks;
the initial frozen test-package import failure and test-only correction remain
separate from cold/actual results. Record typed current data qualification in
`docs/operations/household-state-weather-consumers-20261106.md`. Other roots,
lifetimes, live sessions/authority and the original full-plan tasks remain open;
no checkbox or task total is changed by this partial domain continuation.

The corrected 621-source consumer closure passes all 65 cold checks. Typed
actual census binds 1,480 registrations, 2,302 targets, 55 scores and 408 recovery
discovery receipts, protecting every one of the dated 1,888 weather receipts.
Retain the original cap-reaching run as resource-unqualified. A source memory
correction passes the 65-case source/cold scopes and reproduces identical census
and proof bytes with zero limit events under the same 512-MiB cap. Actual
protected planning retains all 16,525 objects with zero candidates and verifies
the exact proof from five bounded partitions. Source/index preservation and
current natural forecast publication pass separately. External observation
custody, complete live root/session coverage, other lifetimes and all remaining
operational/full-plan requirements stay open; task totals remain unchanged.

## Retained weather measurement originals

Continue the existing incomplete cross-domain root/custody requirement with
exact observation-key/file binding and original measurement replay for retained
shared-weather scores. Explicit virtual score groups depend on the original
physical file; deduplicate shared files and preserve unknown lifetimes, roots,
original clock/header identity and every false collection/live/global flag.
The affected source scope and frozen 622-source scope each pass 52 checks; a
separate hourly-wind source/cold case preserves unit/window and unsupported
measurement-health semantics. The earlier missing-interface red is retained.

All 55 claims in the unchanged dated census bind to fourteen originals (thirteen
temperature, one wind) and a 69-node protected graph with zero candidates.
Private-copy-only measurement replay reproduces original headers/clocks and
identical plan bytes. Source hashes, original sources/indexes, scope resource
events and continuing natural publication are checked separately. No original,
policy or service is modified. Record the complete proof and remaining gates in
`docs/operations/household-state-weather-observation-custody-20261106.md`.
Pending/other-domain roots, complete live/environment ownership, other lifetime
contracts, operational collection/recovery and all original full-plan tasks
remain open. This scoped continuation does not change compound task totals.

## Canonical bounded audit integration

Continue the open consumer/root and operating-audit requirement through the
existing operator command: add explicit complete analytics-census and pinned
weather/measurement options, bounded partition/deadline controls and isolated
v5 report export. Preserve default modes and underlying limits. Recheck all
source/page/parent identities and refuse changed evidence, deadline exhaustion
or input/owner report aliases before successful output. The source and frozen
623-source scopes each pass all 55 affected cases; retain the unsupported-option
red separately.

Actual canonical-script execution binds all 959 retained analytics rows,
1,480 weather registrations, 408 recovery receipts and 55 score claims/fourteen
measurement originals in one report. All three exported bindings are identical
to their earlier qualified bytes. The shared archive plan retains all 16,525
objects and the separate measurement plan all 69 nodes, both with zero
candidates. All source hashes, scope limit events, original checkout/index
preservation and continuing natural publication are checked separately. Evidence:
`docs/operations/household-state-retention-audit-integration-20261106.md`.
This is dated read-only audit integration; complete live ownership, other
lifetimes, operational policy/reference retirement, collection/recovery and
the original full-plan compound requirements remain open. Task totals do not
change and no producer, service or policy is selected.

## Explicit original blob lifetime contracts

Continue the incomplete lifetime/custody requirement with policy-v2 rules that
name registered embedded payload schemas. Validate original common/weather
inputs and checkpoint clocks; preserve unknown lifetimes for other payloads.
Segment-v2 evidence must cover every inspected blob, including unknown types,
and assembly must refuse omissions, forged assignments or source/byte drift.
The source implementation and expanded fixture scope pass; a frozen 624-source
closure passes all 146 cold regression checks. The complete typed inventory
covers 5,929 dated blobs. Actual index and first 64-object segment pass with zero
resource-limit events; remaining segments are running at the documentation
checkpoint. Full actual assembly/planning remains unproven. See
`docs/operations/household-state-blob-lifecycle-20261106.md` for immutable evidence
and precise source/test/actual separation. No compound checkbox is closed and
no operational policy, collection or equipment authority is selected.

## Actual derived preparation parent custody pilot

Continue the unresolved derived lifetime/custody requirement by validating one
actual preparation through its complete original parent namespace. The existing
validator passes with a 36-object declared closure and thirteen actual parent
reads. Original and copied bytes/signatures, parser hashes, catalog and snapshot
manifest are checked separately at both boundaries; original signatures are not
substituted. The admitted run records zero memory/task limit events. No inference,
lifetime assignment, policy selection or production write occurs. Evidence and
remaining full-coverage/portable-custody requirements are recorded in
`docs/operations/household-state-derived-parent-custody-20261106.md`. This scoped
pilot does not close a compound task or qualify all derived records.

## Complete dated blob lifetime inspection

All 93 source-bound segments now cover the complete 5,929-blob inventory.
Assembly verifies 2,267 original assignments and preserves 14,258 unknown
lifetimes. Initial logically successful assembly/planning hit the 1-GiB cap
and remain resource-unqualified. After measuring actual cache/host usage,
private-copy-only cache release and fixed 3-GiB guarded repeats produce identical
result bytes with zero limit events. The five-part protected plan covers all
16,525 objects. Four additional source/cold cases verify direct/segmented plan
equivalence and retained-consumer protection. The sealed qualification verifies
parser hashes, every segment, resource receipts and original checkout/index
preservation; natural weather publication is verified separately afterward.

Record the exact identities, metadata-candidate scope and resource evidence in
`docs/operations/household-state-blob-lifecycle-20261106.md`. This qualifies dated
inspection/assessment/planning for the registered classes. Derived-result
contracts, complete external/live ownership and consumer roots, operational
policy selection, actual collection/recovery and the wider original plan remain
open. No compound checkbox is closed; no operational policy, service, model or
equipment authority changes.

## Reusable original preparation parent custody

Implement a bounded adapter binding the pinned older snapshot, dated catalog,
actual original namespace and independent private copies. Full domain reads
remain inside the declared unchanged parent closure, preserving actual receipt
signatures, original clocks and default read behavior. A single-pass retained
reader and the existing bounded decoding lease preserve full weather/thermal
checks without repeating preparation validation. Source and frozen scopes each
pass 94 affected cases; nine additional source/cold lease cases pass separately.

The actual pilot reproduces every preceding semantic field and verifies the
v2 thermal handoff with all 36 parents read, no inference or signature
substitution, and zero limit events. The first four-record batch passes under
the measured budget. All 411 preparations are indexed; the complete four-record
batch run is active at this checkpoint, with twenty preparations passed and
zero limit events. Do not infer complete preparation or 375-result thermal
coverage from those records. Record source, tests, actual reads and remaining
coverage/integration/portable-custody gates separately in
`docs/operations/household-state-original-parent-validator-20261106.md`.
No compound task is closed and no operational lifetime, collection, deployment,
model or equipment authority is selected.

## Audit admission interference and natural publication recovery

Actual monitoring finds expired weather despite passing audit worker scopes.
Publisher logs prove audit reservations repeatedly consumed production admission
headroom. Stop new audit dispatch, drain children, preserve all 288 completed
proofs and terminate only the drained owned dispatcher. Normal native/publisher
timers recover fresh weather without a production service, source, configuration
or limit change. A measured one-job 512-MiB resume policy leaves 1,536 MiB of
additional admission headroom and refuses new dispatch when live weather is
stale. Apply the headroom requirement to other background checks as well.

The four-batch resume pilot passes, bringing qualified preparation coverage to
304/411. Fresh natural publication is verified during that pilot and again
afterward. Retain the original outage, publisher admission failures, dispatcher
drain, bounded pilot and API observations separately in
`docs/operations/household-state-audit-production-headroom-20261106.md`.
Complete coverage/assessment, general fairness/monitoring and the original
compound requirements remain open; no checkbox is closed by this recovery.

## Complete preparation custody verifier source

Implement exact worker/index coverage and independent retained-payload census,
original clock/content/bundle/parent rebinding, full worker-package verification
and separate newer verifier provenance. Refuse forged, incomplete, overlapping
or resource-unqualified worker results. Report thermal handoffs and uncovered
thermal originals separately. Initial source regressions pass 30 cases; the
actual package/runtime-count mismatch is retained and corrected, with seventeen
source cases and a final 31-case frozen scope passing. A real four-of-411 input
is refused specifically for incomplete coverage under the corrected package
contract, with zero resource-limit events and original checkout preservation.

Record the software-only qualification in
`docs/operations/household-state-parent-custody-assembly-20261106.md`. The full
411-record run completes through 103 qualified worker batches under the validated
single-job/production-reserve policy. Two independent complete assessments agree
on all preparation data and 370 verified thermal results, exposing five of 375
thermal records without preparation proofs. Both complete assessments hit their
admitted memory caps and remain resource-unqualified; their logical success does
not close the resource gate. Retain both attempts, private-copy cache release and
the automatic review rejection of a larger preference. A safer 1-GiB preference
does not change global or production limits. The explicit bounded reader at
`6821749` subsequently qualifies the complete actual assessment:
52 source / 52 cold cases, real filesystem probe, and actual 411-preparation /
4,540-parent assessment with zero events and 251,465,728-byte peak under 512 MiB.
Exact custody data agrees with the buffered result, preserving five unmatched
thermal records. Retain first-stage collection failure and both prior resource
failures separately; see `docs/operations/household-state-original-hash-reader-20261106.md`.
The five unmatched thermal records subsequently pass independent restoration and
original/copy parent validation at `e87d651`, preserving null result availability
and refusing delivery/receipt synthesis. All 57 source cases and the same 57
closed cases pass; closed execution is split into two complete, disjoint groups
after an audit-only combined-run OOM. Retain that failure and the first partition
runner failure. Actual five-record validation takes 59.25 seconds, peaks at
239,546,368 bytes under 512 MiB, records zero limit events and zero monitored
native kernel entries. Source, test, actual and live evidence remain separate in
`docs/operations/household-state-independent-thermal-custody-20261106.md`.
Complete thermal coverage assembly, durable replay, lifetime-policy integration, live ownership and
collection/recovery remain open. No compound task is closed or collection,
deployment, model or equipment authority selected.

## Complete thermal custody assembler source

Implement one bounded assessment combining the complete preparation census and
independent restoration of unmatched thermal originals. Rebind exact original
metadata and recheck the full union of original/copy parents, parser sources and
worker package at the closing boundary. Ten new source cases pass in 51.10
seconds, peak 192,741,376 bytes under 512 MiB, with zero memory/task limit events.
No availability, delivery, lifecycle, policy, production or collection authority
is inferred. Frozen tests, actual complete assembly and durable replay remain
open in `docs/operations/household-state-complete-thermal-custody-20261106.md`;
no compound checkbox is closed by this source result.

The complete thermal custody source at `761709e` is frozen as 631 files. All
ten new cases repeat successfully from that namespace, and nineteen affected
preparation-assembler regressions pass separately. Both frozen runs have zero
limit events under 512 MiB; peaks are 194,150,400 and 165,531,648 bytes. Preserve
source, frozen verification and actual assembly as separate qualification scopes.
The actual combined assessment is still pending normal resource admission.

## Durable thermal custody replay source

Implement exact private-assessment replay through the original bounded assembler
and original assessment time. Nine energy-only cases pass in 46.98 seconds,
peak 125,947,904 bytes under 256 MiB; one independent thermal replay case passes
in 8.45 seconds, peak 109,252,608 bytes. Both have zero memory/task limit events
and recheck production source hashes. Preserve null availability, unmatched
classification and all original source bindings; no inference or receipt
synthesis occurs. Frozen replay and full-corpus assembly/replay remain open.
The second full-corpus launch defers before execution under unchanged admission
guards. No compound task closes from these source results.

Replay-capable source `1f26fb5` is frozen separately as 631 files. All 39 distinct
frozen cases pass in disjoint 10-replay, 10-assembler and 19-preparation scopes
under 256 MiB, zero limit events. Peaks are 134,909,952 / 193,130,496 /
166,866,944 bytes. Actual assembly and full-corpus exact replay remain separate
open qualifications. Keep global/production admission and resource limits intact.

## Qualified complete dated thermal custody and exact replay

The final replay-capable source `1f26fb5` passes complete actual assembly for
411 preparations and 375 thermal results: 370 preparation-linked plus five
independent originals, with 4,565 distinct original/copy parent objects.
Assembly / separate exact replay take 247.30 / 247.65 seconds, peak
269,369,344 / 270,229,504 bytes under 512 MiB, with zero memory/task limit
events and zero monitored numerical kernel entries. The replay reproduces
all canonical assessment bytes and original clocks/identities. Final
qualification `e6f7743f477ba02c1e1c9223577be9e0d2e8d6a4cf2b6858cbc92f70f99a0942`
verifies 39 distinct frozen cases, ten replay source cases, all evidence hashes,
original checkout/index preservation and fresh natural weather observations.
Five original availability values remain null and no delivery is inferred.
Retain prior pre-execution admission deferrals. See
`docs/operations/household-state-complete-thermal-custody-20261106.md`.
Derived lifetime-policy integration, complete live ownership, portable recovery,
collection/recovery and all remaining compound S00–S22 gates remain open.
No compound checkbox is closed by dated custody qualification.

## Derived original-clock lifecycle integration source

Implement explicit v3 preparation/thermal generation-clock minimum proposals
after complete dated custody, mixed existing/derived rule validation, original
weather receipt reads, full parent/source/worker closing checks and integration
with the dependency-aware planner. Recheck the original namespace after outer
graph callbacks. Preserve v1/v2 contracts and refuse legacy segments as a
substitute for complete v3 custody. Sixteen new cases pass in 46.22 seconds,
peak 141,111,296 bytes under 256 MiB; 121 existing lifecycle/retention cases pass
in 41.77 seconds, peak 159,641,600 bytes. Both have zero limit events and source
hashes rechecked. Retain the first assertion-message mismatch separately.
Frozen execution, full dated-catalog assessment/plan, policy selection, complete
live ownership and collection/recovery remain open; see
`docs/operations/household-state-derived-lifecycle-20261106.md`.

The derived lifecycle source at `82710dd` is frozen as 632 files. All sixteen
new cases and 121 existing cases repeat successfully in separate fixed-256-MiB
scopes, with peaks 139,685,888 / 159,879,168 bytes and zero limit events.
The full diagnostic planner must independently preserve all prior clock
assignments and prove derived minima/accounting under the existing resource,
partition and no-collection boundaries; no broad task closes from frozen tests.

The first full derived lifecycle diagnostic reaches its 600-second deadline
during payload inspection, before final assessment/plan qualification. Peak
362,553,344 bytes under 512 MiB and all limit counters zero do not turn that
timeout into success. Preserve the failure and fresh live observation. A separate
1,500-second internal / 1,560-second scope retry uses the same memory/headroom
guards and read-only progress counters, informed by the prior 93-segment total
of 2,152.42 seconds. Its actual qualification remains open.

## Current quota guidance correction

Recheck the selected component worker's actual quota flag (4,294,967,296 bytes)
and compare its storage/worker source bytes with preserved production `c03a180`.
Correct the canonical operations guide's obsolete 2-GiB statement, retaining the
2026-11-03 snapshot as historical evidence. Document the 32,768 aggregate and
unchanged 16,384 directory/local-graph bounds without changing any runtime quota,
service or resource setting. Private flag/source readbacks are retained under
`artifacts/shared-derived-lifecycle-20261106.local/`; this partial baseline
correction does not complete owner/consumer inventory or S00.

## Qualified dated derived lifecycle and protected planning

Frozen source `82710dd` completes the actual diagnostic planner in 659.45
seconds, peak 373,968,896 bytes under 512 MiB, with zero limit events and zero
monitored numerical kernel entries. It inspects all 5,929 weather payloads and
checks 7,905 original/copy parents. All 2,267 prior assignments remain unchanged;
786 derived generation minima cover 411 preparations and 375 thermal results.
The full 16,525-node graph retains 15,080 objects, with 1,445 diagnostic candidates
and 13,472 unknown lifecycles. Both sets retain original identities and exact
byte accounting; no candidate is collected. Qualification
`53586009f13566e28d509a1cfc2cf3ee4d96c895654b9d35e721f0e6ddfd0dc4`
verifies matching 137-case source/cold coverage, all evidence/source pins,
original checkout/index preservation and fresh live weather. Retain the first
600-second timeout separately. Operational durations, complete live/external
consumer ownership, collection/recovery and all compound S00–S22 gates remain
open. See `docs/operations/household-state-derived-lifecycle-20261106.md`.
