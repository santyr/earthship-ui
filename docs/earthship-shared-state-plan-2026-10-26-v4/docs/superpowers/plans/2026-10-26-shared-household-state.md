# Shared Household State, Forecasting, and Learning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` or `superpowers:subagent-driven-development` when subsequently authorized to implement. Execute task-by-task with failing tests, minimal changes, targeted verification, and isolated commits. Checkboxes below describe future work, not completed implementation.

**Goal:** Give the Earthship one source-qualified household state that supports consistent forecasts, coordinated energy/thermal/ventilation/shade advice, and measurable cross-domain learning without weakening equipment protection or creating competing producers.

**Architecture:** Extend `HouseholdSnapshot` and the existing source/evidence/cycle machinery; publish an immutable `HouseholdState` containing identified current state, a central `ForecastBundle`, compatible advice, and history/learning references. Specialist models and existing device owners remain modular. Shared features, action episodes and chronological outcome evaluation connect learning across domains; UI/OpenHAB/API consumers use projections rather than reselecting or recomputing forecasts.

**Tech Stack:** Existing Python analytical scripts, OpenHAB local interfaces and evidence, PostgreSQL read-only telemetry, app-owned archives/indexes, Svelte/Vite/ECharts, Vitest and Playwright. No new cloud inference, broker, feature-store platform, or independently scheduled forecast service is required.

**Spec:** [Shared-state design](../specs/2026-10-26-shared-household-state-design.md). Required companion contracts: [state/module contracts](../../architecture/household-state-contracts.md), [learning](../../architecture/cross-domain-learning.md), [acceptance](../../verification/shared-state-acceptance.md), [rollout](../../operations/shared-state-rollout.md).

**Baseline:** Reviewed `santyr/earthship-ui` main at `5c41b407bcb1e15fc337fca2a19db21c90bcd22c`. No tests, deployment or hardware checks were performed in this planning task. Reconcile with local concurrent work and installed immutable packages before implementation.

## Global Constraints

- Extend existing `HouseholdSnapshot`, evidence, capabilities and cycle ownership; do not create a second competing input authority.
- One operational source/model-selection policy and publication authority; specialist numerical models remain separate.
- Proposed primary read route is `GET /api/household-state`, schema `earthship-household-state/v1`, maximum 512 KiB uncompressed. `/api/forecast`, when needed, is a projection of the same state, not another producer.
- Forecasts retain original input snapshot, issue, source, model, scenario and expiry. Live observations and actual alarms remain independent and responsive.
- Preserve four-module/20.48 kWh configuration, owner-reported 10% inverter cutoff, existing fresh <=12% critical UI alert, and all BMS/inverter settings. Configuration is not scattered hardcoding.
- 100% reported SoC with absorption is valid. Preserve phase, direction and completion separately; integrate energy continuously; do not fabricate capacity or surplus.
- All-days demand is not essential demand. Established cloudy-day reductions are already in behavior; new conservation must be incremental.
- State/history writes are observational only. No new equipment commands, automatic shade/vent/load permission, freezer-off rule, or hardware commissioning occurs through this work.
- Architecture-only changes first preserve selected numerical behavior. Scientific/model changes have distinct IDs, experiments, acceptance and rollback.
- Train-serving feature definitions are shared. Historical joins honor event time AND information availability; no future observations, late reports or revised forecasts leak backward.
- Correlation can support prediction but does not by itself qualify an action effect. Unknown effects stay unknown.
- Default-off candidate sources, synthetic previews, missing sensors and uncommissioned devices remain so until their own qualified review.
- Reuse current acquisition/training schedules and resource limits. Presentation/API requests do not invoke models, train, or fetch providers.
- Production OpenHAB/telemetry is read-only during inventory and replay. Changes to app-owned observational persistence and approved deployment require the relevant execution gate.

## Review Focus

1. **Torn time/source/scenario combinations:** reject mismatched product parents; distinguish current snapshot from forecast origin (S01, S05–S09).
2. **False action labels and leakage:** commands, previews, autoupdates, acknowledgements and late operator reports cannot become confirmed historical actions (S02–S03, S10–S13).
3. **Cross-domain advice conflicts:** a conserved fan cannot simultaneously supply unmodeled cooling; missing effects cannot be treated as zero (S15–S17).
4. **Upper-SoC and energy-domain errors:** saturation is not completion; terminal charge is not extra nominal storage; losses cannot be counted twice (S04, S14, S18).
5. **Centralization failures:** no new all-or-nothing availability, extra production writer, request-path inference, or unchecked archive growth (S05, S08–S09, S20–S22).
6. **Optimistic learning claims:** temporal overlaps, selective coverage, unsupported action effects and post-advice behavior can make a model appear improved (S10–S14, S20).

## Delivery sequence and dependencies

| Milestone | Tasks | Independently reviewable result |
|---|---|---|
| A — State and evidence | S00–S05 | Shared input semantics, durable events and charge context, bounded state envelope |
| B — One forecast authority | S06–S09 | Selected existing products integrated and consumed consistently, without numerical-model changes |
| C — Learning infrastructure and experiments | S10–S14 | Common features, reproducible episodes, comparative evidence and explicit qualification decisions |
| D — Household scenarios and advice | S15–S17 | Coordinated energy/thermal/vent/shade explanations using shared assumptions |
| E — Extended horizons and release | S18–S22 | Qualified multiday support, monitored migration, old-writer retirement and rollback |

