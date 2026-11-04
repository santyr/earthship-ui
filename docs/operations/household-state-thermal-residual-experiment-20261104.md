# Shared thermal residual candidates — 2026-11-04

H02 and H03 now have a read-only air-endpoint experiment adapter over the
selected physical model's original predictions. It reuses
`weather_learning/site_calibration.py` and its target-weighted standardized
ridge-residual fitter. It does not refit the native physical model, acquire
inputs, select a model, publish advice or authorize equipment actions.

## Inputs and numerical scope

The dataset adapter retains the original forecast-origin identity and the
complete original forecast cohort alongside each selected baseline artifact.
The experiment checks dataset/vector identities, original input-snapshot and
knowledge clocks, measured target scope, exact elapsed horizon, label maturity,
unique targets and whole America/Denver calendar-day groups.

H02 uses original air/mass/outdoor context, vent position/duration, temperature
difference, wind and fan demand. H03 uses original air/mass/outdoor context,
shade position/duration, glazing-plane forcing and retained solar geometry
interactions. Missing required values exclude fitting/prediction; they never
become closed positions or zero power. The source-qualified feature builder
continues to distinguish measured positions from commands, previews and reports.
A glazing proxy is not absorbed heat or array PV.

A caller must supply the fitting protocol: training-day count, embargo,
minimum supported rows, ridge strength, correction bound and cohort policy.
These are diagnostic hyperparameters, not an approved promotion policy.
Training-only preprocessing and weights are frozen per fold. The ablation uses
only air/mass/outdoor inputs and exactly the same supported training/test
population as the full candidate. Original targets and selected predictions
are preserved. Calendar-day groups are not claimed to be independent physical
action episodes or seasons.

Two explicit cohort policies are available. `exact_forecast_cohort` keeps each
original model cohort separate. `compatible_baseline_family` requires the
complete original cohort; it excludes only artifact identity when grouping,
retaining runtime, model rule, coordinator, sensor epoch, target and horizon.
Every row still keeps its actual artifact and forecast-cohort identity. This
permits comparison across routine refits without treating a sensor or numerical
runtime change as interchangeable data. Missing original cohort metadata cannot
be guessed for this policy; rebuild such a dataset from its retained scores.

## Clocks, custody and qualification

The existing prospective prediction function retains its artifact-availability
check. The new retrospective function returns an identified backtest receipt
with the original model's declared training clock, feature digest and explicit
`prospective_score=false` / unverified historical artifact availability. A
backtest does not manufacture an artifact at a historical issue time.

Reports retain fitted model documents, training row IDs, label cutoffs,
retrospective prediction receipts, coverage, missing-input counts and matched
ablations. Caller inputs are detached before deadline callbacks. Eligibility
remains blocked without independent source/training/query/episode/season and
policy qualification. An apparent fixture improvement does not select a model.

This implements air-endpoint diagnostics only. H02's future AC energy and mass
trajectory, H03's mass trajectory, H05's joint-action/future fan-energy/comfort
comparison, actual original-history reconstruction and serving integration
remain open. The report lists these unevaluated targets; it does not replace
missing software with an unsupported-effect label. Full S11/S13 and all other
revision-4 acceptance requirements remain normative.

## Verification and retained-data exercise

The retrospective receipt first failed one of four residual-library checks.
The absent experiment adapter failed all twelve initial experiment cases.
The final affected group passes **53 checks** in 7.50 seconds, including
synthetic fitting, held-out outcome/scaling isolation, label maturity, missing
values, exact versus family cohorts, sensor separation, callback immutability,
original score joins, action-feature guards and deterministic private CLI replay.
Earlier focused results overlap this group and are not additional unique tests.

The existing five-score dataset has zero rows and five original-origin-feature
exclusions. The final CLI produces experiment
`ac99adaa0b35929b1190daa570ba5c5f2c73b35c4575256c67e54ca27a20d594`,
with zero H02/H03 matched targets, no fit and `retain_baseline`. Replay with the
same protocol and recorded fitting context produces the same result.
This is an exclusion-path exercise, not a real-data candidate skill result.

A separate bounded audit revalidates all five original compressed score pins,
score arithmetic, confirmed roots and original forecast-input relationships.
Those capsules have nine fields each. Their three physical temperature fields
retain `native_observation_clock_unavailable`; shade, vent, wind, fan and
measured glazing fields are not present in those snapshots. This establishes
only the audited capsules' support. It does not establish absence of historical
inputs elsewhere, reconstruct new features or replay original outcome queries.
Native temperature context retains its separate receiver-clock semantics.

Private logs, original-source audits, protocols, fitting context, immutable
input copies, experiment reports and run receipts are in
`artifacts/shared-thermal-residual-20261104.local/`. Run receipts retain
implementation source hashes and Python/NumPy versions, with complete binary
environment qualification explicitly false. All jobs used existing shared
admission, 768 MiB minimum / 1536 MiB preferred requests, 24 tasks, 90-second
job bodies and a 75-second experiment guard. Pool, host-reserve and no-swap
limits are unchanged. These source changes are not deployed.

## Entry point

Invoke `scripts/run-household-thermal-residual-experiment.py` through the
existing resource launcher and supported Python environment. Required options
are `--dataset`, `--protocol`, `--trained-at` and `--output`; `--policy` is
optional and defaults to an empty, non-promotable policy. `--trained-at` binds
the recorded fitting/replay context, never historical serving availability.
Use the same recorded context for deterministic replay. Inputs and outputs are
bounded private files; conflicting immutable outputs are refused. The CLI
retains actual run-completion metadata separately from deterministic results.
