# Complete reload verification scope

This release extends unselected diagnostic package `a81a8ba` with installer
verification reuse through the complete coordinated reload. The previous live
attempt restored selected `933649c` after the unchanged geometry deadline was
exceeded in the final effective-family history read.

Historical verification now shares one invocation across initial handoff reads,
file installation and effective checks. The original cold pass before reload
remains, and a mandatory cold pass after effective checks/preparer enablement
runs inside the existing rollback boundary. Standalone file installation keeps
its original scope. Current stages, manifests, config, writer pairing, deadlines,
resource caps and retry policy remain unchanged. No predictions are cached.

Isolated qualification used supported Python 3.12 through the original managed
256–512 MiB/24-task/90-second profile with one numerical thread:

- 53 installer/lifecycle/dispatch tests passed in 52.61 seconds, peak 225,611,776
  bytes, no memory or task-limit events.
- 91 source-upgrade/serving-upgrade/handoff tests passed in 71.68 seconds, peak
  266,997,760 bytes, no memory or task-limit events.

New composition regressions cover cold checks before reload and completion,
historical source changes after reload, exact original-file rollback, preparer
lease undo, schedule restoration and invocation isolation. Detailed logs and
cgroup results are retained in
`artifacts/shared-reload-scope-20261104.local/`.

No fit, equipment action or production activation occurred in qualification.
Closed staging, real family timing, paired activation, effective learner child
binding and natural thermal/learner verification remain separate requirements.
The full shared-state plan is not complete.
