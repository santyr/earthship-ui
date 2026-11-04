# Thermal action dataset adapter — 2026-11-04

The S13 candidate dataset adapter joins retained shared thermal outcomes to
candidate features from the same original forecast snapshot and issue time.
It keeps the selected model's original prediction as the baseline and the
qualified air-temperature endpoint as the target. It does not substitute a
mass-temperature proxy or reconstruct features from current conditions.

## Source scope

`household/thermal_action_dataset.py` validates original score arithmetic,
receipt identities, feature identities, snapshot/clock correspondence, target
maturity and unique origin/horizon targets. Rows preserve forecast and feature
cohorts, model artifact identity, original score receipt and missing feature
values. Episodes are grouped by Denver calendar day; these are **not** claimed
to be independent physical action episodes. Raw-query replay qualification is
separate and remains false in this adapter's output.

The focused dataset, action-feature and observed-duration suite passed all 23
tests in 6.35 seconds through the existing 256–512 MiB, 24-task, 90-second job
wrapper. Coverage includes original baseline/endpoint preservation, maturity,
missing vectors, altered score arithmetic, snapshot mismatch and duplicate
target refusal. These tests include synthetic fixtures and do not establish
candidate skill on observed action episodes.

## Retained-score exercise

The read-only run completed at `2026-11-04T01:24:08.621250+00:00`.
Evidence is under
`/home/sat/earthship-ui/artifacts/shared-learning-reader-audit-20261104.local/`:

- `qualify-thermal-dataset.py`: bounded original-score loading with byte pins.
- `ACTUAL_THERMAL_CANDIDATE_DATASET.json`: dataset
  `06148f224bc5b98cdef43c5d267041649ca2f141503fe08341618c7b19d5f420`.
- `ACTUAL_THERMAL_DATASET_VERIFICATION.json`: five pinned score revisions,
  zero rows, five `original_origin_features_missing` exclusions.

The run supplied an empty feature map. It therefore verifies honest exclusion
and original score validation, **not** absence of reconstructable historical
inputs, candidate predictive skill, or original raw-query replay. No fitting,
model activation, production modification or physical action occurred.

## Remaining S13 work

Bind original-origin feature histories, retained geometry and observed position
durations into reproducible candidates; connect the existing physical/residual
model and evaluator; evaluate later whole action episodes and seasons where
observations permit. Missing action observations still prevent effect
qualification. Preserve the baseline and report missing evidence explicitly.

## Combined candidate inputs

`build_action_candidate_inputs` now produces the versioned v2 candidate format
accepted by the dataset adapter. It preserves the original v1 feature vector,
adds exact retained native solar geometry when supplied, and includes the
observed shade/vent duration receipts and lower bounds. The flat candidate
values expose the existing interactions, angles and durations to downstream
model adapters. Missing geometry or duration stays `None` with its reason;
glazing-plane irradiance is not multiplied by incidence a second time.

Each source is read once through a bounded window wide enough for both its
existing feature transform and the requested duration. Both transforms use
copies of those same original rows. A longer duration window cannot supply a
current position rejected by the original feature transform. Duration policy
and declared glazing geometry affect the candidate cohort; per-origin solar
angles do not create a new cohort for every sample.

Thirty combined-input, dataset, action-feature and duration tests passed in
6.49 seconds under the same resource limits. The initial run exposed incorrect
use of the object-only JSON decoder on a history list; the corrected code uses
an explicit bounded history container. Fixtures cover one read per source,
window bounds, retained geometry, missing inputs, cohort stability, original
score joins and duration-window disagreement.

This change is source-only. Inspection of `native_thermal_fit.py` confirms the
existing physical learner requires original endpoint forcing sequences and
freezes action states at the origin. The combined origin vector alone does not
replace those forcing sequences. Connecting candidates to that fitting path,
original-history reconstruction and later action-episode evaluation remain
open; no native fit or activation was executed.

## Thermal evaluator hook

`household/thermal_action_evaluation.py` now compares retained offline candidate
predictions against the dataset's original selected-model baselines. Prediction
receipts must identify their artifact, forecast cohort, feature cohort and the
latest availability of any training label. That training cutoff must precede
the earliest origin in the entire declared evaluation episode. Duplicate or
unknown targets and nonfinite temperatures are refused.

The existing generic comparison supplies matched coverage and mean errors.
The thermal hook additionally requires an explicit fixed policy for both
maximum overprediction and maximum underprediction. This prevents improved
average error from hiding a worse overheating miss. Missing directional policy
or missing predictions retains the baseline. Statistical criteria are reported
separately from predictive eligibility; the output explicitly leaves independent training-custody verification,
physical action-episode independence, action effects and model activation
unqualified.

