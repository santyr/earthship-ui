# Coding-agent goal: shared household state and learning

Implement the attached revision-4 plan for `santyr/earthship-ui`, beginning with its local source/owner inventory. Treat the full plan and companion contracts as the specification; do not execute older revision-2/3 endpoint or publisher instructions independently.

## Goal

Evolve the existing immutable HouseholdSnapshot into the common input foundation for weather, PV, household demand, battery/storage, thermal, ventilation and shade modules. Publish one source-qualified HouseholdState with a central ForecastBundle and coordinated human advice. Retain state, actions and observed outcomes so models can learn useful cross-domain relationships through shared point-in-time features and chronological evaluation.

## Execute in order

Read `docs/superpowers/specs/2026-10-26-shared-household-state-design.md`, then `docs/architecture/household-state-contracts.md`, then `docs/superpowers/plans/2026-10-26-shared-household-state.md`. Follow S00–S22 with the dependencies and gates. Use test-first changes and small independently reviewable commits. Preserve concurrent work and actual selected immutable releases. Discover and extend equivalent existing owners instead of adding duplicate modules because a proposed filename differs.

First establish source/data ownership and parity without changing numerical selections. Capture phase/action evidence early. Migrate forecast consumers to one authority; then evaluate behavior-aware demand, charge-phase modeling and thermal/action features separately. Run bounded combined scenarios to produce consistent advice. Extend to 72 hours only where source/model support is demonstrated. Retire old operational writers after consumer parity and test rollback.

## Hard boundaries

No BMS/inverter setting change, no new equipment command or owner permission, no automatic shade/vent/load enablement, no freezer-off rule, and no hardware commissioning by inference. Preserve current actual alarms and manual/device-owner paths. Planning approval does not grant blanket unattended production deployment; obtain the documented install/policy/model gates through the existing approval workflow. Offline implementation and tests must not stall merely because a physical-action effect lacks evidence—deliver its truthful unsupported status.

Use the owner's 10% load cutoff and existing <=12% actual alarm as separate concepts. Reported 100% while ChargerStatus is absorption is valid; preserve phase, direction, completion and terminal energy separately. Do not create extra nominal capacity or guaranteed surplus. Normal cloudy-day behavior already omits discretionary loads; avoid counting those reductions twice.

All consumers use the selected state/bundle/scenario; none independently selects raw/calibrated weather/PV or trains on demand. Keep time, availability, source epoch, units and physical scope explicit. Suggested, requested, acknowledged and physically confirmed actions are different records. Do not turn correlations into qualified action effects or learned model outputs into measured labels.

## Evidence to deliver

Run all new and affected existing tests, numerical replay, supported UI geometry fixtures, fault and rollback cases. Provide the required `reports/shared-household-state/` artifacts and the complete requirements status, including failures, exclusions and missing evidence. Report any learning improvement against matched later baseline outcomes; retain a baseline when the candidate fails. Distinguish code implemented, package deployed, hardware commissioned, prediction qualified and action effects qualified.

The result must be a working shared architecture with evidence-backed learning capabilities—not merely a new wrapper over permanently independent forecast producers, and not a claim that every model became more accurate because inputs share a dictionary.
