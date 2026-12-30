# Outstanding work and evidence review

Use this guide to resume prior work without repeating a deployment or dropping
an unresolved requirement. For shared state and household decisions, follow the
[HOME prompt](earthship-solar/HOME-Earthship-Solar-Agent-Prompt.txt) and the
[Earthship master goal](earthship-solar/Earthship-Solar-Thermal-PV-and-Shades-Master-Goal.md).
The [engineering records](../operations/records/README.md) contain the original
designs, acceptance criteria, checklists and supporting evidence.

## Start here

The December 30, 2026 inventory preserved **259 unchecked entries**. Some
are umbrella goals, repeated follow-ups or snapshots from before later repairs.
Treat them as questions to reconcile. Do not interpret the count as 259
distinct defects or permission to reapply old releases.

| Workstream | Unchecked at migration | First review |
|---|---:|---|
| [Shared household state](../operations/records/shared-household-state/checklist.md#revision-4-acceptance-gates) | 242 | Use the [S00–S22 register](earthship-solar/shared-state-acceptance.md) to check remaining gaps against HOME. |
| [Related design notes](#additional-design-checklists) | 8 | Resolve the five source documents alongside the shared-state checklist. |
| [Post-upgrade storage work](../operations/records/complete-post-upgrade-repairs/checklist.md#scoped-shared-archive-capacity-recovery-november-14) | 8 | Check the two separate archive policies against later receipts. |
| [Audit item F03](../operations/records/fix-project-audit-findings-20261031/checklist.md) | 1 | Verify the maximum legacy backlog under its original limits. |

For each issue, check the currently selected release, relevant data period and
original acceptance test. Record the result, evidence link, date and remaining
gap in the owning document. Keep earlier observations intact. A source fix,
successful test, deployed version and successful natural run are separate facts.
A missing observation calls for verification, not a repeat cutover.

## Shared household state

Use the [revision 4 plan](../earthship-shared-state-plan-2026-10-26-v4/FULL_PLAN.md)
for the S00–S22 deliverables, Q01–Q34 invariants and G0–G7 gates. Its
[acceptance index](../operations/household-state-acceptance-index-20261102.md)
locates test candidates. Matching a test name alone cannot close a gate.

- **Ownership and recovery.** Compare the [December 29 selection review](../operations/household-state-consumers-20261220.md)
  and [recovery drill](../operations/household-recovery-drill-20261220.md)
  with the [production handoff](../operations/records/shared-household-state/checklist.md#2026-11-03-production-consumer-follow-through).
  Verify current readers, retained originals, safe fallback, archive health and
  paired rollback before retiring an older producer.
- **Weather and energy.** Review the [extended PV calculation](../operations/records/shared-household-state/extended-pv-backbone-design.md),
  [original forecast comparison](../operations/forecast-weather-comparison.md)
  and [multiday consumer evidence](../operations/household-state-multiday-consumers-outcomes-20261101.md)
  before adding new solar work. Reuse existing inputs and check common issue
  identity across loads, storage, thermal response and advice.
- **Forecast quality and action effects.** Compare original inputs and mature
  outcomes using the [hallway replay notes](../operations/hallway-origin-comparison.md)
  and [thermal action review](../operations/thermal-action-evidence-20261220.md).
  Keep open questions about learning, unsupported positions and physical
  effects separate from successful forecast publication.

### Additional design checklists

These entries occur outside the main checklist. Follow the links for the
original conditions and adjacent results.

| Record | Entries | What to establish |
|---|---:|---|
| [Load continuity](../operations/records/shared-household-state/admitted-load-kernel-continuity.md) | 3 | Writer selection, genuine preissue inputs and remaining qualification |
| [Elapsed storage grid](../operations/records/shared-household-state/elapsed-storage-grid.md) | 1 | Actual integration and recovery evidence |
| [Selection queries](../operations/records/shared-household-state/native-selection-bus-design.md) | 1 | Remaining revision 4 gates |
| [Input bindings](../operations/records/shared-household-state/qualified-input-bindings-design.md) | 1 | Independent thermal preparation and acceptance |
| [Weather coordinator](../operations/records/shared-household-state/weather-coordinator-runtime-boundary.md) | 2 | Numerical parity, original weather custody and independent preparation |

## Post-upgrade storage work

- **Shared archive, four entries.** The November 14 checklist records the
  earlier refusal, then reports that revision `31d6f8b` was deployed and
  naturally verified. Reconcile that later note with the private
  `archive-capacity-recovery-20261114.local` evidence and the
  [object](../operations/household-state-object-capacity-recovery-20261105.md)
  and [byte](../operations/household-state-byte-capacity-recovery-20261106.md)
  incidents. Do not reapply the original recovery settings from the checklist.
- **Calibrated forecast namespace, four entries.** The
  [separate November proposal](../operations/records/complete-post-upgrade-repairs/checklist.md#calibrated-forecast-namespace-recovery-november-14)
  discussed a 20,000-forecast limit. The [later paired policies](../operations/calibrated-energy-archive-policy.md)
  have different forecast and outcome ceilings. Verify which policy the
  actual writer, readers and scorer use, and confirm scheduled publication
  and retention. This review authorizes no quota change or archive deletion.

The [December 30 HOME review](../operations/home-solar-evidence.md) confirmed a later calibrated policy of 65,536 forecasts and 32,768 outcomes under 16 GiB. The shared archive has its own budget. Preserve both historical decisions and check natural maintenance and drain separately. The December 29 private handoff already contains all ten required files.

## Audit item F03

The [October 31 audit](../operations/audit-findings-repairs-20261031.md)
records ordinary slot recovery. The 256-entry old-model report still needs
evidence against the original 120-second limit. Retain the original inputs and
limits for any replay. Keep experimental candidates separate from deployed
behavior.

## Locate all unchecked entries

From the repository root, run the following command. It includes the design
notes and avoids creating a second editable copy of the checklists.

```sh
git grep -n -F -e '- [ ]' -- docs/operations/records
```
