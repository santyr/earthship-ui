# What remains to finish shared household state

**December 30, 2026 · [Engineering review](../../audits/2026-12-30-shared-state-review.md) · [Master goal and execution order](Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md#9-execution-order-and-proof-of-completion)**

This register reconciles the [revision 4 requirements](../../earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md) with source at `f90916a` and dated operating records. Use it to choose the next proof to collect. The original plan defines the detailed invariants, examples and release gates. The [historical work inventory](../outstanding-work.md) preserves additional tasks. Keep those records intact. Do not infer a percentage complete from either checkboxes or filenames.

For each requirement, update the private `REQUIREMENTS_STATUS.json` on HOME and summarize material changes here. Keep separate fields for source revision, test and result, selected release, naturally observed receipt and interval, forecast qualification, action evidence and authority. Record the owning component, missing evidence, exact next check, date and rollback reference. Use explicit unknown, blocked or inapplicable with reason. Accept equivalent current implementations after proving their behavior. Do not resurrect old component names to satisfy an inventory.

**HOME check on December 30.** See the [current evidence](../../operations/home-solar-evidence.md) for the selected family, the distinct forecast issuer, service-level v6 compatibility, separate comfort preference, archive limits and readbacks. The ten prior files are present on HOME. Refresh them by reference. An isolated S15 evaluator test is insufficient to close S15–S17 in operation.

## January release review

Read the [updated release decisions](../../operations/home-solar-evidence.md#january-review-for-the-household) alongside the December task inventory. Preserve the original audit as a dated baseline. The current checks extend it in four areas.

- **Read-only delivery** has separate installation and natural readback evidence for the current producer. Simulated publication failure, observer restart and loss of one forecast component have different tests. Neither the browser nor a projection chooses another producer.
- **Calculation and archival** have a shared solar resource and an original-identity check through both outcome readers in isolation. One earlier archive verifier could recognize the outer weather record and miss an input dependency. Keep the newer writer unselected until forward and reverse compatibility cover every reader.
- **Learning and advice** retain the current reference. The [winter comparisons](evaluation-record.md#winter-findings-for-model-selection) include unfavorable outcomes. The original decision stories cover reversals, contradictory plans, source timing, recovery and changed behavior with controlled fixtures. They do not prove a household response to an intervention.
- **Retirement** remains open. A configured caller or an unresolved observation window warrants keeping the adapter. Preserve versioned originals, local handoff records and the independent protection owners.

## Work by original task

The Q column maps every original invariant to its tasks. Q31 applies to all 23 rows and forbids new automatic equipment operation or settings changes. These records document past checks. Reconfirm live status on HOME.

| Task | Evidence available | Remaining acceptance test | Q |
|---|---|---|---|
| S00 baseline | [December ownership](../../operations/household-state-consumers-20261220.md) matched 22 roles | Refresh active builds, model selections, local changes, resource budgets, telemetry owners and recovery references on HOME. | 01, 15, 28–29, 34 |
| S01 contracts | [State definitions](../../operations/household-state.md) and typed inputs | Trace one value per source, its units, scope, available time, support, mapping epoch and expiry to actual public fields. Exercise unknowns. | 01–03, 12, 32 |
| S02 bindings | [Thermal inventory](../../operations/thermal-action-evidence-20261220.md) separates logical slots and physical states | Verify each live adapter once. Reject preview, command echoes, duplicate packets, changed bindings and stale feedback as fresh physical evidence. | 01–03, 12, 24 |
| S03 history | [Append-only history](../../operations/household-state-history.md) | Replay an event reported late, its correction and a policy change before and after knowledge time. Verify retention through scoring and recovery. | 02–04, 12, 23–24, 28 |
| S04 charge | [Phase diagnostic](../../operations/household-state-charge-experiment.md) | Reconcile phase, signed terminal power, gauge, limits and clocks on a fresh finishing episode, a fault and a gap. Exercise the independent measured alarm. | 13–15 |
| S05 read model | [Snapshot binding](../../operations/forecast-snapshot-binding.md) | Restart with stale facts, missing thermal and a newer live SoC. Keep original forecast identity and observation age. Reject corrupt roots. | 05–06, 10–12, 30, 32 |
| S06 selection | [Weather ownership](../../operations/household-state-weather-owner.md) | Record the actual selected owner per product, interval, horizon and fallback. Prove a mid-cycle profile change cannot mix selections. | 07, 12, 25, 29 |
| S07 calculation | [Selected component graph](../../operations/household-state-selected-graph.md) | Instrument real work across both surfaces, altered demand, bank and shade cases. Check one calculation per dependency key, independent replay and interval conservation. | 07–09, 12, 16, 25, 27, 29 |
| S08 publication | [Recovery drills](../../operations/household-recovery-drill-20261220.md) | Force a deadline, racing writer, restart and failed extension. Verify only confirmed complete generations can be selected, including explicitly partial products. | 06–08, 10–12, 25, 27–29 |
| S09 consumers | [Presentation migration](../../operations/server-presentation-calculation-migration.md) | Trace matching and skipped generations through all readers. Disconnect the forecast path, verify live measurements and alarms, check read-only network traffic. | 05–07, 11–12, 26–27, 29, 32 |
| S10 features | [Model snapshot](../../operations/household-model-snapshot.md) and feature tests | Use late labels, telemetry corrections and mixed epochs to prove training and serving agree at the same cutoff. Freeze preprocessing inside each fold. | 03–04, 20, 23, 29 |
| S11 experiments | [Comparison rules](../../operations/household-comparison-policy.md) | Verify an independently retained policy predates holdout access. Report unmatched mature targets, blocked episodes, both tails and costs. | 04, 20–23, 29, 33 |
| S12 demand | [December study](../../operations/household-demand-20261220.md) | Test cloudy routines and extra savings on independent days. Include rebound, cumulative bias and approved task attribution. | 17, 21–23, 29, 33 |
| S13 thermal effects | [Hallway comparison](../../operations/hallway-curve-comparison.md) | Compare unchanged and refitted forcing on identical episodes. Keep fan, opening and shade effects conditional pending verified exposure and confounder checks. | 18–19, 21–24, 29, 33 |
| S14 storage | [Multiday outcomes](../../operations/multiday-outcomes-20261223.md) | Preserve the forward test. Compare limits, phase and terminal balance by bank epoch, including days with curtailed capture. | 13–14, 21–22, 29, 33 |
| S15 scenarios | [Evaluator](../../operations/household-state-scenario-coupling.md) tested in isolation | Connect an unchanged schedule and a distinct child through the actual worker, retained originals and downstream readers. Prove coupled consumption or withhold. | 17–19, 22 |
| S16 coordination | [Baseline rollout](../../operations/household-state-advice-rollout-20261101.md) and [arbitration](../../operations/household-state-advice-arbitration.md) | Exercise conflicting comfort and power proposals with fresh policy and capability evidence. Force override, low SoC, expired evidence and refusal. | 13, 15–19, 22 |
| S17 advice UI | [Original advice replay](../../operations/household-state-advice-custody.md) | Match the comparison, reason, effect range, expiry and review time to the actual view. Preserve requested, observed and simulated distinctions across reconnect. | 03, 13, 17, 19, 22, 24, 26–27, 32 |
| S18 multiday | [Extended receipts](../../operations/household-state-multiday-cycle-receipts-20261101.md) and dated scores | Qualify each lead separately. Show earliest crossing, minimum, unmet load and later recovery, with exact daylight-saving boundaries and partial support. | 09, 13, 16, 25 |
| S19 OpenHAB | [Rule inventory](../../operations/household-state-rule-inventory-20261101.md) and December readback | Recheck all rule and MainUI consumers, their lag and fallback. Prove independent protections still work during forecast loss. | 26–27, 32 |
| S20 monitoring | [Worker accounting](../../operations/household-worker-accounting.md) | Close missing process scopes, compare cost against the same work and report valid seconds, failures, expiry, delivery, drift, archive runway and scoring lag per product. | 05, 08, 21, 23, 28, 33–34 |
| S21 retirement | [Eight legacy surfaces](../../operations/household-state-consumers-20261220.json) | Resolve each caller or document a bounded compatibility read and revisit condition. Rehearse sole-writer reversal. Keep old receipt interpreters. | 01, 05, 07–08, 10, 26, 28, 30, 34 |
| S22 handoff | [Historical rollout](../../operations/household-state-rollout-2026-10-31.md) and later repairs | Run the full release matrix on the chosen pair, including rollback, real readback, maturing scores, control isolation and evidence review. | 05, 10, 15, 22, 28–30, 33–34 |

## Experiments and end-to-end stories

| Hypothesis | Disposition and evidence that could change it |
|---|---|
| H01 demand behavior | Mixed results. Require observed behavior, independent cloudy targets, matched energy and lower downside risk before changing selection. |
| H02 openings and fans | Missing verified episodes. Pair actual opening duration and fan power with both temperatures and AC energy. |
| H03 shade response | No supported action benefit in the reviewed records. Require verified position, exposure, room or hallway scope, season and an adequate comparison. |
| H04 charger phase | Useful diagnostic. [Recorded terminal energy](../../operations/household-state-charge-experiment.md) during displayed 100% does not determine usable capacity. Test capture and later discharge separately. |
| H05 passive cooling and fan demand | Unproven. Require paired comfort outcomes and later measured fan use with simultaneous changes accounted for. |
| H06 age and epochs | [Earlier candidate lost](../../operations/household-state-rollout-2026-10-31.md). Keep age and epoch checks for validity. Any predictive claim needs new prospective support. |

Run the [ten original stories](../../earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md#2-end-to-end-fixture-stories) through the applicable integrated paths. Save the issued records, projected state, refusal reason and observed or synthetic outcome for each. Include the negative assertions.

- **A–C** cover finishing charge, first cutoff before recovery and conservation already present in ordinary demand.
- **D–F** cover contradictory fan plans, unknown physical shade state despite preview and a newer snapshot invalidating advice without rewriting a forecast.
- **G–J** cover knowledge leakage, partial publication and races, calendar and horizon mismatch, and household response altering the measured outcome.

## Release decisions

| Gate | December assessment | Required before advancing |
|---|---|---|
| G0 scope | Dated inventory | Reconfirm the active owner map and protected settings before production changes. |
| G1 evidence | Working state and history, incomplete physical coverage | Prove clocks, unknowns, replay and charge semantics for each admitted source. |
| G2 parity | Strong single-issue evidence, common radiation reuse unproven | Match unchanged numerical outputs and parent IDs, show resource counts and survive failures. |
| G3 read-only | Prior deployments observed, new comparison pending | Pass both screen sizes and readback on the approved release, with no command traffic. |
| G4 learning | Mixed by target and lead | Apply the frozen rule independently. A documented loss keeps the incumbent. |
| G5 advice | Baseline and inhibitions evidenced | Require approved policy, complete paired effects, constraints and understandable human review for each actionable proposal. |
| G6 extended | Projections and scores exist | Require lead-specific coverage, qualifying episodes and threshold support before reassurance. |
| G7 retirement | Partial inventory and recovery evidence | Account for every reader, one-owner rollback, private artifacts and remaining limitations. |

Regenerate the [acceptance index](../../operations/household-state-acceptance-index-20261102.md) with `python scripts/audit-shared-state-acceptance.py --output <private-path>`. At this revision 89 of 107 proposed Python test names matched exactly. For the other 18, inspect S05 (3), S07 (5), S08 (3), S10 (6) and S18 (1). Map assertions and execution evidence or add the missing behavioral check. For example, the longer `test_bright_interval_recovers_storage_without_erasing_prior_cutoff` tests a stronger S18 condition. A name match by itself proves no acceptance result.

Reconcile the ten [required handoff artifacts](../../earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md#required-implementation-handoff-artifacts) in the existing private `reports/shared-household-state/` location. Reuse records by reference. Include the report, owner map, requirements status, contracts, scenarios, model decisions, resource comparison, test results, migration and rollback, and reviewer handoff. Keep raw telemetry, receipts, private mappings and precise location off GitHub. Publish only redacted evidence summaries. An accepted software result can coexist with an open seasonal test or uncommissioned hardware.