S03 starts action collection early; it need not wait for model experiments. S10 follows its stable history contract. S12–S14 are independent experiments after S11 and may run separately under resource limits. S15 can develop against fixtures once B is stable; real action-effect numbers remain gated by C. S18 depends on the common numerical graph and relevant load/charge contracts, not on a newly qualified shade model. No unavailable hardware is a reason to fabricate evidence or block unrelated state/energy improvements.

## File map and integration rules

The proposed names below are concrete target locations, not proof they do not already exist locally. S00 must find equivalent owners; extend an equivalent rather than create a parallel abstraction. Record any necessary path substitution once in the implementation inventory and update all dependent task references.

**Existing source to extend narrowly:**

- `openhab/scripts/household/snapshot.py`, `evidence.py`, `model_snapshot.py` and their power/weather/energy snapshot adapters: versioned typed input and original-source binding.
- `openhab/scripts/household_cycle.py`: existing issue coordination and artifact publication; integrate one selected root owner.
- `openhab/scripts/household/planning.py`, `capabilities.py`, `control_contracts.py`: preserve owner/hard gates and old replay. Advisory suggestions must not widen executable intents.
- `openhab/scripts/weather_learning/provider.py`, `production_thermal_source.py`: central source/correction selection and thermal forcing, not reads back through UI publication.
- `openhab/scripts/household_pv_model.py`, `household_energy_forecast.py`, `household_profiled_storage.py`, `household_profiled_forecast.py`, `household_calibrated_energy.py`, `household_component_energy.py`, `component_household_worker.py`, `daily_pv_worker.py`, and selected actual owners: shared products and baseline preservation.
- `openhab/scripts/household_ac_load_model.py`, existing selected thermal and weather learners, and `household_outcomes.py` family: common features and identified scoring, without replacing tested algorithms solely for uniform names.
- `openhab/rules/bms-runtime-estimator.js` / evidence variant: only the locally verified owner and actual consumers for TTF semantics; preserve numeric compatibility until migration.
- `src/lib/household/observationServer.js`, `observationClient.js`, verified production route registration, `src/lib/openhab/store.js`: shared operational read path and existing live telemetry.
- `src/screens/Home.svelte`, `Energy.svelte`, `Weather.svelte`, `Earthship.svelte`, existing Shades/Controls owners and chart/card consumers identified in S00; `src/lib/household/recommendations.js`, `src/lib/thermal/modelResult.js`: consume shared results without reviving unqualified action markers.

**Proposed focused modules:**

- `household/state_fields.py`, `state_contracts.py`, `state_history.py`, `action_history.py`, `state_publication.py` under `openhab/scripts/`.
- `household/forecast_contracts.py`, `forecast_selection.py`, `forecast_graph.py`, `forecast_views.py`: revision-3 forecast work within shared state, not a separate live object owner.
- `household/features.py`, `learning.py`, `scenarios.py`, `advisories.py`: shared feature contract, evaluation, bounded scenarios and advice.
- `openhab/scripts/household_charge_context.py`, `household_charge_accounting.py`: charge semantics and episode accounting.
- `openhab/scripts/household_state_audit.py`: bounded read-only inspection/replay/report entry point, not a permanent service.
- `src/lib/household/state.js`, `stateStore.js`, and `.test.js` companions; `src/lib/ui/HouseholdAdvice.svelte` and `EnergyOutlook.svelte`.
- `openhab/scripts/test_household_state_*.py`, `tests/e2e/household-state.spec.js`, `tests/e2e/household-advice.spec.js`: new contracts and fixtures. Keep existing affected tests.
- `docs/operations/household-state.md`, `docs/operations/household-state-source-map.json`, `docs/operations/household-state-retirement.json`, and private `reports/shared-state-*` outputs.

Policy manifests should use the existing configuration/registry ownership. Add a closed, versioned local policy only where none exists. Private effective policy can be outside Git with a redacted example. Do not commit household logs, private positions, coordinates or credentials.

---

## S00 — Establish the local baseline and implementation boundaries

**Depends on:** this package. **Files:** create the operations source map and baseline report; read current code/configuration/services without changing them.

**Produces:** an authoritative installed/source/consumer matrix, ownership map, fixture list, baseline commands/results, resource budgets, and explicit pending approval fields.

- [ ] Record current commit, branches, dirty files and concurrent agent work; establish an isolated branch/worktree through the project's existing workflow. Do not reset, stash, overwrite or deploy someone else's work.
- [ ] Resolve installed UI, weather, component-PV, thermal, demand, scoring and owner-rule versions and schedules. List every writer and every consumer of forecast/thermal/runtime/shade/vent Items and HTTP artifacts. Classify production, selected, shadow, unselected, compatibility, preview and replay separately.
- [ ] Trace entity/source bindings, ChargerStatus, physical feedback versus autoupdate, last-native-observation versus last-change time, source limits and retention. Read Solar_PV canonical engineering context; verify current topology and source epochs. Record uncommissioned sensors/motors explicitly.
- [ ] Capture bounded representative originals for sunny/full, cloudy/reduced-use, reported-100%/absorption, missing/stale, shade/vent unknown and manual override cases. Use synthetic cases where no observation exists and label them synthetic.
- [ ] Instrument provider selection, geometry, model evaluation, independent replay, timers, API polling and output writes. Record CPU/memory/disk/latency and issue deadline headroom without adding provider downloads or changing production cadence.
- [ ] Run the existing local frontend/backend baselines using their verified environments. Record pre-existing failures separately; do not claim this planning review ran them. Commit only the approved redacted inventory, fixtures and test documentation.

