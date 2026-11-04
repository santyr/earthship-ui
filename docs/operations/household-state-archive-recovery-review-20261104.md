# Archive recovery ready for operational approval

Production remains on native/writer source `9dc0a1d698ad0971203168ecc769c2cf590f3f12`
with its original 2 GiB shared-archive budget. The archive incident remains
unresolved. This review does not close any S00–S22 acceptance gate.

## Concrete candidate

Minimal signed source `4c16de3428ba3aad2975d5abd0979379cb34def1` starts from
the deployed source and includes only the root-confirmation and explicit
storage-capacity patches. The broader integration candidate `b6ddd67` was
staged but superseded for this recovery; it remains unselected.

The immutable candidate stage is:

`/home/sat/.local/state/earthship-weather/audit-rollout-8f3747-20261020-native/native-state/shared-native-complete-4c16de3-20261104T161403Z/final`

Its deployment SHA-256 is
`17062ce2803e819b1de689df751b49f1beb96502d26348533dab40be4fab6464`.
All 588 packaged sources were verified. Staging preserved the exact fitted
model, its runtime, verification receipt, native originals and forecast
configuration bytes. Two historical selections no longer needed by the assessed
dispatch consumers were omitted from the new reference list only after the existing dependency assessment;
all original stage/archive files remain intact and 62 historical references
remain in the candidate dispatch.

Evidence directory:
`artifacts/shared-archive-recovery-release-20261104-v2.local/`.

- `RUNTIME_CONTEXT_REVIEW.json`: seven component runtime-file hashes change;
  no added/removed runtime modules, fitted-profile field changes, weather model
  changes or conditioning descriptor changes. A matching component profile and
  proposed common-capture configuration are prepared but unselected.
- `PAIRED_WRITER_PLAN.json` and `writer-{before,planned}.conf`: only paired
  source paths/revision, matching runtime profile/path and explicit shared
  archive bytes change. Reversing those substitutions reproduces original
  installed bytes exactly.
- `ENTRY_POINT_PLAN.json` and learner/owner before/planned files: only the
  numerical source root changes in WorkingDirectory/PYTHONPATH. The approved
  outer learner launcher, bounded admission wait and all resource limits remain.

## Verification

Cold checks with the selected immutable analytics dependency passed 154
metadata/configuration/publication tests and 30 preparation/recovery tests.
The earlier broad integration source also passed 57 affected checkpoint,
retained-input and numerical-original checks; this is separate source evidence.

Closed-stage suites passed 163 recovery checks and 100 handoff checks.
They verified actual imports from the immutable stage and rehashed every
packaged source afterward. Both reported zero memory/task-limit events.
The unchanged history policy/refresher has a byte-pinned inherited qualification;
the new staging operation produced its own fresh dependency assessment.

The safe read-only old/new family verification completed eight verification
steps in 18.96 seconds, including two cold dispatch passes. Repeated report
hashes matched, with no numerical execution, reservation, activation child,
selection or service/configuration change. Its resource report recorded zero
limit events. Evidence is under `reserved-selected-family-rehearsal/` in
`REAL_FAMILY_SCOPE_BENCHMARK.json`.

## Required approval and remaining gate

The requested budget exception is **2 GiB to 4 GiB for the same shared archive**,
selected in both common-capture configuration and paired writer argument.
Object count stays 16,384. RAM, CPU/task/time limits, models, clocks, timers,
actuation permissions and all original evidence stay intact. The extra bytes
are temporary headroom, not completion of dependency-aware retention.

Automatic approval review rejected the guarded full-controller rehearsal:
although it does not select the candidate, the native reservation temporarily
quiesces production services and invokes the activation owner. That rejected
command did not start. Its process-start failure is recorded in
`REHEARSAL_APPROVAL_REJECTION.json`. The read-only verification above was a
separate safer follow-up, not an indirect execution of the rejected operation.

Explicit approval is needed to run that guarded rehearsal and, **only after it
passes**, perform the coordinated source/budget rollout. Temporary forecast and
scoring service quiescence is the operational risk. The original native
reservation/recovery owner must restore the incumbent if rehearsal fails.
Do not bypass the review, reset learner failures, manually fit a model, remove
archive originals, or weaken gates to obtain a passing rollout.

After rollout, verify a natural newly issued numerical state, retained-input
and replay custody, actual whole-root marker, matching OpenHAB projection,
unexpired daily API and unchanged models/resource limits. Recheck byte and
object headroom. Once usage exceeds 2 GiB, returning to the old byte quota can
stop publication; rollback cannot delete evidence to avoid that consequence.
