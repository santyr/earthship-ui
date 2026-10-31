# Earthship Shared Household State, Forecasting, and Learning

## Complete plan · Revision 4 · October 26, 2026

This is the complete, self-contained reading edition of the planning package. It supersedes revisions 1–3. The ZIP preserves the individual documents at repository-ready paths. No application implementation, GitHub publication, production deployment or device action has been performed by creating this plan.

**Implementation scope:** shared current state and history; central specialist-model forecasting; energy, thermal, ventilation and shade scenarios; source-qualified charging semantics; cross-domain learning; human advice; testing, migration and rollback.

**Core decision:** extend the existing immutable HouseholdSnapshot and its evidence machinery; one HouseholdState exposes coordinated products without collapsing distinct observations, forecasts, actions or permissions into one mutable dictionary.

**Organization:** 23 implementation tasks (S00–S22), 34 acceptance requirements (Q01–Q34), six learning hypotheses (H01–H06) and eight staged gates (G0–G7). All future implementation checkboxes are intentionally unchecked.

## Reading order

1. Architecture and design.
2. State and module contracts.
3. Cross-domain learning program.
4. Implementation sequence.
5. Acceptance and release gates.
6. Operational rollout and rollback.
7. Source review and references.
8. Coding-agent handoff.
9. Planning-package review.



---

# Part 1: Architecture and design

# Shared household state, forecasting, and learning — design

**Revision:** 4 · **Date:** October 26, 2026 · **Status:** Implementation specification; no implementation or deployment performed by this planning package.

**Project:** `santyr/earthship-ui`, with engineering meaning retained in `santyr/Solar_PV`.

**Source reviewed:** `5c41b407bcb1e15fc337fca2a19db21c90bcd22c`. The implementer must reconcile this with the local working tree and installed releases before editing. A source file, a selected model, an installed release, and physically commissioned equipment are four different things.

**Companions:** [Implementation plan](docs/superpowers/plans/2026-10-26-shared-household-state.md), [contracts](docs/architecture/household-state-contracts.md), [learning](docs/architecture/cross-domain-learning.md), [acceptance](docs/verification/shared-state-acceptance.md), [rollout](docs/operations/shared-state-rollout.md), [source review](docs/audits/2026-10-26-shared-state-source-review.md).

## 1. Purpose

Give the Earthship one coherent, time-aware account of its conditions, configuration, behavior, predictions, actions, and outcomes. Specialist modules read the parts they need and contribute versioned results through declared interfaces. Residents receive consistent energy, thermal, ventilation, and shade advice. Learning can use relationships across those domains without confusing a recommendation with an action, an estimate with a measurement, or a correlation with an action's causal effect.

The central principle is:

> For an identified state, scenario, physical quantity, entity, and time interval, there is one selected operational interpretation. Every consumer can explain where that interpretation came from and what remains unknown.

This is a logical shared-state architecture, not one mutable global dictionary, one giant neural network, or a requirement to put all history into every response. It extends the existing immutable `HouseholdSnapshot`, evidence, capability, source archive, and household-cycle infrastructure. It must not introduce a competing snapshot authority beside them.

## 2. Decisions and scope

The owner has selected a shared system-state architecture and requested this complete plan. The proposed engineering details below implement that direction; operational reserve margins, comfort limits, model promotions, and production changes still need the indicated review gates.

**Included:** shared observations and estimated state; multi-entity identity; source/availability clocks; charger-phase context; append-only action/outcome evidence; common model features; one centrally selected forecast graph; weather/PV/load/storage/thermal products; linked energy, ventilation, and shade scenarios; human-readable coordinated advice; cross-domain experiments; chronological evaluation; UI and OpenHAB read projections; migration, monitoring, and rollback.

**Not included:** replacement of OpenHAB, BMS, or inverter protection; new automatic shade/vent/load control permissions; hardware purchases; commissioning radios or motors by software assertion; autonomous exploration of household equipment; freezer-off rules; a new cloud service, broker, feature-store platform, or permanent competing forecast scheduler. Water and additional sensors are extensible state domains, not a commitment to build new water/greenhouse/property predictors in this release.

The target spans all current operational forecasting and advice surfaces. Different model internals and intentionally independent diagnostic/replay calculations remain legitimate. The prohibited duplication is separate operational selection, inconsistent numerical assumptions for the same product, and unnecessary repeated computation of identical inputs.

## 3. Context that must survive the refactor

Four Discover AES 48-48-5120 modules provide 20.48 kWh nominal storage; the PV array is 4.2 kW. Read these from versioned configuration, not duplicated UI constants. Solar_PV's current engineering document identifies the inverter as XW Pro 6848; older conversation notes used XW+. Verify the installed model before firmware-dependent work rather than importing the older label. [R07]

The owner reports inverter load cutoff at **10% SoC**. Preserve the existing fresh measured **<=12% critical UI alert**, other battery alarms, and all hardware settings. Advisory reserve margins are separate owner-approved preferences, not new damage thresholds.

The owner reports about five years without dangerously low SoC, prompt panel snow clearing, reduced pump/fan use on cloudy days, and willingness to curtail nighttime demand during extended storms. Ordinary all-days consumption is not essential load. The audit's approximately 5.72 kWh/day overall and 5.09 kWh/day cloudy-day values are context, not immutable operational parameters. Additional savings must not count already-avoided loads twice. Nonzero cloudy-day PV is the normal case; zero PV is a separately named stress scenario.

`ChargerStatus` already exists in OpenHAB. The owner observed 100% reported SoC while it indicated absorption. Preserve SoC, charge phase, net power direction, and charge completion as distinct information. Do not infer extra usable capacity, a battery fault, automatic surplus, or finished charging from that observation.

The README describes 26 shade slots in preview until mapped and commissioned. Software tests do not establish motor feedback, position accuracy, installation, or safe movement. Unknown vent/window and shade positions remain unknown. [R05]

## 4. Architecture: one logical state, explicit layers

The proposed public logical object is `HouseholdState`, schema `earthship-household-state/v1`. It contains or references the following independently identified layers:

1. **Current snapshot:** the selected observations, configuration epochs, operating context, supported estimated state, and capability status as of a particular time.
2. **Forecast bundle:** outputs from specialist models bound to a frozen input snapshot, selected weather, model versions, and scenario assumptions.
3. **Advisory report:** compatible human suggestions and reasons derived from the forecast products and an approved policy.
4. **History references:** event watermarks, action/outcome episode references, model-performance summaries, and availability information, not the full raw archive.
5. **Applicability:** whether an older forecast/advisory still applies to the newer current snapshot, with reasons for any withdrawal.

The input `HouseholdSnapshot` remains the base unit. Advance its current schema through a versioned migration; the source already restores versions 1 through 6. Proposed next version is 7 only after confirming no newer local schema uses it. Old schema validators and retained originals continue to replay unchanged. The `HouseholdState` envelope is an assembled read model, not a second collector or rival copy of physical facts.

### Identity without circular references

An observation/event has an evidence ID. A snapshot identifies the facts and configuration known at its cutoff. A forecast identifies that input snapshot and its model dependencies. An advisory identifies its forecast/scenario/policy. The public state identifies those artifacts and a current applicability evaluation. No input snapshot points to the forecast currently being computed from it, and no content hash depends on its own value.

Estimated state may use a previously retained estimator state and subsequent observations. That is an explicitly time-directed dependency, not a cycle in the same inference graph.

### Two rates, one set of meanings

Current readings and actual alarms must remain responsive independently of slow model execution. Reuse OpenHAB's existing receipt/SSE path and shared evidence definitions; do not create another poller per module. A new current snapshot can be published without rerunning weather, PV geometry, or model fitting. Forecasts retain their original input snapshot and issue time.

For example, the current snapshot may be newer than the forecast's input snapshot. The display must show the measured SoC as current, the predicted curve as issued, and any applicability warning. Do not recenter yesterday's curve on today's reading. Material state changes invalidate dependent advice under an explicit policy or trigger a bounded new forecast issue; they do not rewrite old artifacts.

## 5. Observation and entity ownership

Use semantic field keys `(domain, entity_id, property, physical_scope)` rather than making one unqualified global `temperature` or `shade_position`. The source evidence base currently has a small role vocabulary and numeric observations; extend by versioned typed contracts for numeric, Boolean, and enumerated states rather than weakening the original validator. [R01–R03]

The entity registry maps stable household identities to OpenHAB Items/channels and to zones, orientation, sensor location, meter boundary, and hardware epochs. Distinguish a shade, the window it covers, a room, an air sensor, and a wall-mass proxy. A replaced or moved sensor creates a new mapping/hardware epoch. Register uninstalled entities as uncommissioned without fabricated readings.

Each semantic field has one declared operational source-selection rule. Alternative sensors are separate observations or explicit comparators; selection records why one is used. Never silently average sources with different physical meanings. A local lux-derived radiation proxy is not certified irradiance, and temperature near a wall is not a direct measurement of all stored building heat.

