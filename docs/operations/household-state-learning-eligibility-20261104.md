# Learning comparison eligibility

The S11 acceptance review found that `score_candidate` checked the existence
of policy fields without checking their target or value validity. A favorable
retrospective physical-analysis dataset could return `eligible_for_review`;
a policy for indoor temperature could qualify a battery-SoC dataset. Negative
thresholds, boolean episode support, empty policy identity and infinite tail
tolerance were also accepted; an unset numeric threshold could raise instead
of retaining the baseline. These were report eligibility defects, not evidence
of an actual model promotion.

The evaluator now requires predictive provenance (`as_served` or
`as_known_reconstruction`), an explicitly fixed policy with nonempty identity
and target matching the dataset, positive integer episode support, finite
nonnegative thresholds and coverage in [0, 1]. Resource qualification remains
an explicit boolean. Missing or invalid policy values retain the baseline.
Retrospective and unknown datasets still receive their ordinary matched
comparison metrics, with `dataset_not_predictive` as the refusal reason.
Eligibility remains human review only; action-effect qualification and
automatic actuation remain false. No thresholds or qualification policy were
invented, and no archived experiment result was rewritten.

New tests reproduced the failures before the change. Afterward, 41 tests and
25 subtests passed across learning, source-age experiments, features, demand
and charge comparisons in 1.24 seconds under the existing 256/512 MiB,
24-task/90-second profile. Setup attempts using the system Python (no pytest),
a nonexistent behavior-test path, and a missing Solar_PV import path did not
execute the complete suite and are not counted as passes. The final run used
the established Python 3.12 environment and full cross-repository PYTHONPATH.

This is source qualification on the integration branch. Selected immutable
production packages, fitted models and service schedules were not changed.
It does not complete S11: actual hypothesis/fold/ablation reports, sufficient
observations, fixed reviewed promotion policies and the remaining full-plan
acceptance requirements still need evidence.

## Dataset label chronology

The subsequent S10 review found two temporal admission gaps in
`build_training_dataset`: a predictive row could target a time before its
origin, or claim that a measured label was available before the target ended.
Two focused regression tests reproduced both admissions before correction.
The builder now records `target_precedes_origin` for the former in predictive
datasets and `label_precedes_target` for the latter in every classification.
It preserves the existing cutoff/maturity checks and accepts valid observed
nowcasts and mature future targets. Retrospective physical analysis may still
describe past targets, but retains its separate non-predictive classification.
Neither v1 nor v2 feature transformations were altered; v1 remains frozen for
its existing replay contract.

The corrected feature/learning/source-age/demand/charge suite passed 36 tests
and eight subtests in 1.15 seconds under the same 256/512 MiB, 24-task and
90-second limits. This is source verification, with no deployed model or
service change and no rewrite of retained datasets or experiment reports.
