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

## December 20 follow-up

The offline evaluator now resolves the physical products first. A fan
comparison requires both demand and thermal products in the baseline and alternative,
even when its comparison function declares only one dependency. Missing or
failed inputs, structured unavailable values and nulls stop the comparison
before a benefit or downstream explanation can enter the numerical cache.
An unavailable baseline comparison also stops alternative comparisons.
The evaluator rejects dependencies from the comparison back to its physical
inputs. A missing fan response leaves an independent flexible load case
eligible for its own comparison.

For a known schedule with an unsupported effect, the result includes a
`joint_effect` with a reason and null value. It can also include unchanged
weather, geometry and array PV products with their original numerical keys.
The evaluator traces both declared dependencies and the domains that would
have been required by a missing coupling. It checks changed scenario inputs
before copying independent products. Unknown action domains provide no basis
for assuming independence. Inputs supplied by a caller cannot replace a
comparison. The existing protected equipment list applies even when a
scenario policy omits those names.

### Independent demand what-ifs

`household.demand_scenario.compare_selected_demand` reads one selected
baseline from a validated shared state. Pass the existing owner declaration,
a `cloudy_routine` list, an `extra_conservation` list and an evaluation
clock. Empty lists leave the corresponding comparison absent. Neither
weather conditions nor an earlier household habit establish a budget.
Include only discretionary energy still present in each native interval.
Use the coupled graph for actions that would also affect ventilation or heat.

For example, take a synthetic hour with 0.40 kWh of baseline demand, a
0.10 kWh essential floor and 0.30 kWh of included discretionary load.
Foregoing 0.20 kWh and moving 0.10 kWh to the next hour leaves 0.10 kWh
in the original hour. Only 0.20 kWh is avoided. The next hour receives
the full 0.10 kWh. Two separate requests to forego 0.20 kWh each would
pass individually but exceed that hour's shared budget together. The
combined scenario then has no numerical result.

The report preserves the input snapshot, central selection, bundle, state,
model and product identities, original source uncertainty and deadline.
Each hypothetical result carries its own assumption and adjustment identities
and applicable expiry. An unavailable effect has no avoided or deferred
energy number. These results cannot establish storage, comfort or action
effects. No operator declaration or hypothetical schedule was installed.

### Verification boundary

The original evaluator failed eight regression cases including subtests.
A read-only comparison against HOME generation 25021 on December 21 at
05:07:13 UTC matched the conditional AC product and its 05:20:15 UTC expiry.
No owner adjustments were supplied and the comparison returned no
alternatives. This verifies the selected baseline adapter only. The tests
for intervention effects use synthetic schedules. The installed runner,
models and advice selection remain unchanged. For source rollback revert
the change that introduced this section. No service rollback is needed.

## December 24 entity conflicts

Use the exact registered spelling for lookups. For protection and overlap
checks, compare names with Unicode case folding. A case variant cannot
spend a second discretionary budget in the same interval or bypass an
owner exclusion. Reject padded declarations. Untimed actions on the same
entity cannot be ordered, so withhold conflicting advice. This comparison
does not map arbitrary aliases to a physical device.

The previous capability-aware reader, policy and three coordinator forms
are pinned together for replay. Retain their exact-name comparison only for
those historical receipts. Current decisions still require original capability
evidence, no manual override and complete safety inputs.

Before replacing a writer, check advice receipt interoperability in both
directions with the rollback release. An older reader may reject the new
manifest. Keep the existing writer selected until a compatible rollback
is verified. No equipment commissioning or effect qualification follows.