**Exit:** the agent can name the real owner and consumers of each affected output. Missing privileged access is a documented blocker to that live verification, not permission to guess or modify another owner.

## S01 — Version the shared input and entity contracts

**Depends on:** S00. **Files:** `household/state_fields.py`, `state_contracts.py`; extend snapshot/evidence/version dispatch; test `test_household_state_contracts.py`.

**Consumes:** source registry, old snapshot fixtures. **Produces:** `normalize_observation(...)`, `build_household_snapshot(...)`, and `validate_household_state(...)` signatures in the contract document.

- [ ] Write failing tests `test_two_zone_temperatures_keep_identity`, `test_boolean_not_numeric`, `test_unknown_position_is_not_closed`, `test_one_selected_owner_per_semantic_key`, `test_sensor_epoch_change_preserved`, and `test_old_snapshot_replay_unchanged`. Assert an unknown shade position is null with a reason, not 0%.
- [ ] Add clock tests for future availability, stale native observation, fresh unchanged native poll, unsupported unit and mismatched physical scope. Require field-group skew instead of one unrelated global synchronization assumption.
- [ ] Run `PYTHONPATH=openhab/scripts python3 -m unittest discover -s openhab/scripts -p 'test_household_state_contracts.py'`; confirm failures expose missing new behavior.
- [ ] Implement bounded typed multi-entity fields through the existing immutable snapshot base and a new version dispatch. Keep historical numeric `Observation`/`ROLES` behavior intact. Separate measurement, operator report and derived estimate.
- [ ] Re-run to pass plus all affected old snapshot/evidence tests. Verify public/private bounds and immutable copy behavior. Commit the input contract separately from numerical model changes.

## S02 — Bind actual observations and capability context once

**Depends on:** S01. **Files:** current evidence collectors/adapters identified in S00, registry bindings, `test_household_state_sources.py`.

**Produces:** one source-qualified snapshot feed using existing acquisition, with native source timestamps and explicit domain availability; no additional per-model hardware poller.

- [ ] Write failing tests `test_restore_does_not_confirm_device`, `test_autoupdate_not_motor_feedback`, `test_unchanged_poll_is_fresh`, `test_idle_inverter_not_active_mppt`, `test_unknown_vent_does_not_erase_pv`, and `test_mapping_change_ends_old_epoch`.
- [ ] Run the source tests to verify failure, then adapt existing receipts for energy, thermal, weather and known openings/shades. Preserve source identities, transforms and native enum values. Add observation receipts only where actual existing acquisition lacks provenance.
- [ ] Record capability/commissioning and owner overrides separately from observed positions. Map the 26 preview slots only where real bindings exist; a preview value never enters the physical snapshot.
- [ ] Test invalid/NULL/UNDEF data, conflicting device states, duplicated/reordered delivery and native disconnection. Ensure observations retain their original clocks through the central object.
- [ ] Re-run source regressions and confirm no provider/device acquisition multiplication. Commit source bindings and redacted registry updates; no live equipment action is part of this task.

## S03 — Retain append-only state, action and outcome evidence

**Depends on:** S01–S02. **Files:** `household/state_history.py`, `action_history.py`, audit/import wrapper, `test_household_state_history.py`.

**Interfaces:** `append_fact(fact, *, store, guard) -> str`; `read_as_known(*, store, keys, as_of, known_at, policy) -> dict`; `append_action_event(event, *, store, guard) -> str`. Reuse equivalent existing storage owners.

- [ ] Write failing tests `test_late_report_not_known_earlier`, `test_ack_not_physical_action`, `test_replay_duplicate_idempotent`, `test_distinct_unchanged_observations_retained`, `test_append_correction_preserves_original`, `test_index_rebuild_reproduces_history`, and `test_unconfirmed_action_outcome_unknown`.
- [ ] Run `test_household_state_history.py`, then implement append-only events and immutable snapshot/outcome references with a rebuildable index. Production telemetry tables remain read-only. Enforce bounded reads, private file permissions and source retention for dependent artifacts.
- [ ] Import existing owner request/outcome and operator action evidence using original times/IDs. Do not invent missing command-to-feedback correlation or historical vent/shade state. Record sources of manual changes where available.
- [ ] Test interrupted writes, duplicate messages, restart, index loss, delayed physical feedback and a source gap spanning an action. Gapped episodes are censored, not filled by next available state.
- [ ] Run replay and storage tests; prove no equipment-command capability in the ingestion path. Commit. Start observational collection through existing scheduling only after its separate approved install gate.

## S04 — Make charge state and accounting explicit

**Depends on:** S02–S03. **Files:** `household_charge_context.py`, `household_charge_accounting.py`, actual runtime TTF consumers, `test_household_state_charge.py`.

**Interfaces:** `derive_charge_context(*, phase_evidence, soc_evidence, battery_power_evidence, voltage_evidence, completion_evidence, history, policy, now) -> dict`; `reconcile_charge_episode(*, ordered_power_intervals, charge_milestones, coverage_policy) -> dict`.