Missing, stale, conflicting, unconfigured, and unsupported values are distinguishable. Missing does not mean zero, off, closed, or harmless. Fresh unchanged device observations can renew a source's observation time; a browser reread, optimistic autoupdate, or restored persisted value cannot establish fresh physical confirmation. [E01]

## 6. Shared forecast computation

Reuse retained WeatherNext originals, local correction components, native Astro/terrain geometry, PV kernels, household demand, storage integration, and thermal components. Central selection chooses each operational source/model once per semantic product and interval. Training and source acquisition retain their existing schedules and owners; they produce inputs, not independently competing operational forecasts.

The logical computation is:

- Selected weather and geometry produce appropriate irradiance and outdoor-forcing products.
- Irradiance and array configuration produce array PV potential.
- Household behavior and device assumptions produce AC demand; supported thermal effects remain separately represented.
- PV, electrical demand, converter assumptions, battery state, and charging context produce storage/capture trajectories.
- Building observations, physical configuration, weather, solar admission, ventilation and action schedules produce thermal trajectories.
- Shared scenario outputs produce derived summaries and coordinated advice.

A module advertises required/optional input keys, its outputs, native grid, model identity, numerical dependencies, evidence requirements, supported horizons, and resource budget. Missing thermal inputs should not suppress valid PV. Missing SoC blocks a new storage forecast, not weather or actual alarms. Unknown charger phase limits charge-completion/surplus claims without fabricating zero capacity.

Production inference runs once per unique numerical dependency key. Keys include actual inputs, interval, scenario, model/runtime/configuration, and relevant initial state—not a new wrapper timestamp. Explicit independent replay remains separate and auditable. Avoid holding locks across upstream network acquisition or expensive training; acquire a stable input cutoff first and commit through one publication owner.

### Coherent scenarios, not independently summed effects

Each scenario specifies a time-bounded set of assumptions and actions. A fan schedule is shared by the electrical and thermal models; a shade schedule is shared by solar-admission and thermal models, with measured motor energy included only when supported. Building shades do not alter array PV unless a verified physical relationship exists.

Candidate actions cannot be evaluated by adding independently calculated benefits when their effects interact. Evaluate a joint scenario or disclose that joint effects are unqualified. Start with at most eight named scenarios per decision, including the unchanged baseline, to respect existing bounded planning patterns. More is a separately reviewed resource-policy change.

For feedback between thermal demand and fan operation, initially use an explicit prescribed action schedule. Any later closed-loop simulated policy must be a deterministic time-stepped state transition with convergence/termination and energy tests—not recursive calls that let thermal and energy models endlessly revise each other.

## 7. Time and horizon policy

All original timestamps carry offsets; store arithmetic in UTC and present local calendar periods in America/Denver. Distinguish point temperatures from interval power, energy, radiation, and rain. Preserve native grids and declare resampling; same timestamps do not make different physical targets interchangeable.

The current 24-hour storage capability is the starting point. The longer weather outlook does not qualify longer storage or thermal forecasts. A later task supports 72-hour storage and applicable thermal scenarios only when complete source coverage and model tests exist; 120 hours is optional and withheld until qualified.

Newer short weather runs and older extended runs can coexist under one centrally selected composite with segment lineage. A 24-hour consumer receives a slice of that selection, not an opportunity to reselect the weather. Do not splice unrelated ensemble members and call the result a probability of a multiday storm.

Daily PV must aggregate the selected interval product over the same interval and physical domain. Full calendar day, remaining day, rolling 24 hours, and observed-to-date plus forecast remainder are distinct products. Preserve original publications for scoring even if new summary semantics differ.

## 8. Charging state and energy-accounting refinements

Trace the live `ChargerStatus` source before interpreting it: actual controller/inverter/aggregate, enumeration, transform, native observation timestamps, persistence, and mapping epoch. Preserve raw values privately and normalize only documented meanings. Active MPPT status must not be replaced by an idle inverter's status.

Expose reported SoC, signed battery power/direction, current phase, first-reported-100% milestone, absorption transitions, and supported completion separately. A phase alone cannot establish net charging. Low current due to clouds cannot establish completion. Float is not the only possible endpoint and is not a capacity test.

Continue terminal charge/discharge integration while SoC is pinned at 100%. Keep terminal accepted energy, recoverable storage, controller output, and household AC in distinct domains. Review all >=99/100 gates, time-to-full sentinels, full-to-full metrics, PV curtailment labels, and learning samples. Retain the nominal model as a baseline; a phase-aware acceptance/initial-state model is an evidence-gated candidate, not permission to add post-100% energy on top of nominal capacity.

Do not add an aggregate 35 W audit residual on top of equivalent inverter losses already modeled. The repository's fixed-efficiency baseline and audit's empirical model are different accounting hypotheses, to be compared rather than silently combined. Unknown completion ETA is null, not zero. Do not globally withhold all useful deficit advice while waiting to identify charging taper.

## 9. History, actions, and learning

Retain the sequence `state and prediction → recommendation → actual behavior/action → observed outcome`. Link these through identities, original times, configuration/model versions, and coverage. Use the existing immutable archives and PostgreSQL telemetry, with a local rebuildable index where needed; do not duplicate the full raw time-series database.

The action journal is append-only. Recommendation, view acknowledgement, request, transport acceptance, physical feedback, operator report, failure, and cancellation are separate events. Unknown physical outcomes stay unknown. Old reports entered later retain both claimed event time and actual entry time. Preserve manual behavior as well as existing owner-rule actions so the model does not mistake a recommendation's effects for spontaneous physical change.

A shared feature registry defines model inputs once, with units, dependencies, time windows, missingness, allowed uses, source epochs, and implementation version. Training and inference use the same transformations and frozen model preprocessing. History reconstruction checks both event time and when information actually became available. Reconstructed datasets and genuine as-issued operational datasets remain distinct. [E02–E04]

Cross-domain learning is required as a bounded experimental program, not a promise that every correlation improves forecasting. Test a small declared hypothesis set, keep whole episodes/days together, remove overlapping label windows between training and test, fit preprocessing only on training data, and compare with existing models on matched later outcomes. Report unfavorable slices, coverage, independent-episode counts, and unavailable labels. [E03–E05]

Separate predictive qualification from action-effect qualification. Shade closure may correlate with heat because heat prompted the action. An improved forecast using current shade position does not establish the benefit of commanding a future position. Counterfactual action recommendations need applicable physical evidence, overlap and confounder analysis, or explicitly owner-approved safe experiments. No automatic equipment experiments are authorized. [E05]

## 10. Coordinated human advice

A single advisory coordinator consumes identified scenario outputs and owner constraints. Specialist modules may propose domain interpretations, but they do not publish contradictory independent operating instructions. Reuse existing capability and planning checks while keeping this advisory path separate from executable intents. The current planner is explicitly bounded and has no transport authority. [R04]

Hard constraints and owner vetoes precede optimization. Preserve essential water, required ventilation, refrigeration, freeze protection, battery/network controls, manual overrides, and device safety constraints. Wind/rain/air-quality/security evidence requirements depend on the proposed ventilation action; do not claim available sensors or invent permissive defaults.

Prefer a small transparent set of trade-offs over one opaque score. Evaluate electrical reserve and thermal comfort using the same scenario. If neither candidate dominates, explain the trade-off or abstain. An unset owner preference produces pending-policy advice, not a made-up optimal schedule.

Required cases include: retain winter heat while preserving battery reserve; avoid overheating with passive shade/vent options where qualified; do not recommend powered ventilation and simultaneously assume its load was removed; distinguish light/privacy preferences from thermal objectives; and respect current manual override and commissioning state. Indoor roller shade position and external seasonal shading are different entities.

Energy indication keeps measured percentage and gauge geometry separate from forecast outlook. Use green/on track, amber/plan ahead, orange/conserve, red/cutoff risk, and gray/unavailable with text and icons. Actual <=12% and BMS alarms take precedence. Evaluate the full trajectory minimum and first crossing of 10%, not only its final value. Escalation and expiry are immediate; advisory de-escalation requires two distinct valid issues and ten minutes of improvement unless correcting a factual error. Absorption alone is neither warning nor reassurance.

The UI must explain the forecast horizon, current assumptions, charger phase/completion, minimum SoC and time, important thermal trade-offs, and supported incremental savings. Advice cannot imply that a what-if selection has happened. Mark early numerical effects as conditional; unquantified advice stays qualitative. No language model invents numbers, safety conclusions, or control permissions.

## 11. Access, authority, and physical safety

Expose one operational `GET /api/household-state`, backed by a committed bounded artifact. Backend consumers use the same validated library/object rather than calling the browser server. `/api/forecast`, if already implemented locally, becomes an identified projection of the same state; do not create it solely to preserve an earlier unimplemented plan. One shared frontend state store and pure selectors replace independent operational forecast polling.

