# Initial observation ownership review

Runtime review reproduced two gaps in the managed reservation entry. First
enablement could accept a cached observer with no installed source file.
For an existing schedule, matching source files and a pinned schedule did not
prove that the manager's effective commands, limits, timer or path matched
those originals before timer pauses began. The later inactive-install checks
were too late to establish this initial ownership precondition.

This is source/fixture evidence, not an observed host incident. It extends the
earlier unmanaged-namespace correction; complete runtime review remains open.

## Correction

The new `_initial_observations` boundary runs before reservation artifacts are
created, at external-watch entry before status creation, and again before arming.
An ordinary unmanaged request retains the strict absent-namespace check.
A managed request with no previous schedule must prove the same absence; first
enablement cannot adopt an already loaded actor.

When a previous schedule exists, the boundary binds its manifest to the exact
previous native family, matches all four installed file hashes, and calls the
existing pure effective-definition validator. This checks fragments/drop-ins,
service commands/resources/timeouts/restart, timer cadence and readiness path.
It rechecks manifest/source bytes and installed file identities after those
reads. It does not require already-running owned workers to stop during
discovery: the existing bounded drain and later inactive installation gates
remain separate and unchanged.

## Reproduction and regression results

All **18 new cases fail before correction** at the actual watch entry in private
subprocesses: cached units during first enablement, and foreign drop-ins,
fragments, service commands/CPU limits, timer calendar or readiness path for an
existing schedule. They require refusal before status creation or timer mutation.
Numerical and manager-facing operations remain explicitly doubled.

After correction **251 distinct cases pass**, with no failures or skips:

| Group | Passing cases |
| --- | ---: |
| New initial ownership, existing unmanaged checks and observation lifecycle | 76 |
| Native reservation, manager and capture lifecycle | 82 |
| Installation, source observation transitions and v5 handoff | 93 |

The ordinary, first-enable, existing managed and removal/recovery paths remain
covered. Existing fixture bodies and production assertions are unchanged; this
turn adds only the initial-definition test file and production boundary.
Tests use the original 256-MiB minimum/512-MiB preferred admission, 24 tasks and
90-second scopes. Final groups finish in 31.66, 57.54 and 56.57 seconds.
Direct pytest reports do not retain cgroup peak/event samples, so no new peak or
zero-limit-event measurement is claimed.

## Read-only host and exact candidate scope

A separate host probe runs the initial gate for ordinary and first-enable modes
against the current empty installed namespace. It performs eight real definition
reads, taking 0.034 and 0.033 seconds respectively. All definitions are
absent/inactive with no fragment or drop-ins. Native selection is unchanged;
no reservation, manager mutation or trigger is created. This does not qualify
an actual installed schedule's migration or full-manager performance.

`REVIEW_FINDING.private.json` binds all three existing staged roles to their
original lifecycle source hashes. Their constructor/watch ASTs and managed
bypass match the source used for reproduction. The previous unmanaged fix means
whole-file hashes differ from the current pre-fix checkout; the verifier checks
the relevant ASTs explicitly rather than transferring whole-file equivalence.
The decision remains **SOURCE_CORRECTION_REQUIRED**, with no runtime approval.

Evidence: `artifacts/shared-initial-observation-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`fda31ce0a067f3232a46b9e85768e3f737c335f0b189e4760d88ac334227cb40`.
It retains terminal results, exact source/test/report hashes, the bound finding,
read-only observations and preserved main/original checkout fingerprints.

Existing immutable packages and installed state remain unchanged. No model,
clock, original receipt, Item/persistence history or equipment authority changes.
Finish remaining runtime review before producing the next coherent corrected
forward/fallback/recovery package. Reviewed descriptors, actual paired owner
lifecycle, effective readback, natural cadence and wider plan acceptance remain
open; these checks do not complete those gates.
