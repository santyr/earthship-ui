# Earthship shared household state, forecasting, and learning

**Complete planning package · Revision 4 · October 26, 2026**

This replaces the earlier energy-outlook and central-forecast planning packages as the implementation authority. It consolidates their requirements into a broader system-state design covering electrical energy, weather, thermal state, ventilation, shades, confirmed actions, outcomes, and cross-domain learning.

**No application code, repository branch, production release, electrical setting, or equipment rule was changed in creating this package.** The source review was targeted; installed hardware, private data and production test results remain local verification tasks.

## Read the plan

- [Single-file full plan](FULL_PLAN.md): all specifications, contracts, implementation tasks, learning requirements, tests, rollout and references in one document.
- [Implementation sequence](docs/superpowers/plans/2026-10-26-shared-household-state.md): 23 tasks, S00–S22, with interfaces, file targets, tests, dependencies and release gates.
- [Architecture/design](docs/superpowers/specs/2026-10-26-shared-household-state-design.md): intent, decisions, constraints and complete operating context.
- [Local-agent handoff](AGENT_HANDOFF.md): compact execution goal and boundaries for the coding agent.

Supporting documents: [contracts](docs/architecture/household-state-contracts.md), [learning program](docs/architecture/cross-domain-learning.md), [acceptance](docs/verification/shared-state-acceptance.md), [rollout](docs/operations/shared-state-rollout.md), [source review](docs/audits/2026-10-26-shared-state-source-review.md), and [machine-readable requirements](docs/verification/requirements.json).

## Central decision

Extend the existing immutable `HouseholdSnapshot`; do not introduce a rival state collector. A committed `HouseholdState` presents current observations/context, an identified `ForecastBundle`, compatible human advice, and references to action/outcome history. Specialist models share inputs and transformations but remain separately testable. One selection/publication policy prevents operational disagreement; immutable history and point-in-time feature construction enable defensible learning.

The primary proposed operational route is `GET /api/household-state`. The earlier `/api/forecast` proposal becomes a projection only if an actual consumer needs it. The standalone energy-outlook publisher/store is superseded. Current telemetry and hardware/owner protection remain independent of slow forecasting while using consistent evidence semantics.

## What carries forward

Preserved: four-module capacity context; 10% operational cutoff; existing <=12% measured warning; reported-100%/absorption handling; no fabricated charge capacity or surplus; ordinary cloudy-day load reduction; incremental voluntary storm curtailment; current 24-hour capability with a separately qualified 72-hour extension; no freezer control; no new automatic shade/vent/load permissions; old source/model replay; bounded resources; honest uncertainty.

Expanded: multi-entity state, estimated-versus-observed distinctions, action and outcome journaling, common training/serving features, cross-domain experiments, coupled scenarios, coordinated thermal/vent/shade/energy advice, per-capability qualification and staged migration.

Source baseline: Earthship UI main `5c41b407bcb1e15fc337fca2a19db21c90bcd22c`, re-read during this planning task. Reconcile with local changes and installed selected releases before implementation. Software tests, commissioning and demonstrated forecast skill remain distinct claims.