Existing real-time telemetry and actual control owners remain independent for responsiveness and protection, using shared semantic/evidence definitions. A displayed model result never becomes physical authorization. This project does not enable new automatic shade movement, vent actuation, or load switching. Existing commissioned manual controls retain their current confirmation and owner checks, including the documented hold interaction where applicable.

No new arbitrary POST endpoint, item command, device URL, credential, or executable model instruction is exposed in the shared-state object. Necessary human action annotations initially use the existing approved evidence mechanism or a bounded local append-only import; they are not equipment requests. Do not expose precise site coordinates, occupant identities, or detailed activity history in public summaries.

A future freezer-control project requires temperature/thermal evidence, compressor-safe switching, independent restoration, hard off-time limits, and measured rebound energy. It is not an energy-advisory implementation shortcut.

## 12. Migration and definition of success

Deliver useful, reversible slices rather than an all-at-once rewrite. Establish source ownership and temporal contracts, then capture shared state and action history, then unify existing forecast products without changing selected numerics. Move consumers and retire redundant operational writers. Only then promote independently evaluated behavior, charging, thermal/action, or multiday changes.

Success requires reproducible state-to-prediction-to-outcome lineage, one selected forecast per semantic key, reconciled daily/interval products, one numerical evaluation per identical production key, consistent Home/Energy/Weather/Earthship/Shades advice, and truthful partial unavailability. Shared data must demonstrably support cross-domain experiments. Keeping an existing model after a documented failed experiment is a valid result; claiming improved learning without out-of-sample evidence is not.

Physical/model qualification is separate from implementation completeness. End the project with a clear status for each capability: implemented, deployed, physically commissioned, statistically qualified, or awaiting evidence. No artificial completion claim is required for an uninstalled sensor, unknown effect, or unobserved winter extreme.



---

# Part 2: State and module contracts

# Household state and module contracts

Revision 4 design decisions. Proposed identifiers and signatures are implementation contracts, not installed code. Equivalent existing owners must be extended rather than duplicated. Refer to the [design](docs/superpowers/specs/2026-10-26-shared-household-state-design.md) for context and the [source review](docs/audits/2026-10-26-shared-state-source-review.md) for evidence.

## 1. Artifact hierarchy and common identity

| Artifact | Identity and purpose | Mutability |
|---|---|---|
| Source evidence | Native receipt ID/digest, source epoch, effective mapping | Original retained; no in-place correction |
| Observation/action fact | `fact_id` / `event_id`; typed interpretation plus original receipt | Append-only; corrections link `supersedes_id` |
| `HouseholdSnapshot` | `snapshot_id`; bounded input facts and context at a cutoff | Immutable |
| `FeatureSet` | `feature_set_id`; selected transformations of the snapshot and bounded history | Immutable |
| `Scenario` | `scenario_id`; assumptions and time-windowed interventions | Immutable; UI selection never edits it |
| `ForecastBundle` | `bundle_id`; source-selected products from one frozen scenario context | Immutable |
| `AdvisoryReport` | `advisory_id`; forecast-bound compatible suggestions | Immutable; acknowledgement separate |
| `HouseholdState` | `state_id`; current snapshot, identified products, applicability | Immutable release; atomically advanced pointer |
| `OutcomeEpisode` | `episode_id`; matured observations linked to original prediction/action | Append-only revisions, explicit censorship/gaps |
| `ModelArtifact` | `model_id`; target, features, trained parameters and evidence | Immutable; separate selection registry |

Use the existing canonical serialization/hash primitives. Exclude each artifact's own ID from its digest. Hashes establish identity/integrity, not source trust or user authorization. Validate provenance and authority separately. Record a schema version, producer code revision and configuration epoch. Changed meaning requires a new schema/model identity; a changed value requires a new artifact.

## 2. Public HouseholdState envelope

Primary route: `GET /api/household-state`. Content limit: **512 KiB uncompressed**, checked before publication and parsing. Unknown fields fail the version's closed schema. No compression or nesting trick bypasses the bound. Large raw history, model weights and ensembles remain private; bounded references and explicit omitted-section status replace silent truncation.

```text
HouseholdState
  schema = earthship-household-state/v1
  state_id, previous_state_id, generation_sequence
  published_at, assembled_at, producer_revision
  snapshot                         # current validated HouseholdSnapshot
  forecast                         # ForecastBundle or null + availability reason
  advisories                       # AdvisoryReport or null + reason
  applicability                    # current snapshot vs issued products, per consumer
  history                          # bounded event/outcome watermarks and counts
  learning_status                  # selected models, qualification, last evaluation
  component_status                 # independent field/product availability
  model_actuation_authority = none
  automatic_actuation = false
```

`forecast.input_snapshot_id` may differ from `snapshot.snapshot_id`. This is permitted only with retained original inputs, original forecast clocks, and an explicit applicability result; it must not silently reinitialize the forecast. Actual warnings use fresh actual evidence. Selection uses one bundle/scenario across screens; callers cannot independently choose raw versus calibrated variants.

A corrupt root digest rejects the envelope. A valid unavailable thermal subsection does not invalidate valid weather/PV. A lost public endpoint leaves local hardware protection and live OpenHAB controls functioning under existing owners. Browser expiry is computed from retained clocks even when polling stops.

Proposed Python interfaces in `household/state_contracts.py` and `household/state_publication.py`:

```python
validate_household_state(value: dict, *, now) -> dict
assemble_household_state(*, snapshot, forecast, advisories, history,
                         applicability, previous_state, now) -> dict
publish_household_state(state: dict, *, store, expected_current_id, guard) -> dict
```

Validation returns a detached validated representation; derived present availability does not rewrite the original artifact. Publication retains complete immutable objects, atomically swaps a single pointer under the existing owner lock, checks expected predecessor/generation, and prevents late old jobs replacing newer releases.

## 3. Observation field and semantic registry

The field key is `domain/entity_id/property/physical_scope`; e.g. `energy/battery_bank/reported_soc/bms_aggregate`, `thermal/hallway/air_temperature/sensor_location`, or `shades/kitchen_01/position_open_pct/motor_feedback`. Example names are semantic IDs, not guessed OpenHAB Items.

Each registry entry declares accepted type, canonical internal unit, source binding, transform version, range, meaning, temporal semantics, required freshness, allowed carry-forward, entity/zone/hardware/configuration epochs, and ownership. Existing kernels keep their current units through explicit boundary adapters; do not change degrees F to C throughout the codebase during architectural parity work.

```text
ObservationField
  key, kind                     # measurement | operator_report | derived_estimate
  value, unit, temporal_kind     # point | interval_mean | interval_total | enum_state
  interval_start, interval_end   # null for point/state
  observed_at, received_at, available_at, valid_until
  last_changed_at               # different from last fresh acquisition
  source_ref, source_epoch, hardware_epoch, mapping_epoch
  producer_id, dependencies[]
  status, reason, uncertainty
```

Finite numbers only; null requires a reason. Booleans are not numeric 0/1 by coercion. Positions use a declared 0=closed/100=open convention after validating the native device mapping. Commands and optimistic predicted states cannot populate confirmed position. Multiple sensor facts can coexist, but the selected semantic observation has one owner and explicit selection evidence.

`derived_estimate` records its estimator version and source dependencies. A measured wall temperature and estimated thermal reservoir are different fields. A measurement's old value can remain in historical context while the current usable value becomes unavailable; it cannot be quietly carried forward indefinitely.

Proposed extension points:

```python
normalize_observation(raw_receipt, *, field_spec, available_at) -> dict
build_household_snapshot(*, observations, estimates, entity_registry,
                         operating_context, as_of, known_at, temporal_policy) -> HouseholdSnapshot
```

Reuse `household/snapshot.py`, evidence adapters and version dispatch. Keep legacy construction/replay separate. New registry implementation, if needed, belongs in `household/state_fields.py` rather than globally changing the historical `ROLES` mapping.

## 4. Time and historical visibility

`observed_at` is physical event time; `available_at` is when the running system could actually use that version; `received_at` describes transport. `as_of` is the modeled state time; `known_at` is the historical information cutoff. A fact is eligible only if both its event/interval and availability satisfy the feature policy and cutoff. Do not backdate new transformations or manually reconstructed device actions.

For current inference the snapshot normally uses `as_of=known_at=issue cutoff`, with bounded source skew by required feature group. Device observations need not be simultaneous; preserve their ages and reject combinations outside that group's allowed skew. Do not enforce one global skew across unrelated domains.

For retrospective training, distinguish:

- **As-served:** inputs/forecasts retained when the original decision occurred.
- **As-known reconstruction:** old observations and versions genuinely available then, rebuilt with a declared transform version.
- **Retrospective physical analysis:** uses later-acquired history; useful, but not an as-issued forecast or historical operational score.

Late corrections append new versions. A reconstruction at an earlier `known_at` excludes them. Labels can arrive after the target; their maturity/availability governs when a training run may use them. The training cutoff includes label availability, not just feature time.