Nine evaluator/original-dataset tests passed in 6.15 seconds under the existing
resource limits. Tests cover an improved mean with a worse underprediction
tail, whole-episode training overlap, cohort mismatch, missing policy, missing
predictions and duplicate targets. This is a source-only evaluator hook with
synthetic predictions; it executes no fit and establishes no real candidate
skill. Native model fitting integration and original-history qualification
remain open.

## Qualification gate correction and retained-data result

A subsequent gate audit found that the first evaluator could label a candidate
eligible for review solely from statistical criteria despite unverified
training custody and physical episode independence. The corrected output
reports `statistical_criteria_met` separately, keeps predictive eligibility
false and retains the baseline. Missing evidence explicitly includes training
custody, physical episode independence, original query replay, later-season
support and feature ablation. There is no caller-supplied boolean override.
Duplicate original row identities are refused before metrics are calculated,
preventing dictionary conversion from silently shrinking the coverage denominator.

Ten evaluator/dataset regression tests passed in 6.13 seconds. The bounded
read-only script `evaluate-retained-thermal-dataset.py`, retained alongside the
earlier evidence, produced `ACTUAL_THERMAL_EVALUATION.json`: five original
score receipts, five missing-feature exclusions, no supplied candidate
predictions, zero matched targets, and `retain_baseline`. The report binds
the original dataset file hash and dataset identity. Empty predictions and an
empty evaluation policy are explicit inputs, not a candidate experiment or a
claim that historical reconstruction is impossible. No fitting or production
change occurred.

## Original forecast input versus published state snapshot

The source contract distinguishes `input_snapshot_id` (consumed by the original
forecast) from `snapshot_id` (the published state's live observations). Inspection
of all five retained score revisions found different IDs for these two fields.
The first dataset adapter incorrectly compared candidates to `snapshot_id`.
The corrected adapter requires `input_snapshot_id` and preserves both identities
in each dataset row. Later state observations cannot qualify as original forecast
inputs merely because they were published with the forecast.

Ten focused dataset/evaluator tests passed in 6.13 seconds, including acceptance
of original input features when the live state differs and refusal of a resealed
candidate bound to the later state. This is a source correction; existing
immutable evidence and selected production models are preserved.

`THERMAL_INPUT_SNAPSHOT_AUDIT.json` and its script are retained in the same
evidence directory. The capture verifies the five original compressed byte
pins and score arithmetic and records both snapshot IDs: five of five differ.
The first managed attempt was deferred for reserved resource headroom; after
one identified resource-owning job was confirmed inactive, the retry completed
under the original limits. This audit does not replay raw outcome queries.

## Validated original feature support

The bounded `audit-thermal-original-features.py` run completed successfully.
It follows all five pinned scores through confirmed state roots, validated
original forecast preparations and retained forecast input capsules. For each
capsule, the snapshot identity matches the score's original input identity.
`THERMAL_ORIGINAL_FEATURE_AUDIT.json` records the original fields and clocks;
the checked-in `reports/shared-household-state/THERMAL_ORIGINAL_INPUT_SUPPORT_20261104.json`
binds that evidence by SHA-256 and summarizes the result.

Each snapshot has nine fields: six available energy observations/context and
three unavailable temperature fields. Hallway air, mass-proxy temperature and
outdoor air all have `observed_at=None`, no measured value, and the explicit
reason `native_observation_clock_unavailable`. Wind, glazing irradiance, shade
position, vent position and fan power are absent from these five snapshots.
The audit executes no model or source acquisition and changes no production
state. It validates retained preparation/input relationships, not numerical
replay of original outcome queries.

These are concrete limits of the audited shared input capsules, not a finding
that temperature histories or useful native forecasts are absent. The existing
native thermal context retains separate receipt semantics. Qualifying shared
measured features still requires original observation-clock evidence or an
explicitly separate context-feature contract; receipt/storage timestamps must
not be relabeled as physical observation timestamps. Missing action data and
qualified original feature reconstruction remain open S13 work.


## Shared residual candidate path

The dataset now retains each original forecast-origin ID and full forecast
cohort. A read-only H02/H03 air-endpoint adapter reuses the existing ridge
residual fitter, with explicit exact-artifact or compatible-family grouping,
original model identities, later whole-day folds and matched ablations.
The 53-check source qualification and the deliberately unqualified retained
zero-row result are recorded in
`household-state-thermal-residual-experiment-20261104.md`. Native physical
fitting, additional targets, original-history reconstruction and full S13
acceptance remain separate. No selected model or authority changed.
