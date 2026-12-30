# Native shared-graph rollout preparation

This checkout starts from the exact selected native source commit
`0ac41b8bea9ff99298d52c8895bfdbbb156439ce`. All 476 deployed source-file hashes
matched before the overlay. Reviewed graph and immutable-context changes come
from shared-state integration source `e1e6b58` (including `08d7ea7`).

The native package adds only `household/forecast_compute.py`,
`household/forecast_graph.py` and their clock-contract dependency
`household/state_fields.py`, giving 479 source files within the unchanged
480-file limit. Protected fitted-model and native-runtime source hashes are
unchanged. Model parameters, verification receipts, clocks, service limits,
physical configuration and equipment permissions are not changed by this
source integration. The optional separate shadow-publisher hook remains in the
full integration branch; the operational shared-state publisher remains the
selected component worker.

Thirty-six focused graph, weather/planner and native-cycle checks passed in this
checkout after normalizing its fresh checkout file modes to satisfy the existing
source verifier. The main integration branch separately retains 92 broader
checks and seven-output exact retained-data parity evidence. Source verification
is distinct from staging, activation, natural operation and model qualification.

The [full shared-state plan](records/shared-household-state/checklist.md) remains in scope. This
checkout is a focused deployable native authority, not a replacement or reduced
scope for the full S00–S22 plan.

## Source-only activation contract

The generic training activator expects advancing training coverage. It is not
used to manufacture a newer training date for a source-only release.
`household_native_source_upgrade.py` instead composes the existing trusted-run
lock, external reservation, capped qualifier, next-issue geometry guard and
owned five-file handoff. It requires identical model/runtime/fit references,
original verification receipt and forecast configuration bytes before and after
quiescence. The ordinary training advancement gate is unchanged.

This adds one runtime module, bringing the focused source package to the exact
existing 480-file bound. Eight invariant checks plus the existing reservation
suite passed (52 checks), followed by 11 source-invariant/native-graph checks.

Initial administrative staging outside learner state was refused by the trusted
activation lock before any family change. Its external cleanup encountered a
busy serving lock; verified operator reconciliation restored only its originally
active score timer after proving both owners terminal and all source/family/unit
and timer identities unchanged. Original status and explicit reconciliation
proof remain private. All three native timers returned active. Restaging uses
the trusted learner-state directory. Capped runtime qualification passed.
The training-only activation attempt then restored the prior family/timers;
the source-only adapter preserves that training gate rather than bypassing it.

## Activated source and natural readback

The native family now selects source-only package `b255d5ac31b83d222eafd1df6c67d688e79f4793`
at `/home/sat/.local/state/earthship-weather/audit-rollout-8f3747-20261020-native/native-state/shared-graph-20261031-b255d5a/final`,
deployment pin `c28c60a7da8ff31ef1334563d8e6ea743cf3774a90136b5459d26595830237a0`.
The exact 480-source package passed the original capped qualifier and owned
family handoff at 21:57 UTC. Effective native definitions were verified, the
existing preparer enablement was preserved and external reservation cleanup
completed in `restored` state. Model artifact/runtime, fit evidence, verification
receipt and forecast configuration bytes are unchanged. All 30 historical score
stages remain available. No old writer was retired in this operation.

The first natural 22:00:15 UTC issue produced the confirmed component receipt
and nine shared products. Shared SoC matches the confirmed receipt exactly; PV
sum matches within 1e-9 kWh. The shared journal retained 48 events and the HTTP
200 response matched committed state. Native forecast, native scoring and
calibrated scoring all completed successfully. This verifies operation and
source lineage, not new accuracy or physical effects. The component publisher
remains immutable `4f6595e`; UI remains `1ab31ce577ed` without restart.

The existing six-hourly retraining service now imports from the frozen, clean
`shared-native-graph-20261031` checkout at `b255d5a`, so its next ordinary package
keeps the graph integration. Only source paths changed: configuration, cadence,
resource arguments, service memory/swap/task/CPU/timeout properties and native
activation retry budget were preserved. No training run or failure-counter
reset was requested by this source update. Actual future retraining remains a
separate observation; the service points at the intended source now.

Private manifests, all staged attempts, original refused/failed-attempt evidence,
verified operator score-timer reconciliation, successful source-only transaction,
retraining-source readback and natural-publication proof are retained under
`artifacts/shared-native-graph-20261031.local/`. The original dirty checkout's
HEAD, status bytes and index were verified unchanged. Source publication to a
remote has not occurred.

Full S00–S22 work remains, including complete common-cycle ownership, daily PV
and longer horizons, remaining consumers/feature/outcome pipelines, hypothesis
qualification, scenarios/advice, monitoring, retention and retirement. A complete
native source reverse-rollout rehearsal remains part of S22; successful failure
restoration and forward activation do not substitute for that acceptance.

Final source readback confirmed the deployed native checkout remains clean at
`b255d5a`, with unchanged model artifact/runtime, original fit references and
verification receipt. The copied source-only adapter's eight invariant checks
also pass in the complete integration branch. Both normal downstream scoring
services succeeded after activation, and serving/preparer/retraining timers
remain active. This evidence does not claim execution of the next retraining
run or completion of reverse-rollout qualification.

### Denver learner calendar, December 23, 2026

The six-hour timer targets 00:52:30, 06:52:30, 12:52:30 and 18:52:30
in America/Denver. The 150-second shift moves the initial training work
past the usual overlap between the five-minute energy publication and
scoring jobs. AccuracySec limits timer coalescing. Actual dispatch still
depends on the host and admission checks. Persistent catch-up stays on.

Three of four first attempts after the diagnostic release reported
pool_budget while both jobs were active. The four score jobs completed
108 to 124 seconds after the old slot. The shifted schedule is a trial.
Compare the original admission code, retry count, selected training
cutoff, activation receipt and subsequent OpenHAB forecast. Do not infer
the cause of a refusal from a later available-memory reading.

Apply the tracked timer only while the learner is idle and outside the
scheduled window. Preserve the startup readiness drop-in. Reload the user
manager, check the effective next calendar event and ensure no unexpected
learner start. Roll back with the retained pre-change timer and the same
checks. Neither operation requires launching a training run.

Before installing a changed persistent calendar, determine its most recent
elapsed slot in Denver time. Check both LastTriggerUSec and the user
manager's persistent timer stamp. If either precedes that slot, a reload
can immediately launch a catch-up even when the learner is idle. In that
case wait until the learner records a trigger covering that slot, or arrange
for an attended catch-up. Do not edit the stamp. The first December 23
reload caused one catch-up at 08:42:14 MST. Both profiles were current
and no fit ran. The original calendar was restored and the second reload
left that trigger unchanged with the next start at 12:52:30 MST.