## 5. Configuration and operating context

Retain bank/module/capacity, meter topology, array/terrain, sensor position and unit epochs, zone geometry and shade/window mapping, device commissioning, owner overrides, declared cloudy-day/storm mode, and comfort/protected-load policy versions. Configuration has `effective_from`, optional `effective_until`, and `available_at`; missing start dates do not become historical guarantees.

User-declared conservation mode is an assumption/report, not proof that a device is off. No behavior inference from cloud cover alone. Configuration unavailable for a proposed future horizon makes affected products unavailable beyond the supported interval. A battery-module change invalidates storage descendants, not independent weather or indoor sensor history.

## 6. Event and action lifecycle

```text
ActionEvent
  event_id, schema, event_kind, episode_id, entity_id
  event_at, received_at, available_at, source_ref, source_sequence
  recommendation_id, request_id, owner_id, scenario_id
  requested_value, confirmed_value, evidence_class
  reason_code, supersedes_event_id, mapping_epoch
```

Kinds: `recommendation_issued`, `acknowledged`, `request_observed`, `transport_accepted`, `feedback_observed`, `operator_reported`, `failed`, `cancelled`, `expired`, `manual_change_observed`. Field applicability is closed per kind. These labels are records, not code that sends requests. `feedback_observed` requires real physical/native state evidence; an OpenHAB event alone does not prove that the device supplied it.

Use at-least-once ingestion with deterministic deduplication by original source identity/sequence, not a false exactly-once network guarantee. Repeated delivery of one receipt is one event. Distinct fresh observations of an unchanged physical state still establish new freshness and cannot all be dropped as redundant. Ambiguous correlation between a request and a later state change stays ambiguous.

The ledger stores originals or durable references plus a rebuildable local index. Reuse existing suitable event/history storage; otherwise use one app-owned SQLite index next to current private archives, not a new database server. Read production PostgreSQL telemetry through the existing read-only account. New history writes go only to the approved app-owned ledger/index, never rewriting sensor tables.

## 7. Feature and model contracts

```text
FeatureSpec
  feature_id, version, target_scope, dependencies, transform_id
  unit, window, availability_rule, epoch_policy, missingness_policy
  permitted_use                   # predictive | effect-analysis | diagnostic
  includes_estimated_or_forecast_inputs, provenance_requirements

ModelSpec
  model_id, target, entity_scope, feature_set_id, runtime_id
  training_manifest_id, training_cutoff, labels_available_through
  supported_horizons, action_scope, operating_regimes
  required_fields, optional_fields, uncertainty_method
  qualification, selected_for, expires_at, fallback_model_id
```

The same pure feature transformations are called in training and serving. Model-specific learned normalization/imputation is fitted only on training data and frozen in the model. Missing indicators cannot hide invented values. No imputed sensor state counts as physical confirmation. Estimated inputs and upstream forecast errors retain lineage; empirical uncertainty is validated end to end rather than assuming independent errors.

```python
build_features(*, snapshot, history_reader, feature_specs, origin, known_at) -> dict
build_training_dataset(*, feature_specs, episode_index, origins, cutoff, policy) -> dict
score_candidate(*, baseline, candidate, dataset_manifest, evaluation_policy) -> dict
```

No training, provider request, or ad hoc feature query belongs in a browser selector or forecast API request.

## 8. Forecast products and scenarios

Retain revision-3 `ForecastBundle` meanings as a nested artifact. Each product has `product_id`, target/entity/domain/unit, interval semantics, `origin`, `computed_at`, `available_at`, `valid_until`, `horizon_end`, parent IDs, model/feature/configuration IDs, scenario ID, quality/reason, and uncertainty qualifications.

```python
select_forecast_inputs(*, originals, model_registry, policy, as_of, requested_coverage) -> dict
evaluate_forecast_products(*, selected_inputs, initial_state, scenarios,
                           configuration, models, cache, guard) -> dict
summarize_forecast(products, *, scenario_id, start, end, timezone) -> dict
```

A `Scenario` has an original snapshot ID, central source-selection ID, named behavior assumptions, interventions with start/end/entity/value, protected-load constraints, uncertainties, and parent baseline. Interventions are hypothetical, not executable commands. Reuse unaffected products by identity. No-action, established cloudy routine, extra nighttime conservation, shade/vent alternatives, and combined alternatives are separately named and bounded. A selected operational scenario and exploratory UI scenario are distinguishable.

An energy-saving claim must give the baseline it changes and distinguish avoided energy from deferred energy. Do not deduct a fan from demand and also assume unchanged fan-assisted thermal response. No commanded shade position substitutes for an unknown starting position. No physical action effect is zero merely because its model is missing.

## 9. Advisory contract and arbitration

```python
coordinate_advice(*, snapshot, forecast_bundle, candidate_scenarios,
                  capability_registry, policy, previous_report, now) -> dict
```

Returns `advisory_id`, input IDs, effective applicability, selected scenario or abstention, non-conflicting suggestions, affected domains, expected metric changes with qualifications, constraint results, reasons, expiry, and `automatic_actuation=false`. Advice is distinct from existing typed equipment intents; no new allowed action types are added to owner dispatch.

Reasons use stable codes and template inputs. Examples: `projected_cutoff`, `reserve_narrow`, `charge_absorption_active`, `charge_completion_unknown`, `existing_cloudy_reduction_counted`, `joint_effect_unqualified`, `shade_uncommissioned`, `opening_state_unknown`, `manual_override_active`, `forecast_expired`, `model_out_of_support`.

Safe no-action/abstention is a first-class outcome. Hard constraints are never traded for utility points. Owner policy defines applicable comfort/reserve/preferences; unset values withhold that class of operational recommendation. Thresholds/dwell come from actual device requirements where relevant, not invented generic numbers.

## 10. Transport and consumer contract

One primary operational fetch/store; screen selectors only validate, slice, aggregate already-defined summaries, and convert display units. Proposed JS:

```javascript
parseHouseholdState(raw, { nowMs })
selectHouseholdDomain(state, { domain, nowMs })
selectForecastProduct(state, { product, scenarioId, start, end, nowMs })
selectHouseholdAdvice(state, { domain, nowMs })
```

Selectors cannot invoke model code, acquire sources, choose a fallback, mutate an old forecast, or submit equipment commands. Existing live telemetry updates can be composed in the client through the same observation semantics while keeping current measurements visually separate from frozen model inputs. API responses expose no raw credentials, private filesystem paths, private coordinates, or unnecessary occupant history.

OpenHAB projection: one bounded JSON object with state/bundle/scenario IDs, original clocks/expiry and required decision values, derived from the committed release. Scalar legacy Items can remain temporary views but multi-field algorithms must not join separately updated scalars as an atomic forecast. Do not overwrite measured Items. Define a retirement gate for every compatibility surface.



---

# Part 3: Cross-domain learning program

# Cross-domain learning and qualification program

This program is part of the shared-state implementation, not an optional assertion that a common object automatically learns. The required deliverable is a reproducible experiment-and-evaluation path plus evidence-backed decisions for each hypothesis. A rejected or insufficiently supported candidate remains documented and unselected.

## 1. Questions worth testing

| ID | Hypothesis | Inputs and target | Essential guardrail |
|---|---|---|---|
| H01 | Household demand forecasts improve when ordinary, established cloudy-day, and extra-conservation behavior are distinguished. | Historical AC output; as-issued cloud/PV context; recent load; day/time; actual device/behavior evidence. Target: future AC energy by interval. | Clouds do not prove curtailment. Avoid double subtraction of pumps/fans already absent from baseline. |
| H02 | Verified vent/window and fan state improve thermal forecasts and help explain electrical demand. | Opening state/duration, indoor–outdoor temperature difference, wind, fan power, prior air/mass temperatures. Targets: air/mass trajectory and AC energy. | No installed sensor or confirmed movement is invented; heating/cooling effect and fan energy are jointly scoped. |
| H03 | Shade position, orientation and solar admission improve room thermal forecasts. | Actual positions, glazing/zone mapping, solar geometry/forcing, indoor/outdoor temperatures, external shading season. Target: later room and mass temperatures. | A command/preview is not a position; current-position prediction does not qualify future action effects. |
| H04 | Charger phase explains upper-SoC error and improves completion/capture interpretation. | ChargerStatus, SoC, signed terminal power, controller/AC output, voltage, limits where available. Targets: terminal energy, completion timing, later discharge behavior. | No energy above nominal, automatic Float reset, universal correction, or zero-duration completion. |
| H05 | Combined passive actions can reduce later powered ventilation demand while retaining comfort. | Confirmed shade/vent actions, thermal states, weather and actual fan use. Targets: temperature extremes and subsequent measured AC energy. | Distinguish prediction from causal benefit; account for human response and other simultaneous changes. |
| H06 | Availability/epoch-aware inputs reduce forecast failures and misleading confidence. | Source age, missingness, mapping epochs, weather lead, bank/sensor/model versions. Targets: error and qualified coverage. | Missingness may expose a faulty source, not a stable causal predictor. Never let it become a false confirmation. |

