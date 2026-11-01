# Bound prescribed scenarios to their actual consumers

Source implementation only. No operational scenario/advice selection, model
qualification, actuation permission or production source changed.

The original evaluator could accept a fan schedule when no demand model existed,
or a shade schedule whose thermal model ignored the schedule. It also failed to
supply an explicit empty baseline schedule and rejected valid coupling through
an intermediate control node. Regression cases reproduced these failures.

The evaluator now requires unique bounded scenario IDs and one explicit original
snapshot. Every scenario has one prescribed schedule, including an empty unchanged
baseline. Fan alternatives require both demand and thermal models to consume that
schedule, directly or transitively. Shade and manual-vent alternatives require a
thermal consumer; flexible loads require demand. Unknown/unbound coupling withholds
the joint numerical alternative while preserving the baseline and other supported
scenarios. A separate verified physical link is required before indoor-shade
controls can affect array PV. Protected entities, overlapping actions for the same
entity and conflicting selected-input schedule ownership are refused.

Input specs remain detached; the caller's original specs and charge context are
not mutated. Unchanged weather/array-PV calculations share their original cache
key across alternatives. These are prescribed read-only comparisons: the evaluator
does not feed predictions back into an actuator/controller or infer a new load.

All 33 affected scenario/graph/advice/charge checks plus nine subtests passed in
1.04 seconds through the existing bounded wrapper. The original unknown-effect
test now asserts that only the valid empty baseline is evaluated, rather than
implicitly withholding it for a missing schedule. New synthetic model adapters
prove coupled demand/thermal updates, transitive consumption and unchanged PV
reuse. They do not prove real fan power, passive-solar benefit, opening feedback,
commissioning, action effects, or whole-house model qualification.

Remaining S15/S16 requirements include real selected model/scenario adapters,
qualified effect provenance, already-off equipment, original override/safety state,
bounded multi-domain schedules, trade-offs, original expiry, same-bundle advice
and actual retained diagnostics. Unknown shade positions and unsupported night
insulation remain unknown. The full revision-4 plan remains normative and open.
