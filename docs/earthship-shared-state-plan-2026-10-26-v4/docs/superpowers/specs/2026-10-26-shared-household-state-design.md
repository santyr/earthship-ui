# Shared household state, forecasting, and learning — design

**Revision:** 4 · **Date:** October 26, 2026 · **Status:** Implementation specification; no implementation or deployment performed by this planning package.

**Project:** `santyr/earthship-ui`, with engineering meaning retained in `santyr/Solar_PV`.

**Source reviewed:** `5c41b407bcb1e15fc337fca2a19db21c90bcd22c`. The implementer must reconcile this with the local working tree and installed releases before editing. A source file, a selected model, an installed release, and physically commissioned equipment are four different things.

**Companions:** [Implementation plan](../plans/2026-10-26-shared-household-state.md), [contracts](../../architecture/household-state-contracts.md), [learning](../../architecture/cross-domain-learning.md), [acceptance](../../verification/shared-state-acceptance.md), [rollout](../../operations/shared-state-rollout.md), [source review](../../audits/2026-10-26-shared-state-source-review.md).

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