These are testable proposals. No improvement or newly discovered correlation has been measured by writing this plan. Other hypotheses require a registered target and evaluation design rather than an unrestricted correlation scan.

## 2. Data products

**Feature manifest.** Enumerate each named input, transformation, dependency, window, unit, knowledge cutoff, epoch handling, missingness, and allowed target. Features are composed through shared functions; model-specific scaling is fitted on training only. Preserve raw physical quantities and provenance alongside selected values.

**Episode manifest.** Define a complete charge cycle, storm/depletion/recovery event, ventilation interval, shade-change episode, or completed local demand day. Record start/end, observation coverage, physical-state confidence, concurrent interventions, original forecast IDs, policy/behavior, and censoring. Do not count five-minute overlapping forecasts as independent storms.

**Target manifest.** Specify the measured outcome and its physical boundary. Future reported BMS SoC, nominal stored energy, terminal kWh and useful AC delivered are different targets. A thermal-mass proxy is not whole-house thermal energy. Do not train capacity against saturated SoC deltas or potential PV against acceptance-limited production without explicit censoring assumptions.

**Dataset manifest.** Content-derived ID, source/episode IDs, origin times, feature version, target availability, training cutoff, fold membership, exclusion reasons, transforms, model/runtime, and retrospective/as-served classification. Preserve enough originals to replay even if a mutable source database is later pruned. Retention of referenced evidence follows the longest dependent model/replay requirement, with disk budgets checked before accepting more artifacts.

## 3. Historical joins and availability

A training feature at origin `t` may use only information whose source event/interval and availability satisfy the policy at `t`. A revised weather source retrieved later is excluded from an as-served row even if its meteorological initialization predates `t`. A manual report entered after the event is not silently known before entry. Unknown original availability is labeled unsupported for operational replay, not guessed from the observation timestamp.

Training labels must have completed and become available before that training run's cutoff. An evaluation target can mature later, but it must not leak into model selection, feature design or preprocessing for the fold being scored. Store the exact serving feature vector where practical and compare it with offline reconstruction. [E02–E04]

History imported from the AGM period can help selected weather/thermal tasks within compatible sensor epochs; it cannot calibrate the lithium bank's usable capacity. Configuration changes split or explicitly transform cohorts. Do not merge different sensor placements, motor mappings or bank sizes merely to increase sample count.

## 4. Evaluation design

Use rolling chronological train/development/test blocks and hold out whole episodes. Purge training examples whose target windows overlap the held-out block. A gap/embargo must cover each target horizon and episode dependence as defined in the evaluation policy; a generic row-count split is insufficient when observations are irregular or grouped. TimeSeriesSplit documents temporal ordering and gaps, but this project also needs episode and availability constraints. [E03]

The baseline is the actual selected model at the relevant historical cutoff, or a transparently reconstructed baseline with original availability limitations. Compare candidate and baseline on exactly the same eligible targets. Report any difference in coverage alongside accuracy; a model must not look better by dropping difficult storms or high-SoC plateaus.

Report these primary metrics:

| Domain | Metrics | Required slices |
|---|---|---|
| Demand | Interval/daily MAE, signed bias, high-demand error, coverage | Day/night, normal/cloudy/conserved, weekday/season, known/unknown behavior |
| PV | Interval-energy error, bias, lead-time degradation, proxy censoring | Native/raw component support, sun angle, cloud, clipping/acceptance status, season |
| Storage | Minimum-SoC error, early-depletion miss, first-cutoff time error, false warnings | Initial SoC, charge phase, partial recharge, storm episode, bank epoch |
| Thermal | Air/mass-proxy error, peak/low timing, comfort violations | Zone, season, shade/vent regime, measured vs unknown actions, source health |
| Advice | Actionable lead time, nuisance frequency, conflicting advice, achievable incremental budget | Policy, behavior, scenario support, commissioning/manual override |

The energy safety-tail metric includes how often the forecast overstates the actual minimum reserve, not just symmetric average error. When actual low-SoC cases are absent, report that limitation. Synthetic cutoff tests establish software behavior, not real-world predictive accuracy or annual cutoff probability.

Use block/episode resampling only with enough independent episodes, and disclose the count. Marginal confidence intervals are not a calibrated joint probability over a storm trajectory. Report sensitivities as sensitivities until empirical calibration supports probabilistic wording.

## 5. Feature ablation and model complexity

For each hypothesis run baseline, baseline plus the proposed feature group, and a meaningful ablation. Separate physical-model changes from residual/error correction. Start with transparent regime conditioning, bounded physical parameters, or simple regularized corrections appropriate to existing code. Do not introduce a large new model framework simply because shared state is available.

Record all attempted variants and the model chosen before the final test. A candidate designed after inspecting a test set has consumed that set for development; reserve a later independent block or prospective shadow period. If a feature provides little value or unstable behavior, keep it in diagnostic state if useful but exclude it from the predictive model. [E05]

Estimate compute and maintenance cost with the same resource limits as serving. Retain current cadence unless a separate comparison supports a change. More frequent retraining is not automatically better; the repository already documents instances where existing models beat attempted refinements. [R08]

## 6. Prediction versus action effects

Qualification axes are separate: source validity, predictive skill, effect applicability, physical calibration, and control authority. None implies another.

Shade state can improve prediction without proving that a future closure would produce the predicted temperature difference. Model the reasons an action occurred, preceding temperatures, sun/wind, time of day, human preference, other actions, and operational constraints where evidence exists. Lack of comparable situations or an unknown physical state blocks a causal recommendation, not necessarily descriptive analysis.

Do not estimate benefits by comparing all closed-shade hours with all open-shade hours. Do not treat an inferred historical action label as independent confirmation. An experiment intended to manipulate real shades/vents/fans needs a separate owner-approved protocol and equipment qualification; this plan runs only offline/shadow experiments on retained or naturally observed behavior.

When a resident responds to an energy warning, log the changed behavior and score the unchanged original forecast under its original assumptions. A later realized outcome is not proof of what would have happened without conservation. Keep actual-load-conditioned diagnostic replay separately labeled and do not overwrite the original operational error. [E05]

## 7. Model promotion contract

Every candidate gets an evaluation policy fixed before its final comparison: target, permitted inputs/regimes, minimum independent support, practical improvement requirement, non-regression limits for relevant tails, coverage floor, resource envelope, and reviewers. These values belong in an explicit versioned policy derived from baseline variability and owner priorities. Initially unset promotion policy means `promotion_allowed=false`; it does not trigger arbitrary defaults or block state/history implementation.

A promotion request includes training/dataset/feature/model identities, later evaluation results, negative slices, censored cases, action-effect limits, implementation tests, resource results and rollback model. Promotion is per product and regime. A predictive improvement does not enable shade/vent control or promote an unrelated domain.

Lifecycle: `candidate → offline_assessed → shadow → advisory_selected`, with `rejected`, `insufficient_evidence`, `expired`, or `withdrawn` available at each stage. No automatic transition to physical actuation exists. With insufficient hardware/action history, the required result is a working evaluator and explicit missing-evidence report, not fabricated effect coefficients or an open-ended promise of improvement.

## 8. Required reports

Produce `reports/shared-state-learning/REPORT.md`, `hypotheses.json`, `dataset-manifests/`, `fold-results.json`, `feature-ablation.json`, `qualification-decisions.json`, and bounded diagnostic charts/data as appropriate. Keep sensitive raw behavior/history private and out of Git. Each hypothesis gets one of selected, rejected, or insufficient support with an explanation and exact reproducibility references.

The report must answer: What new information was made available across domains? Did it improve a later prediction? Was the improvement robust to episode/season/phase slicing? Is it predictive only or applicable to an action choice? What remains unsupported? What changed in production, if anything, under separate approval?



---

# Part 4: Implementation sequence

# Shared Household State, Forecasting, and Learning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` or `superpowers:subagent-driven-development` when subsequently authorized to implement. Execute task-by-task with failing tests, minimal changes, targeted verification, and isolated commits. Checkboxes below describe future work, not completed implementation.

**Goal:** Give the Earthship one source-qualified household state that supports consistent forecasts, coordinated energy/thermal/ventilation/shade advice, and measurable cross-domain learning without weakening equipment protection or creating competing producers.

**Architecture:** Extend `HouseholdSnapshot` and the existing source/evidence/cycle machinery; publish an immutable `HouseholdState` containing identified current state, a central `ForecastBundle`, compatible advice, and history/learning references. Specialist models and existing device owners remain modular. Shared features, action episodes and chronological outcome evaluation connect learning across domains; UI/OpenHAB/API consumers use projections rather than reselecting or recomputing forecasts.

