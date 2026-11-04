# Evaluation policy custody — 2026-11-04

S11 requires reproducible comparisons under an explicit policy. The original
v1 comparison omitted its evaluation policy: two different threshold documents
with identical metrics and eligibility produced the same comparison identity.
This lost the policy meaning of the report even though no model was selected.

New comparisons use `earthship-household-learning-comparison/v2`. They retain a
detached copy of the complete caller-supplied JSON policy and its canonical
content identity, including extra domain tail limits and reviewer declarations.
The 16 KiB document bound keeps report input custody finite. Non-object,
non-serializable, nonfinite and oversized policies cannot qualify eligibility;
their policy document and identity are null. The existing required target,
support, improvement, tail, coverage and resource criteria still apply. Empty
policy remains an identified empty document and does not qualify eligibility.

`policy_freeze_custody_verified=false` distinguishes a caller's
`fixed_before_evaluation` declaration from independent proof that the policy
was fixed before the experiment. `promotion_allowed` retains its existing
statistical-eligibility meaning; neither it nor a passing declaration selects
a model. The thermal evaluator retains its separate qualification gate and
keeps predictive eligibility false without training/action/source evidence.
No thresholds or reviewer priorities have been invented or selected. Prior
reports and their original replay sources remain immutable.

Four added test bodies reproduce the missing identity, document and custody
behavior. The red run has four failures and two errors across 11 tests. The
final learning/H01/H06/thermal run passes 26 tests and 11 subtests. The separate
H04 charge consumer regression passes its existing checks. Private raw logs and
source-only replay receipts are in
`artifacts/shared-learning-policy-20261104.local/`.

The retained 92-row H01 dataset and 87-row H06 dataset replay deterministically.
Every original metric, fold, exclusion, ablation and decision is unchanged;
new report IDs reflect the added policy custody. Original dataset/experiment
bytes and identities are verified before replay and remain unchanged afterward.
The replay recomputes the existing training-only diagnostic medians, with no
native numerical fit, production model change, acquisition or equipment action.
See `RETAINED_REPLAY.json`, the two new experiment reports and `REPLAY.log`.

All workloads used normal shared admission with 768 MiB minimum / 1536 MiB
preferred requests, a 3 GiB host reserve, no swap, 24 tasks and 90-second
workload limits. Complete S11 policy review/freezing, independent evaluation
and full S10–S14 acceptance remain open.
