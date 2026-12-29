# Reading the shared household learning comparison

The offline evaluator emits `earthship-household-learning-comparison/v4`. Use
`declared_criteria_met` for the generic comparison and `criteria_failures` for
all failed checks in evaluation order. The first failure is also the report
reason. Optional bias values are present only when requested. Every report
retains the baseline, leaves model selection unchanged and grants no authority
over equipment or physical action effects.

A successful generic check covers the predictive dataset class, the caller's
policy declaration and target, matched episode count, coverage, mean absolute
error improvement, overprediction tail and declared resource result. Thermal
evaluation also checks underprediction, directional limits and role support.
Always inspect the domain report, unmatched cases and negative slices. A day
identifier alone cannot establish independent physical action episodes.

When the generic checks pass, `reason` is `policy_freeze_unverified`. The
evaluator can record a policy and its digest but cannot establish when the
policy was chosen. A caller setting `fixed_before_evaluation` or passing
extra approval fields has no selection authority. In earlier v2 and v3 reports,
`promotion_allowed` could indicate a successful generic comparison even when
policy custody was unverified. Preserve those original records and identities.
Compare metrics and folds across versions, and record new IDs on replay.

## Before a final comparison

Retain a versioned declaration with the existing evaluation owner before
examining final targets. Pin the baseline and candidate identities, allowed
inputs, target, regimes, split dates, embargo, label maturity, independent
support, improvement and directional tail limits, coverage floor, resource
budget, reviewers and rollback model. Derive limits from prior baseline
variability and owner preferences. Keep any missing limits unset and retain
the baseline.

An independent review must establish the original declaration and timing,
dataset and fitted transform identities, later results, unsuccessful and
censored slices, compute measurements and implementation checks. Any
approved selection remains with the existing product and regime owner.
Never use the diagnostic report to switch models or commission equipment.