**Tech Stack:** Existing Python analytical scripts, OpenHAB local interfaces and evidence, PostgreSQL read-only telemetry, app-owned archives/indexes, Svelte/Vite/ECharts, Vitest and Playwright. No new cloud inference, broker, feature-store platform, or independently scheduled forecast service is required.

**Spec:** [Shared-state design](docs/superpowers/specs/2026-10-26-shared-household-state-design.md). Required companion contracts: [state/module contracts](docs/architecture/household-state-contracts.md), [learning](docs/architecture/cross-domain-learning.md), [acceptance](docs/verification/shared-state-acceptance.md), [rollout](docs/operations/shared-state-rollout.md).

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



---

# Part 5: Acceptance and release gates

# Acceptance, failure tests, and evidence gates

This matrix makes the design testable. Tests named here are future requirements; creating this document does not demonstrate passing application tests. Map every requirement to a task and to retained execution evidence in `REQUIREMENTS_STATUS.json`.

## 1. Non-negotiable invariants

| ID | Requirement and expected result | Tasks |
|---|---|---|
| Q01 | Existing immutable snapshot/evidence ownership is extended; no competing physical-state collector. | S00–S02, S21 |
| Q02 | Entity, physical scope, units, source and mapping epochs remain explicit. Unknown is never off/closed/zero by default. | S01–S03 |
| Q03 | Observed, operator-reported, estimated, predicted, proposed, requested and confirmed information remain different classes. | S01–S03, S10, S17 |
| Q04 | Historical feature visibility honors both event and availability clocks; corrections do not rewrite old knowledge. | S03, S10–S11 |
| Q05 | Current telemetry and actual alarms continue without the forecast/state publisher. | S05, S09, S20–S22 |
| Q06 | A forecast retains its input snapshot and does not silently rebase on newer measurements. | S05, S08–S09 |
| Q07 | Each selected semantic forecast key has one operational source/model/scenario policy. | S06–S09, S21 |
| Q08 | Equal numerical dependencies are computed once in production; independent replay remains explicit and intact. | S07–S08, S20–S21 |
| Q09 | Daily/hourly/remaining-day summaries reconcile over the same interval and energy domain, including DST. | S07, S18 |
| Q10 | One publication owner commits atomically; older jobs cannot replace newer releases. | S05, S08, S21–S22 |
| Q11 | Normal component failure stays local; corrupt root integrity fails closed. | S05, S08–S09 |
| Q12 | Fresh wrappers, UI reads and repeated message delivery do not renew old evidence or expired forecasts. | S01–S03, S05–S09 |
| Q13 | 100%/absorption does not imply fault, completion, extra capacity, zero ETA or guaranteed surplus. | S04, S14, S16–S18 |
| Q14 | Post-100% terminal energy is retained continuously, without claiming all of it is recoverable storage. | S04, S14 |
| Q15 | Cutoff is 10% operationally; <=12% actual UI alarm and BMS/owner protections are preserved. | S00, S04, S16, S22 |
| Q16 | Full trajectory minima/crossings precede any reassuring later recovery; modeled unmet demand is explicit after cutoff. | S07, S16, S18 |
| Q17 | Existing cloudy-day reductions and additional savings are not counted twice; protected loads remain protected. | S12, S15–S17 |
| Q18 | Each coupled scenario uses one action schedule across affected thermal and electrical products. | S13, S15–S16 |
| Q19 | Missing action effects are not zero; incompatible suggestions are resolved or withheld. | S13, S15–S17 |
| Q20 | Training/serving transforms match; training-only fitted preprocessing is frozen; future labels cannot leak. | S10–S11 |
| Q21 | Evaluation groups episodes and purges overlapping targets; matched coverage and negative slices are reported. | S11–S14, S20 |
| Q22 | Predictive skill, action-effect qualification, commissioning and actuator authority remain separate. | S11–S17, S22 |
| Q23 | Manual behavior and response to advice are retained without claiming counterfactual success. | S03, S10–S13, S20 |
| Q24 | Shade previews/commands/autoupdates never become physical positions or confirmed training labels. | S02–S03, S13, S17 |
| Q25 | Weather horizon alone never authorizes longer storage/thermal reassurance; supported horizons are per product. | S06–S08, S18 |
| Q26 | UI/API/compatibility projections cannot acquire weather, fit models, run inference or send new device commands. | S09, S17, S19, S21 |
| Q27 | Same state/bundle/scenario/parent IDs appear across operational consumers; selected daily PV matches interval PV. | S07–S09, S17, S19 |
| Q28 | No new permanent forecast service, provider downloads, uncontrolled queue, or unbounded archive duplication. | S00, S03, S08, S20–S22 |
| Q29 | Existing operational behavior first passes parity; model refinements and deployment have separate gates. | S00, S06–S14, S22 |
| Q30 | One-owner rollback preserves original clocks, live protection and historical replay. | S05, S21–S22 |
| Q31 | No freezer-off feature, hardware-setting change or automatic shade/vent/load enablement is introduced. | All tasks |
| Q32 | Public content is bounded, privacy-reduced and free of commands/credentials/private coordinates. | S01, S05, S09, S17, S19 |
| Q33 | Model promotion policy is explicit and fixed before final comparison; missing support leaves baseline selected. | S11–S14, S20, S22 |
| Q34 | Source/deployment/physical/scientific status is reported separately; absent data is not software success. | S00, S20–S22 |

## 2. End-to-end fixture stories

### A. Full display, finishing charge

Input: fresh 100% BMS observation, source-verified absorption, positive battery-terminal power, valid ordinary demand/PV products. Expected: measured 100%, absorption, net charging, no unsupported completion ETA, no fault solely because finishing continues. Forecast outlook is evaluated independently. A synthetic one-hour 500 W terminal input remains 0.5 kWh accepted terminal energy, not extra capacity. Repeat with negative battery power, missing phase, stale phase, unknown mapping and fault evidence.

### B. High SoC with an approaching deficit

Input: 85% initial SoC, a modeled trough of 9%, and later recovery to 95%. Expected: cutoff risk identifies first crossing and trough, not green based on the endpoint. Exactly 10% counts as crossing. Do not continue to portray unmet normal load as delivered energy below cutoff. Current actual <=12% warning stays authoritative even if forecast recovery is rapid.

### C. Clouds with already-reduced demand

Input: established cloudy routine excludes a discretionary fan and pump. Expected: extra-conservation scenario does not subtract either again. A windowed 0.5 kWh additional nighttime reduction is permitted only within a supported discretionary budget; protected water/ventilation/fridge demand is not silently removed. Low but nonzero PV remains part of the energy balance. Shifted use carries its later rebound.

### D. Conflicting thermal and energy suggestions

Input: one candidate would run a fan for cooling; another assumes the fan off to preserve reserve. Expected: one scenario evaluates both thermal and electrical effects, with joint advice or explicit trade-off. Independent benefits are not summed. If fan thermal response is unqualified, the claimed comfort improvement is unknown. Existing owner overrides and required-ventilation constraints cannot be optimized away.

### E. Shade state unknown or preview-only

Input: UI preview shows 30% open but actual motor mapping/feedback is absent. Expected: physical position unknown; no precise action benefit, training label, or automatic action. A request acknowledgment without feedback remains unconfirmed. Later real feedback appends evidence without claiming the earlier decision already knew it. Valid independent energy/thermal baseline products remain available within their assumptions.

### F. Updated snapshot, old forecast

Input: current SoC and action state change after a forecast issue. Expected: current values update through fresh evidence; frozen forecast values and input IDs remain intact. Advisory applicability is re-evaluated by policy and can become stale/conditional. Do not silently splice current SoC into old trajectory points. A material action change invalidates dependent suggestions without forcing an unnecessary weather fetch.

### G. Temporal leakage trap

Input: forecast origin 10:00; a 09:50 shade event reported at 11:00; weather correction available at 10:15; target label observed at 12:00. Expected: neither later input appears in the 10:00 operational feature set. The target can be evaluated later but only becomes available to a subsequent training run. An appended correction must not alter retained original fold inputs or published scores.

### H. Publication and partial failure

Input: valid new weather/PV, thermal deadline failure, a newer snapshot while an older job finishes, then a simulated crash. Expected: only dependency-affected products unavailable, no mixed parent IDs, old job cannot supersede new release, interrupted pointer update leaves a complete committed state. A fresh state wrapper never extends expired storage. Current BMS alarms and existing local control owners remain functional.

### I. Multiday coverage and calendar boundaries

Input: 72-hour weather, 24-hour load/storage, a DST transition and remaining-day totals. Expected: no 72-hour energy reassurance until load/integration support is qualified; daily sums use exact local boundaries, and interval energy is conserved. Newer near-term weather and older extended weather retain segment provenance. Missing future data is not zero PV.

### J. Advice changes actual behavior

Input: original prediction assumes ordinary load; a resident responds to advice and curtails; observed SoC ends higher. Expected: keep original error and assumption mismatch visible; record behavior evidence, evaluate a separately labeled conditioned diagnostic, and make no claim that the original battery model gained capacity or that unobserved no-curtailment success is proven.

