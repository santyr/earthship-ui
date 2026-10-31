# Household state and module contracts

Revision 4 design decisions. Proposed identifiers and signatures are implementation contracts, not installed code. Equivalent existing owners must be extended rather than duplicated. Refer to the [design](../superpowers/specs/2026-10-26-shared-household-state-design.md) for context and the [source review](../audits/2026-10-26-shared-state-source-review.md) for evidence.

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