- [ ] Write `test_100_absorption_not_complete`: SoC 100, verified absorption and positive terminal power yields absorption/charging/in-progress with null completion ETA and unchanged raw SoC. Add absorption with negative power; direction must be discharging, not inferred from phase.
- [ ] Write accounting fixtures: 500 W charge for one saturated-SoC hour equals 0.5 kWh terminal charge; 100 W discharge for 30 minutes equals 0.05 kWh discharge. Neither creates energy above nominal capacity. First 100%, absorption transitions and supported completion have distinct endpoints.
- [ ] Add `test_zero_ttf_not_completion`, `test_cloud_low_current_not_completion`, `test_float_alone_not_capacity_test`, and `test_historical_bulk_not_relabelled`. Verify the actual deployed runtime-estimator variant and all zero-sentinel consumers before any semantic change.
- [ ] Run `test_household_state_charge.py` to fail, implement evidence/accounting semantics, then rerun to pass. Do not yet change the storage numerical model or BMS settings.
- [ ] Publish a private charge-episode diagnostic from available synchronized originals, including incomplete cases and remaining unknowns. Commit semantic fixes separately from later candidate modeling.

## S05 — Assemble the common household read model

**Depends on:** S01–S04. **Files:** `household/state_publication.py`, contract module, existing coordinator hooks; `test_household_state_publication.py`.

**Interfaces:** `assemble_household_state(...)`, `publish_household_state(...)` per contracts. At this stage forecasts may be null or identified legacy-adapter products; no new numerical owner.

- [ ] Write failing tests `test_atomic_state_commit`, `test_new_snapshot_does_not_recenter_forecast`, `test_old_job_cannot_replace_newer`, `test_missing_thermal_is_partial`, `test_corrupt_root_refused`, `test_failed_write_keeps_old_id_old_expiry`, and `test_restart_does_not_refresh_observation`.
- [ ] Run publication tests, then implement immutable assembly and atomic pointer advancement under the existing owner coordination. Artifact IDs form a directed graph without self-referential hashes. Late partial output creates a new release, never mutates an old one.
- [ ] Implement per-product applicability against current evidence. Preserve frozen forecast validity unless a documented live invalidation policy applies; old input TTL expiry alone does not retroactively erase a valid as-issued forecast.
- [ ] Test publication racing with an observation update, no available forecast, full disk, lost index, unsupported schema and 512-KiB bound. Avoid locks held through network requests or model training.
- [ ] Re-run existing cycle/receipt tests and commit the read-model layer. Actual alarm paths remain operational without this publisher.

## S06 — Centralize forecast and model selection

**Depends on:** S05 and S00 selected-owner map. **Files:** `household/forecast_contracts.py`, `forecast_selection.py`, provider/thermal source adapters; `test_household_state_selection.py`.

**Interface:** `select_forecast_inputs(*, originals, model_registry, policy, as_of, requested_coverage) -> dict` is pure and performs no acquisition.

- [ ] Write failing tests with distinct near/extended weather values: `test_same_interval_same_parent`, `test_short_slice_does_not_reselect`, `test_original_run_identity_retained`, `test_unqualified_model_not_selected`, `test_invalid_original_not_silent_fallback`, and `test_no_future_source`.
- [ ] Run the tests, then implement one versioned source/correction/model selection policy preserving locally selected choices first. Explicitly retain target-specific correction scope and unsupported intervals.
- [ ] Replace numerical input reads from published UI Items with references to selected underlying products. Preserve original raw comparison sources and old issue replay; do not flatten a composite into a fictitious single upstream run.
- [ ] Test lost extended coverage with valid near coverage, expired corrections with declared eligible raw fallback, native component support and coherent ensemble-member identity. No undeclared alternative provider is introduced.
- [ ] Verify selections against S00 fixtures; commit architecture-only parity. Any changed model choice gets a separate experiment/approval record.

## S07 — Share numerical products and derive summaries

**Depends on:** S06. **Files:** `household/forecast_graph.py`, `forecast_views.py`; existing PV, load, storage, thermal and daily workers; `test_household_state_graph.py`, `test_household_state_views.py`.

**Interfaces:** `evaluate_forecast_products(...)` and `summarize_forecast(...)` per contracts. Use current kernels as adapters; do not rewrite physics during consolidation.

- [ ] Write failing call-counter and parity tests `test_each_numeric_key_once`, `test_verification_replay_separate`, `test_daily_equals_interval_sum`, `test_remaining_not_full_day`, `test_dst_energy_conserved`, `test_bank_change_invalidates_storage_only`, `test_behavior_change_invalidates_dependents`, and `test_shared_irradiance_not_double_corrected`.
- [ ] Run both tests, then cache/reuse by numerical inputs/model/configuration/scenario/interval. Preserve explicit independent verification; wrapper-only timestamps must not rerun identical physics. Key a node on its consumed dependency slices, not the entire latest HouseholdState ID, so an unrelated sensor update does not invalidate weather or geometry.
- [ ] Feed selected SoC, PV capture/unaccepted energy, demand and summaries from the same scenario. Keep potential array DC, controller output, stored energy and household AC distinct. Daily output aggregates the selected interval product; no separate operational daily-PV inference remains after migration.
- [ ] Support existing extended daily PV by computing its required intervals through the same shared kernel. If a stage only supports 24 hours, mark later PV unavailable rather than secretly retaining a second forecaster. Preserve the weather forecast separately.
- [ ] Verify exact arithmetic or existing declared tolerance against S00 originals and old replay. Instrument which calls are production versus audit. Commit in narrow kernel-adapter slices.

## S08 — Commit one selected forecast inside shared state

**Depends on:** S05–S07. **Files:** existing household cycle/selected worker, state publication; `test_household_state_cycle.py`.

**Produces:** one bounded selected `ForecastBundle` attached to a committed state; current readings can update independently without rerunning inference.