## 3. Release gates

| Gate | Required evidence | Does not authorize |
|---|---|---|
| G0 — Scope/baseline | Local source/owner map; existing tests; approval boundaries; protected configuration recorded | Production edits or model promotion |
| G1 — Evidence/state | Contract tests, source freshness, snapshot immutability, event replay, charge semantics | New numerical accuracy claims |
| G2 — Forecast parity | Selection/lineage parity, consistent interval totals, dedup call counts, partial-failure tests | Silent model replacement |
| G3 — Read-only consumer release | UI fixture/geometry tests, one read path, no command traffic, real deployment readback after approval | Automatic equipment action |
| G4 — Learning decision | Chronological matched outcomes, ablations, support/tail/coverage/resource policy, baseline/rollback identities | Causal or control qualification by association |
| G5 — Advisory release | Approved reserve/comfort policy, valid scenario support, no conflict, clear limitations, human review | Executable shade/vent/freezer schedules |
| G6 — Multiday capability | Complete source/behavior/integration support and horizon-specific tests/outcomes | Unsupported 120-hour or annual-risk claims |
| G7 — Retirement/closure | Consumers migrated, old writers dispositioned, one-owner rollback exercised, all requirements status | Deletion of retained source/replay evidence |

Different components can be at different gates. Hardware-dependent action effects can remain unavailable while state/energy advice is deployed. A pending scientific gate is not permission to make up numeric benefits; a passing code gate is not proof of scientific skill.

## 4. Required evidence record

Each requirement/test record includes task, source revision, environment/interpreter, command, time, result, output reference, fixture provenance, known limitation and reviewer. Tests skipped for missing hardware are not marked passed; equivalent synthetic logic tests are labeled separately. Record pre-existing failures, not just totals. Report source qualification and excluded cases so success cannot be achieved by removing difficult examples.

Final review must explicitly inspect five failure classes: wrong source/time/scenario; mistaken physical-action label; optimistic charging/surplus claim; cross-domain conflicting advice; and duplicate publication/control authority. The independent reviewer should receive this matrix and the as-issued fixture pack, not only the implementer's narrative.



---

# Part 6: Operational rollout and rollback

# Shared-state rollout, ownership and rollback

This is a planned operating procedure. Installed names/paths and permitted changes come from S00. Do not run a first-install script against an already installed model service, restart OpenHAB to deploy a browser change, or treat a Git checkout update as production deployment.

## 1. Ownership model

OpenHAB remains the source integration and deterministic device-owner environment; BMS/inverter protections remain authoritative. Existing collectors acquire evidence once. The existing selected household coordination owns the current state/forecast publication. Learners create immutable candidate artifacts under their existing schedules. The advisory coordinator has no equipment transport. The UI and compatibility outputs are projections only.

`automatic_actuation=false` and `model_actuation_authority=none` describe the new model/advice outputs. They do not assert that all pre-existing household timers or commissioned owner rules are disabled. Those rules are inventoried and preserved, not silently stopped or delegated to the new object.

Use least-privilege access: read-only native/telemetry queries for analysis; an app-owned private ledger/index for new observational evidence; explicit owner-approved projection writes if needed. Production credentials stay in private service configuration, not browser files, model artifacts or Git.

## 2. Change stages

**Stage A: source and evidence rehearsal.** Develop on an isolated branch/worktree. Run contracts and replay against retained/synthetic fixtures. Collect new action/phase evidence only through an approved observational change. Existing outputs remain selected.

**Stage B: shadow assembly.** Produce candidate HouseholdState artifacts in a separate shadow namespace. They must not overwrite the production current pointer or become another active current writer. Compare original selected numbers, dependency lineage and resource cost. Shadow is a temporary validation role with an exit criterion.

**Stage C: read-only shared display.** After G1–G3, deploy a verified immutable package and switch selected publication ownership atomically under an attended procedure. Update UI consumers with the previous display available by reversible flag. Verify HTTP content, source/model IDs, expiry while idle, data completeness, actual BMS warning precedence, supported layouts and zero new command traffic.

**Stage D: coordinated human advice.** After approved policy and G5, expose energy/thermal/vent/shade suggestions at their actual evidence level. Retain unavailable/conditional wording. No automatic device permission changes. Human annotations enter the journal through approved mechanisms; acknowledgement does not become execution.

**Stage E: scientific refinements and horizons.** Promote each candidate separately after G4/G6. Pin selected artifacts and feature/configuration epochs. Re-evaluate shared downstream products coherently; preserve the previous selection for rollback and scoring. Changing a weather correction does not automatically authorize a new battery or shade model.

**Stage F: retire redundant writers.** Confirm all consumers use the new authority/projection; disable old production writers under an explicit registry. Preserve independent replay and historical artifacts. Remove temporary adapters only when the consumer map demonstrates they are unnecessary.

## 3. Artifact and archive controls

Retain immutable releases and an atomic pointer. Same-source numerical products are referenced/reused rather than copied into every release. Keep a rebuildable index for query efficiency; the index is not the only original record. Private artifact permissions and maximum sizes follow existing safeguards plus the new 512-KiB public bound.

Before rollout, S00 sets approved retention budgets using measured existing volume and required replay/model windows. Minimum rule: never delete an original needed by an active selected model, retained scored issue, or approved rollback release. Stop optional ingestion/publication before exhausting disk; do not erase evidence to satisfy a throughput target. Purging must be dependency-aware and audited, not blind by filename age.

No training on the API request path; no shared-state update should launch all models unnecessarily. Admission/deadline failures publish scoped unavailability rather than bypass pressure guards. Large histories and private action records are absent from the public envelope.

## 4. Withdrawal versus rollback

**Withdraw applicability** when a source expires, required observation disappears, configuration changes, or the current state materially contradicts the scenario. Retain the issued artifact for history; do not mutate its values or issue time. Current alarms and local owners continue.

**Roll back presentation** by reverting the selected UI feature/package; this must not affect physical control rules.

**Roll back a model** by selecting the previous qualified artifact through the central registry. That creates a new identified forecast issue; it does not rewrite old scores or pretend the old artifact was newly trained.

**Roll back publication ownership** by stopping/unselecting the new writer before reselecting the old one through the tested procedure. Never run both against the same current artifact. Verify configuration, observations and expiry after the change. Restored observations remain historical until re-observed from qualified sources.

Restore tests include interrupted writes, disk pressure, stale model/source, out-of-order completion, malformed root, missing domain, lost local index, and lost UI connectivity. Physical device state is never rolled back by writing a snapshot value into an Item.

## 5. Operator interpretation and closure

Document how to read current SoC versus energy outlook, absorption versus completion, normal cloudy behavior versus extra conservation, actual shade position versus preview, and qualified versus conditional effects. Explain forecast horizon and data age in the interface, not only in this runbook.

The final deployment record lists each selected immutable package/model, owner/timer, actual verification result and rollback command/path under the real installation. The planner must not prefill guessed service names or commands. No production execution occurred when this document was generated.

Keep an explicit five-column capability status: implementation, deployment, physical commissioning, predictive qualification, action-effect qualification. An energy predictor may be deployed while shade effects remain unsupported; the status must say that directly. The next task for missing evidence is a bounded collection/inspection item, never a requirement to purchase hardware or wait an arbitrary number of days before delivering the rest.



---

# Part 7: Source review and references

# Source review and evidence index

**Date:** October 26, 2026. Main was re-read through the connected GitHub tool and resolved to `5c41b407bcb1e15fc337fca2a19db21c90bcd22c`. This is a targeted planning review, not a claim of a complete repository audit or live deployment inspection. No application tests or physical operations were run. Earlier forecast/charging findings are retained from the supplied revision-2 and revision-3 planning documents at the same source pin.

## Fresh source findings

