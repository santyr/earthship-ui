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