- [ ] Write `test_cycle_freezes_model_selection`, `test_late_model_cannot_mutate_issue`, `test_partial_forecast_new_release`, `test_failed_thermal_keeps_weather_pv`, `test_deadline_does_not_publish_mixed_issue`, and `test_snapshot_update_not_new_provider_fetch`.
- [ ] Run tests to fail; bind computation to an input snapshot and selected artifacts in the actual existing coordinator. Preserve current issue publication deadlines/validity, admission guards, CPU/RAM/no-swap and disk budgets. Do not attach by filename without confirming the selected owner.
- [ ] Coalesce superseded work, bound queue size to existing policy, and cancel only safely cancellable optional work. Never refresh stale source clocks to meet a deadline. Publish explicit partial status where allowed.
- [ ] Test race/crash/restart/provider delay, stale model, changed configuration mid-cycle and current alarm precedence. Preserve evidence required to reproduce the original release.
- [ ] Re-run affected producer/consumer/runtime-manifest tests and commit. No additional permanent forecast timer or daemon is introduced.

## S09 — Migrate UI and algorithm readers to the shared object

**Depends on:** S08. **Files:** shared JS state/parser, observation route/client, Home/Energy/Weather/Earthship/Shades readers and chart/cards, tests `state.test.js`, `stateStore.test.js`, `household-state.spec.js`.

**Interfaces:** four selector/parser functions in the contract document; one shared `householdState` store with clock-driven expiry, not independent polling per screen.

- [ ] Write failing fixtures for one operational fetch per refresh, SoC/PV/demand parent equality, daily-PV equality across views, unknown component handling, idle-screen expiry, no request-path inference, and no command from view/what-if interaction.
- [ ] Run `npm run test:unit -- src/lib/household/state.test.js src/lib/household/stateStore.test.js`; confirm missing behavior, then implement `GET /api/household-state` through actual development/production route owners with the declared byte/privacy bounds.
- [ ] Migrate Energy first to eliminate mixed forecast bases, then remaining screens and backend consumers. Keep current telemetry/alarms distinct and responsive. Use `HouseholdState` selectors rather than introducing a second forecast state store.
- [ ] Add compatibility projection only for a locally identified consumer. If `/api/forecast` is still just a proposal, do not build it; if installed, make it a same-state view pending retirement. Public reads remain read-only and cannot train or query providers.
- [ ] Run unit/build/fixture e2e and 1340×800 / 1280×720 geometry tests; inspect screenshots. Do not claim phone qualification. Commit the consumer migration separately from new advice UX.

## S10 — Create common features and point-in-time datasets

**Depends on:** S03, S06–S08. **Files:** `household/features.py`, history/outcome adapters; `test_household_state_features.py`.

**Interfaces:** `build_features(...)` and `build_training_dataset(...)` per contracts; outputs include dataset/feature identities and exclusions.

- [ ] Write failing `test_online_offline_features_equal`, `test_late_weather_not_historical_input`, `test_label_not_available_before_cutoff`, `test_training_transform_not_fit_on_test`, `test_operator_report_available_when_entered`, `test_future_prediction_not_measured_label`, and `test_mixed_bank_epochs_refused`.
- [ ] Run tests, then implement a small explicit feature registry and shared transformation library over existing archives. Preserve feature availability time, window coverage, native units, missing indicators and source epochs; no generic all-sensor feature dump.
- [ ] Add target/episode builders for demand days, charge cycles, storms, vent/shade events and thermal outcomes. Unknown/incomplete action history yields censored or predictive-only episodes, never synthetic confirmation.
- [ ] Retain exact serving feature vectors or reconstructable identities. Compare offline vectors to retained online vectors; report disagreement rather than silently normalizing it away.
- [ ] Run leakage and replay tests plus existing scoring regressions. Commit dataset/feature plumbing with private manifests and redacted test fixtures.

## S11 — Implement cross-domain experiment and promotion reports

**Depends on:** S10. **Files:** `household/learning.py`, existing learner/scorer adapters, audit entry point; `test_household_state_learning.py`.

**Interface:** `score_candidate(*, baseline, candidate, dataset_manifest, evaluation_policy) -> dict`; use existing artifact/selection ownership for any later approved promotion.

- [ ] Write failing `test_episode_split_disjoint`, `test_overlapping_targets_purged`, `test_matched_coverage_comparison`, `test_as_served_and_retrospective_separate`, `test_prediction_skill_not_action_authority`, and `test_unset_promotion_policy_blocks_selection`.
- [ ] Run tests; implement chronological grouped folds, explicit embargo/target-maturity rules, feature ablation, regime/phase slices and whole-episode counts. Preserve baseline versions and all unsuccessful candidates.
- [ ] Fix promotion policy before final evaluation: target, practical improvement, support, tail non-regression, coverage and resource limits. Unset values default to no promotion; policy selection is an evidence-review deliverable, not a guessed statistical threshold.
- [ ] Generate the required hypothesis/dataset/fold/ablation/qualification reports. Show inadequate evidence as a result, not a passing score or endless unreported waiting period.
- [ ] Validate determinism and no-leakage using synthetic fixtures; run bounded real-data analysis locally where sources exist. Commit evaluator/reporting code; no production model selection changes in this task.

## S12 — Evaluate behavior-aware electrical demand

**Depends on:** S11. **Files:** `household_ac_load_model.py` candidate adapter, features and scenario configuration; `test_household_state_behavior.py`.

**Produces:** H01 decision and a qualified-or-conditional demand scenario contract; original daily profile remains the baseline.

