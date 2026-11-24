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
