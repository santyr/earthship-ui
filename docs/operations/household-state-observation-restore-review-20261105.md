# Original observation definitions during recovery

Partial runtime review reproduced a gap before any family handoff had begun.
Recovery could close a preparing attempt or resume paused timers after checking
original files and trigger state, without revalidating effective observation
service definitions. The admitted post-install verification only runs once a
new family has been recorded. A changed original command/CPU limit or a cached
service in an originally absent namespace could therefore escape this path.

This is a source-contract result using private fixtures, not evidence that such
an actor or change existed on the host.

## Correction and unchanged gates

When no new family has been recorded, recovery now calls the existing initial
observation ownership validator before closing or restoring the old state.
It calls it again inside the serving lock immediately before the timer restart
loop. Thus a change while acquiring the lock cannot reuse an earlier proof.
Absent originals remain absent; existing original files and effective commands,
resources, fragments, timer/path definitions must match their pinned schedule.

The original helper is unchanged. Completed handoffs retain their existing
admitted effective verification, reload, target/source/domain/dependency and
timer-epoch checks. The new checks grant no authority to stop, adopt or repair
a foreign actor. Refusal retains reconciliation rather than restarting timers
or reporting the old state as restored.

## Evidence

All **16 new cases fail before correction**. Private subprocesses cover preparing
and reserved states, original commands/CPU limits, cached services during first
enablement, and changes injected at serving-lock acquisition. They check that
lost ownership does not mutate any timer or close recovery successfully.

After correction **267 distinct cases pass**, with no failures or skips:
92 restoration/initial/unmanaged/observation lifecycle cases, 82 ordinary native
reservation/manager/capture cases and 93 installation/source/handoff cases.
The groups finish in 41.61, 57.51 and 55.94 seconds under unchanged 256-MiB
minimum/512-MiB preferred admission, 24 tasks and 90-second scopes. Direct pytest
reports do not retain cgroup peak/event samples; no new measurement is claimed.

No live recovery, reservation, timer restart, installation, model selection,
Item update or equipment action is attempted. The prior read-only host checks
of the unchanged initial helper remain separately dated evidence; they are not
relabeled as a live recovery test.

The verifier binds the original recovery AST exactly to all three retained
staged roles and checks their complete lifecycle source hashes. The review
decision remains **SOURCE_CORRECTION_REQUIRED**. Existing immutable packages
and their original test/preflight evidence are unchanged; they do not acquire
the new recovery calls or the previous review corrections.

Evidence: `artifacts/shared-observation-restore-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`f3cb23289dad12ce3d0f2a3ad0e1d9f90790685ee8d1043853202201a207c85b`.
It binds terminal JUnit/logs, source/test bytes, exact affected roles and unchanged
main/original checkout status/index fingerprints. Complete runtime review,
coherent corrected packaging, approved descriptors, real paired-owner recovery
and natural cadence remain open under the original full-plan scope.