- [ ] Write failing `test_existing_pumps_not_saved_twice`, `test_clouds_not_behavior_confirmation`, `test_conservation_not_essential_floor_violation`, `test_night_saving_timed`, and `test_shifted_energy_reappears_in_rebound_window`.
- [ ] Run tests; fit/test transparent normal/cloudy/extra-conservation variants only from supported observations or clearly owner-declared assumptions. Record which portion of a load is already in the baseline.
- [ ] Compare later nighttime and cloudy-day energy errors, cumulative deficits and coverage against the actual selected profile. Do not reuse the all-days audit average as fixed demand or fit every missing sensor as off.
- [ ] Quantify feasible incremental nighttime budgets only when actual demand supports them. Human-selected what-if use remains hypothetical until observations support a change.
- [ ] Publish H01 ablation/qualification outcome and commit candidate/tests. Promote only through the separate policy gate; a rejected refinement leaves the baseline operational.

## S13 — Evaluate shared thermal, vent and shade features

**Depends on:** S11 and current action evidence. **Files:** actual selected thermal learner/serving adapters discovered in S00, shared features; `test_household_state_thermal_actions.py`.

**Produces:** H02/H03/H05 predictive and effect-qualification decisions, separately by zone, action type and evidence regime.

- [ ] Write failing `test_preview_not_training_position`, `test_command_not_action_label`, `test_air_and_mass_proxy_distinct`, `test_solar_admission_not_array_pv`, `test_fan_energy_thermal_schedule_same`, `test_unknown_action_effect_not_zero`, and `test_sensor_placement_epoch_split`.
- [ ] Run tests; add source-qualified position/duration, delta-temperature, wind, solar-angle and fan-demand features to the existing physical/residual model path as candidates. Keep original selected thermal model unchanged for baseline comparison.
- [ ] Test by later whole action episodes and seasons. Compare current-state predictive improvement separately from counterfactual intervention effects. Diagnose heat-triggered shade closure, occupant behavior and simultaneous changes; insufficient comparable action evidence blocks effect qualification.
- [ ] Do not commission hardware, move shades/vents, or manufacture actions from hourly trajectory markers. Where observations are unavailable, deliver passing software fixtures and a concrete missing-evidence report; independent energy work continues.
- [ ] Record zone/action support, negative results, uncertainty and resource costs. Commit reproducible candidates and evaluator hooks. Any selected model change requires its own review and rollback ID.

## S14 — Evaluate charge-aware storage/capture candidates

**Depends on:** S04, S11. **Files:** existing storage/capture kernels via versioned candidate adapter, `test_household_state_charge_model.py`.

**Produces:** H04 decision; either a qualified versioned numerical refinement or an explicit semantics-only outcome.

- [ ] Write `test_no_capacity_from_zero_soc_delta`, `test_no_energy_above_supported_capacity`, `test_phase_not_repeated_for_entire_forecast`, `test_captured_not_potential_pv`, `test_losses_not_double_counted`, and `test_missing_charge_model_keeps_conditional_baseline`.
- [ ] Run tests; reconcile actual terminal/controller/AC energy boundaries and charge-cycle endpoints. Keep meter loss, balancing and unidentifiable storage changes separate.
- [ ] Compare taper/acceptance or initial-state candidates only where synchronized data identifies their effects. Do not add post-100% kWh to nominal capacity, prescribe tail-current settings, or force Float as an energy reset.
- [ ] Evaluate later independent charge cycles plus subsequent discharge/storm troughs. A better upper-SoC fit cannot justify worse depletion prediction. Preserve the source's original physical-qualification flags and error cohorts.
- [ ] Publish H04 report and commit supported changes as new model IDs. Keep baseline conditional and completion ETA unknown wherever identification fails; this does not block honest phase display or independent warnings.

## S15 — Evaluate bounded whole-house scenarios

**Depends on:** S07–S08; use available S12–S14 candidates only at their qualified level. **Files:** `household/scenarios.py`, graph adapters; `test_household_state_scenarios.py`.

**Interface:** `evaluate_household_scenarios(*, snapshot, selected_inputs, scenario_specs, models, policy, cache, guard) -> dict`. Returns scenario-specific forecast products and unavailable effects, not commands.

- [ ] Write failing `test_baseline_always_present`, `test_joint_effects_not_summed`, `test_fan_off_updates_demand_and_thermal`, `test_unknown_coupling_blocks_numeric_benefit`, `test_same_initial_charge_context`, `test_no_action_feedback_recursion`, and `test_eight_scenario_bound`.
- [ ] Run tests; define baseline plus bounded cloudy, extra-conservation, shade, vent, fan and combined schedules. Reuse unchanged weather/PV/geometry products and invalidate only affected descendants.
- [ ] Require one action schedule across coupled electrical/thermal calculations. Do not assume shade movement changes array PV without a verified physical link, or infer new loads from an absent energy model.
- [ ] Test unfinished absorption, incomplete recharge, winter heat retention, summer overheating, unknown openings and an already-off fan. Counterfactuals retain source/model/action-effect qualification and clear scenario IDs.
- [ ] Rerun all scenario/accounting tests; commit a read-only scenario evaluator. Unknown effects produce an explicit partial result, not a false quantified improvement.

## S16 — Coordinate non-conflicting household advice

**Depends on:** S15 and approved advisory policy. **Files:** `household/advisories.py`, reuse current capability/planning checks; `test_household_state_advice.py`.

**Interface:** `coordinate_advice(...)` from contracts. No executable owner request or transport import is allowed.