| Ref | Source | Confirmed meaning | Planning consequence |
|---|---|---|---|
| R01 | `openhab/scripts/household/snapshot.py` | Immutable `HouseholdSnapshot`; canonical digest; four domains; bounded observations; per-role age and completeness/skew checks; authority none. | Extend this foundation, not a second unrelated snapshot collector. |
| R02 | `openhab/scripts/household/evidence.py` | Frozen evidence references with observation/receipt/availability/expiry clocks; base role vocabulary and scalar numeric observation type. | Add versioned multi-entity/enum semantics without relaxing old replay validators. |
| R03 | `openhab/scripts/household/model_snapshot.py` | Source/model-bound snapshot, native thermal measurements and confidence; restoration dispatch for snapshot versions 1 and 3–6. | Preserve historical version dispatch and source identity; plan next schema only after local reconciliation. |
| R04 | `openhab/scripts/household/planning.py` | Pure bounded shadow coordination, eight candidates, owner/source gates, a 10% minimum reserve and automatic actuation false. | Reuse gates; do not turn human advice into executable intents or relax owner checks. |
| R05 | `README.md` | Tablet 1340×800 and laptop 1280×720; six screens; live/release distinction; 26 shade preview slots pending mapping/commissioning; standard hold interaction. | Test actual supported layouts; verify hardware locally; do not infer production from a checkout. |
| R06 | `src/lib/household/recommendations.js` | Vent advice is qualification-gated; shade trajectory markers are not explicit action schedules; no automated intent builder. | Shared advisory work needs real candidate/action contracts, not marker reuse. |
| R07 | `santyr/Solar_PV/docs/architecture/current-system.md` | Four AES modules, 20.48 kWh; 4.2 kW array; XW Pro inventory; source-labeled engineering topology, dates and measurement boundaries. | Read engineering configuration/epochs; do not import obsolete AGM or inverter assumptions. |
| R08 | `docs/operations/2026-10-19-historical-model-learning.md` | Existing target-specific learning, chronological comparisons, demand/capacity refinements sometimes rejected, and action effects remain limited. | Keep proven baselines and evaluation machinery; shared data does not automatically justify model promotion. |

The historical learning document contains evolving checkpoints and later supersessions. It is evidence of methods and recorded findings, not proof that every named version is the one installed now. Similarly, Solar_PV's firmware inventory is explicitly dated and must be locally reverified before firmware-dependent work.

## Inherited revision-2/3 findings to verify locally

The Energy view can choose calibrated/learned-load SoC while adjacent PV/curtailment use raw/current-load products. Daily PV has an independently publishing worker. Weather selection intentionally supports separate near/extended origins. Original forecast schemas have product-specific horizons and expiries. The nominal storage model clips initial energy at reported SoC×capacity and does not model taper. Runtime time-to-full fallback has a below-99% condition and legacy zero sentinel. These are source findings, not measured live failures.

The user adds two material requirements beyond that inventory: use a system state broader than forecasts, and use cross-domain history to improve learning and coordination for thermal, ventilation, shades and energy. Revision 4 supersedes earlier transport/ownership prescriptions and preserves their numerical/safety qualifications.

## Repository source references

All Earthship links below are pinned; replace the placeholder in this URL pattern with each path listed above or in the implementation file map:

`https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/<path>`

Concrete reference links:

- R01: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/snapshot.py
- R02: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/evidence.py
- R03: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/model_snapshot.py
- R04: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/openhab/scripts/household/planning.py
- R05: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/README.md
- R06: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/src/lib/household/recommendations.js
- R07: https://github.com/santyr/Solar_PV/blob/main/docs/architecture/current-system.md (retrieved blob SHA `69b378b048d473808c32708fb68a6e5e05cb41ab`; branch reference is mutable).
- R08: https://github.com/santyr/earthship-ui/blob/5c41b407bcb1e15fc337fca2a19db21c90bcd22c/docs/operations/2026-10-19-historical-model-learning.md

Original detailed forecast-path review is in the preceding revision-3 package. The fresh local inventory required by Task S00 is the authority for implementation changes, including any work completed after this reviewed commit.

## External primary references

These sources support narrowly stated engineering principles, not measured effectiveness at this home. No new library is required because its documentation is referenced.

**E01 — OpenHAB Event Bus:** https://www.openhab.org/docs/developer/utils/events.html . Documents distinctions between command, state-update, state-change and predicted-state events. Inspect the installed binding/version for physical source meaning; event delivery alone is not motor confirmation.

**E02 — Feast point-in-time joins:** https://docs.feast.dev/getting-started/concepts/point-in-time-joins . Supports reconstructing features at a historical timestamp with TTL. This plan additionally requires explicit availability/version cutoffs so later backfills cannot leak into old decisions. Feast is a reference, not a proposed dependency.

**E03 — scikit-learn TimeSeriesSplit:** https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html . Supports chronological splitting and a gap; this plan adds episode grouping, interval overlap purging and maturity checks. No library upgrade is prescribed.

**E04 — Google, monitoring production ML pipelines:** https://developers.google.com/machine-learning/crash-course/production-ml-systems/monitoring . Supports schema/feature tests, train-serving parity, leakage checks and evaluation by relevant data slices.

**E05 — Google, questions for production ML:** https://developers.google.com/machine-learning/crash-course/production-ml-systems/questions . Supports testing feature value against maintenance cost and accounting for feedback when predictions affect behavior.

Revision 2's manufacturer references remain relevant to absorption semantics; no charge settings are supplied or altered here. Any future numerical charge model must verify the installed Discover/Schneider integration rather than infer a profile from general documentation.



---

# Part 8: Coding-agent handoff

# Coding-agent goal: shared household state and learning

Implement the attached revision-4 plan for `santyr/earthship-ui`, beginning with its local source/owner inventory. Treat the full plan and companion contracts as the specification; do not execute older revision-2/3 endpoint or publisher instructions independently.

## Goal

Evolve the existing immutable HouseholdSnapshot into the common input foundation for weather, PV, household demand, battery/storage, thermal, ventilation and shade modules. Publish one source-qualified HouseholdState with a central ForecastBundle and coordinated human advice. Retain state, actions and observed outcomes so models can learn useful cross-domain relationships through shared point-in-time features and chronological evaluation.

## Execute in order

Read `docs/superpowers/specs/2026-10-26-shared-household-state-design.md`, then `docs/architecture/household-state-contracts.md`, then `docs/superpowers/plans/2026-10-26-shared-household-state.md`. Follow S00–S22 with the dependencies and gates. Use test-first changes and small independently reviewable commits. Preserve concurrent work and actual selected immutable releases. Discover and extend equivalent existing owners instead of adding duplicate modules because a proposed filename differs.

First establish source/data ownership and parity without changing numerical selections. Capture phase/action evidence early. Migrate forecast consumers to one authority; then evaluate behavior-aware demand, charge-phase modeling and thermal/action features separately. Run bounded combined scenarios to produce consistent advice. Extend to 72 hours only where source/model support is demonstrated. Retire old operational writers after consumer parity and test rollback.

## Hard boundaries

No BMS/inverter setting change, no new equipment command or owner permission, no automatic shade/vent/load enablement, no freezer-off rule, and no hardware commissioning by inference. Preserve current actual alarms and manual/device-owner paths. Planning approval does not grant blanket unattended production deployment; obtain the documented install/policy/model gates through the existing approval workflow. Offline implementation and tests must not stall merely because a physical-action effect lacks evidence—deliver its truthful unsupported status.

Use the owner's 10% load cutoff and existing <=12% actual alarm as separate concepts. Reported 100% while ChargerStatus is absorption is valid; preserve phase, direction, completion and terminal energy separately. Do not create extra nominal capacity or guaranteed surplus. Normal cloudy-day behavior already omits discretionary loads; avoid counting those reductions twice.

All consumers use the selected state/bundle/scenario; none independently selects raw/calibrated weather/PV or trains on demand. Keep time, availability, source epoch, units and physical scope explicit. Suggested, requested, acknowledged and physically confirmed actions are different records. Do not turn correlations into qualified action effects or learned model outputs into measured labels.

## Evidence to deliver

Run all new and affected existing tests, numerical replay, supported UI geometry fixtures, fault and rollback cases. Provide the required `reports/shared-household-state/` artifacts and the complete requirements status, including failures, exclusions and missing evidence. Report any learning improvement against matched later baseline outcomes; retain a baseline when the candidate fails. Distinguish code implemented, package deployed, hardware commissioned, prediction qualified and action effects qualified.

The result must be a working shared architecture with evidence-backed learning capabilities—not merely a new wrapper over permanently independent forecast producers, and not a claim that every model became more accurate because inputs share a dictionary.



---

# Part 9: Planning-package review

# Planning-package review

This records a self-review of the documents, not an independent code review or a claim that the proposed application exists. No subagent review was available in this planning session.

## Checks

- The main implementation sequence contains S00 through S22 exactly once, with 34 requirement records covering every task.
- The design preserves current measurements versus frozen prediction origins, partial failure, original-source history, existing owner authority and unchanged 10%/12% semantics.
- The contract distinguishes numeric forecasts from physical actions and completion evidence, including 100%/absorption.
- Learning includes availability-time joins, train/serve feature reuse, disjoint episode evaluation, ablation, response-to-advice feedback, and separate action-effect qualification.
- One central state/forecast authority replaces the earlier independent outlook endpoint; compatibility is projection-only with retirement gates.
- New paths/signatures are explicitly prospective and must reuse equivalent existing local owners. No hardware state or deployed service is inferred solely from repository files.
- The source review and external references distinguish observed source facts, operator reports and proposed architecture.
- No application code, model selection, live source, hardware permission or production configuration was changed.

Automated package checks verify task numbering, requirement coverage, local Markdown link targets, balanced code fences, JSON parsing, archive integrity and manifest hashes. These are document-quality checks only. Future backend/frontend/physical/scientific verification remains in the implementation tasks.