- [ ] Write tests `test_conflicting_vent_and_heat_advice_resolved`, `test_protected_load_not_recommended_off`, `test_manual_override_wins`, `test_uncommissioned_shade_not_actionable`, `test_no_feasible_scenario_abstains`, and `test_unknown_safety_input_not_pass`.
- [ ] Add exact energy fixtures: initial 85%, trough 9%, final 95% is cutoff risk; exactly 10% counts as crossing; fresh measured <=12% remains critical despite sunny forecasts; 100%/absorption is not automatically green or orange. Unapproved reserve policy cannot invent new live green status.
- [ ] Run tests; filter candidates through hard constraints, then select a compatible scenario using explicit owner preferences and supported trade-offs. Keep no-action/abstention available. Unknown action effects cannot produce precise energy or temperature benefits.
- [ ] Implement immediate escalation/expiry and de-escalation after two distinct valid issues plus ten minutes. Repeated delivery of the same issue does not count; acknowledgements and UI what-if choices do not clear risk.
- [ ] Include minimum/time, horizon, assumptions, incremental conservation, thermal trade-offs, charge phase and confidence reasons in a deterministic report. Commit with proof of no new dispatch capabilities.

## S17 — Present integrated advice without conflating observations or control

**Depends on:** S09, S16. **Files:** `HouseholdAdvice.svelte`, `EnergyOutlook.svelte`, existing screens/read adapters; `tests/e2e/household-advice.spec.js` and component tests.

**Produces:** consistent Home/Energy/Earthship/Shades explanation, visible limitations and conditional what-if comparisons.

- [ ] Write failing fixtures for every outlook color/label, phase/direction/completion combination, unsupported shade/vent effect, material current-state divergence, actual alarm, long copy and expired state. Assert color is not the only cue.
- [ ] Implement a prominent outlook cue separate from actual SoC geometry and measured history. Show the minimum rather than just final trajectory point. At 100%/absorption show finishing status and no false zero-minute completion.
- [ ] Explain linked thermal and electrical consequences from the same selected scenario; identify existing cloudy-day habits and the extra requested change. A view-only alternative is labeled as hypothetical, not activated household policy.
- [ ] Keep commissioned manual controls separate with existing owner/hold/confirmation checks. Advice-details, acknowledgement and what-if views send no equipment command. No new arbitrary event-writing web API is needed; approved local annotations stay observational.
- [ ] Run component/e2e/build/geometry tests at supported sizes and inspect screenshots. Verify one state fetch and no duplicate forecast/store on multi-screen navigation. Commit presentation with reversible feature flags.

## S18 — Qualify multiday trajectories through the same graph

**Depends on:** S07–S08, S12, S14 semantics, applicable S15 scenario interfaces. **Files:** actual 24-hour bounded source/load/storage/thermal producers/readers and versioned schemas; `test_household_state_horizons.py`.

**Produces:** 72-hour products only for domains with complete support; no hidden second multiday forecaster.

- [ ] Write failing `test_24h_cannot_claim_72h`, `test_missing_future_not_zero_pv`, `test_later_storm_after_partial_recharge`, `test_bright_interval_recovers_storage`, `test_taper_state_carried_across_steps`, and `test_dst_horizon_is_elapsed_hours`.
- [ ] Run tests; extend source/feature/load/integration bounds and explicit native temporal semantics through one shared graph. Keep current charging phase as an initial observation, not a repeated future fact.
- [ ] Retain mean/interval energy conservation and horizon-specific error reporting. Do not extrapolate unsupported thermal dynamics or repeat tomorrow's PV. A 72-hour energy result can coexist with a 24-hour thermal result without pretending joint qualification beyond 24 hours.
- [ ] Compare chronological events with original forecasts and supported behavior. Show separate remaining-day/full-day summaries, cutoff crossings and unmet demand; a later recovery cannot erase an earlier cutoff.
- [ ] Promote only supported 72-hour capabilities after their gate. Leave 120 hours explicitly optional. Commit new versions with old 24-hour replay intact.

## S19 — Migrate OpenHAB/rule consumers with a single read projection

**Depends on:** S09, S16; S18 only where multiday fields are consumed. **Files:** existing fixed projection publication and actual read-only rule adapters identified in S00; `test_household_state_openhab_views.py`.

**Produces:** bounded same-state JSON projection and a consumer migration table; no new automatic actuation.

- [ ] Write `test_projection_no_model_call`, `test_projection_ids_match`, `test_scalar_updates_not_atomic_decision`, `test_forecast_does_not_overwrite_measured_item`, `test_expired_projection_unavailable`, and `test_no_new_owner_permissions`.
- [ ] Run tests; expose necessary state/bundle/scenario IDs, clocks and advice via the existing Item/JSON interface or one approved bounded String Item if none exists. Projections read a committed release only.
- [ ] Convert identified algorithm consumers to the shared object/read library. Preserve legacy numeric Items as temporary views where needed; no consumer may recalculate a competing SoC/PV/thermal forecast from them.
- [ ] Keep instantaneous BMS/current-load runtime as a differently labeled diagnostic if still needed. Do not promote the default-off pre-dusk candidate or its legacy minimum clamp into a 10% cutoff model.
- [ ] Verify no extra equipment commands, no new control-capability type and no measured history changes. Commit projection/consumer changes with named compatibility expiration gates.

## S20 — Add lineage, quality, drift and resource monitoring

**Depends on:** S10–S19 as each capability lands. **Files:** existing monitor/scoring owners, `household_state_audit.py`; `test_household_state_monitoring.py`.

**Produces:** operational health versus scientific-performance reports, with unambiguous separation.

- [ ] Write tests for source age, model out-of-support, train/serve feature mismatch, observation epoch change, late outcome maturity, coverage drop, duplicate writer, request-path inference and deadline-budget breach.
- [ ] Run tests; expose state/bundle/feature/model identities, component age/missingness, qualified coverage, recomputation counts, API fetch counts, queue/deadline/resource usage, and archive retention headroom.
- [ ] Score as-issued predictions on matured actual outcomes and supported behavior slices. Keep post-intervention diagnostic replay separate. Never automatically refit or grant control authority because drift is detected.
- [ ] Use existing fallback/withdrawal policy for invalid sources or expired models. Performance-triggered withdrawal/promotion thresholds require a fixed evaluation policy, not ad hoc reactions to one bad hour.
- [ ] Run monitoring/restart/load fixtures and compare resource results to S00. Commit reports and operational alarms; no percentage speedup or accuracy claim without measurement.

## S21 — Retire redundant operational producers, preserve replay

**Depends on:** S09, S19–S20 and parity/consumer coverage. **Files:** retirement registry, deployment manifests and old operational readers/writers; `test_household_state_authority.py`.

**Produces:** one active owner and explicitly limited compatibility surfaces, with original historical runtimes still available for replay.

- [ ] Write failing import/route/call tests proving operational UI/projection paths cannot select provider/model fallbacks or invoke numerical kernels, and each current artifact has one writer.
- [ ] Run tests; for each old raw/profiled/calibrated/daily/thermal/advisory writer name its real consumers, replacement projection, retention/removal gate and rollback. Disable only the installed owner whose consumers have migrated, under approved deployment.
- [ ] Do not remove independent verification, unselected experiment code or old immutable model runtimes merely because they appear redundant. Prevent them from publishing operational output unless explicitly selected by the central policy.
- [ ] Compare real production invocation/resource counts with S00. Prove same-key work is shared and no new provider download/daemon has been introduced. Preserve original archives.
- [ ] Test rollback with old/new publisher mutual exclusion and unchanged expiry. Commit retirement evidence; no indefinitely active hidden fallback behind the new facade.

## S22 — Verify end-to-end, release in stages, and hand over

**Depends on:** preceding applicable tasks. **Files:** all regression suites, operations documentation, report package and release manifests.

**Produces:** auditable implementation closure, staged observational/advisory release, and separate qualification status for unsupported hardware/models.

- [ ] Execute the acceptance matrix, targeted backend tests, existing affected Python suites, frontend unit/build/e2e/geometry, independent replay and fault-injection cases. Record exact commands, environments, counts, failures and justified skips.
- [ ] Replay available September/October storms and charge cycles, plus supported thermal/vent/shade episodes. Preserve original forecast/state/effect uncertainty. Synthetic rare storms test logic only.
- [ ] Run shadow releases with the old display/owners still authoritative; verify lineage, numerical parity, alarms, no command traffic and resource headroom. Promote read-only shared display before human advice; each model promotion remains separate.
- [ ] Exercise rollback after crash, malformed artifact, expired source, failed model, delayed weather and partial current snapshot. Demonstrate hardware/manual protections continue even when the central publisher is unavailable.
- [ ] Update actual deployed-source/owner/consumer maps, Solar_PV context only within authorized scope, model decisions, operational instructions and retention policy. Do not describe preview shades as installed or code completion as proven winter resilience.
- [ ] Deliver the evidence package listed below. Mark implementation, deployment, physical commissioning, predictive qualification and action-effect qualification separately. Explain every remaining evidence gate without implying the entire software plan is incomplete.

## Verification commands

Run in the verified local environment. These are instructions for future execution, not passed results from this document:

```sh
npm run test:unit
npm run build
npm run test:e2e
npm run test:geometry
PYTHONPATH=openhab/scripts python3 -m unittest discover -s openhab/scripts -p 'test_household_state_*.py'
```

Also run all affected existing household/native/weather/thermal/charge/owner regression suites using the repository's current selected interpreters and manifests. A new test prefix is not a substitute for those suites. Sensor integration runs only in the explicitly provisioned disposable environment; software qualification does not commission real radios.

## Required implementation handoff artifacts

Create private, redacted-for-review outputs under `reports/shared-household-state/`: `REPORT.md`, `SOURCE_AND_OWNER_MAP.json`, `REQUIREMENTS_STATUS.json`, `STATE_AND_FEATURE_CONTRACTS.json`, `SCENARIO_AND_ADVICE_EXAMPLES.json`, `MODEL_QUALIFICATION.json`, `RESOURCE_COMPARISON.json`, `TEST_RESULTS.md`, `MIGRATION_AND_ROLLBACK.md`, and `REVIEW_FOR_HEX.md`. Include reproducible references, not credentials or raw private occupancy/location data. Archive relevant bounded fixtures and plots; keep originals in their protected existing stores.

## Definition of done

Every operational prediction/advisory identifies its state, scenario, source, model and interval. Current facts, estimates, actions and predictions stay separate. All domains share the appropriate inputs and feature definitions. Daily/interval energy reconciles; historical feature construction excludes later knowledge; cross-domain hypotheses have documented results; recommendations are compatible and explain uncertainty; expired or unknown evidence never becomes false reassurance. Only approved observational/advisory changes are deployed, old competing writers are retired or explicitly bounded, and hardware/owner authority is unchanged.
