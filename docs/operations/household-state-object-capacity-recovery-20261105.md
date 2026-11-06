# Shared archive object-capacity recovery

The archive reached its aggregate object limit and stopped admitting new
forecast custody. At 2026-11-06 04:24 UTC it held 16,384 objects and
3,557,651,231 bytes. The 4 GiB byte quota still had 737,316,065 bytes free;
filesystem free space was approximately 1.36 TB. A separate read-only check
through the actual selected runtime refused reservation for one more object.
The last shared forecast expired at 01:20:15 UTC, and scheduled forecast
services were repeatedly failing. The current pointer was not renewed.

## Source repair and measured bounds

Recovery revision `c03a180` starts from the exact selected `4c16de3` source.
Only three production files change. A new `MAX_ARCHIVE_OBJECTS=32768` controls
aggregate serving inventory and its health report. `MAX_OBJECTS=16384` still
controls directories, history, graphs and local retention plans. Default and
installed byte quotas, disk reserve, model/admission clocks, resource and
equipment authority remain unchanged. Originals are preserved.

The initial global-bound prototype widened planner admission; two existing
partition tests caught this. The final implementation separates the bounds.
An initial collection failure lacked the existing weather fixture import path;
the next run exposed group-writable files in the new checkout. Only that isolated
checkout's write bits were normalized, preserving bytes and executable bits.
All failed logs remain available.

The final affected source scope passes **146 checks** in 48.23 seconds. The
immutable namespace passes the same **146 checks** in 47.97 seconds, with all
588 source hashes rechecked and production imports verified in the stage.
The first cold wrapper incorrectly classified the existing `learning_fixtures`
test helper as a production leak after a passing body. Its failed wrapper and
JUnit report remain. A separate corrected wrapper pins that exact helper and
passes its closing checks; no test assertion or production source changes.

The actual aggregate-only candidate scans 32,768 disposable entries across two
directories in 0.123 seconds. Its cgroup peak is 132,878,336 bytes, with zero
memory/task-limit events. Reserve/overflow and the original directory refusal
pass. This is inventory metadata cost, not arbitrary model/catalog workload
qualification. The cold scope peaks at 210,964,480 bytes with zero such events.
The earlier prototype benchmark is retained separately.

## Immutable packages and runtime metadata

Preview deployment:
`eaa9519f8c4df749a33039fe6e66810ce9ff57f5813e1b8bfaab8c91036adf54`.
Operational deployment:
`0af36ea2028497255c0a0b9960b57acf904924f821578f70553144082699d43c`.

Both contain the identical 588-source manifest, original native artifact,
configuration, verification receipt and protected/runtime maps, with 62 history
references. The operational package is in the trusted learner state namespace;
the preview remains immutable. No activation path guard is relaxed.

The actual component owner verifies its runtime-only updated profile. Every
other model/profile field remains intact. Weather and conditioning descriptors
and their original reviews remain byte-identical; their runtime closures do not
change. Review attribution is Codex source review, scoped to these exact three
capacity files. No numerical admission or predictive claim is issued.

Normal admitted preflights pass in 6.292 seconds for preview and 6.279 seconds
for operational, under the original 8-second worker/10-second leaf, 256 MiB and
24 tasks. The prepared writer plan uses its actual compiled source root, which
differs in path from the current retrained native stage but matches all 588
source hashes. The first wrapper's path assumption refused before writing its
plan; the corrected wrapper proves this equality before producing exact
forward/reverse bytes.

## Deployment

At 04:58:10 UTC the existing guarded paired handoff completes and verifies the
effective native family. The writer path is active; native daily and external
owner entry points move to the clean recovery worktree by source-path-only
replacements. Their effective resource properties remain unchanged. The scoring
timer is temporarily paused/drained and restored to its exact original definition
and active state. The native model remains unchanged, no learner is manually
started, and no equipment command is introduced.

The admitted coordinator records a 243,675,136-byte peak and zero memory/task
limit events. The containing 1 GiB allowance retains the existing pool, host
reserve, child admission and no-swap guards. Installed serving/resource limits
remain unchanged.

The first subsequent genuine scheduled capture at 04:59:18 UTC completes
successfully. The 05:00:10 UTC writer publishes state
`95e03ab9289ec99decd256b5aa275ac473e693ad63774023510b1ceed822d08b`
at 05:00:57 UTC, with original forecast validity through 05:15:15 UTC. Actual
models execute and publication is confirmed. OpenHAB projection readback
confirms that exact state at 05:01:07 UTC.

The actual served UI passes Home and Weather checks at 1280 and 1340 pixels:
ten daily cards, matching selected bundle/issue, 13 available hourly wind values
on Weather, correct wind/rain/icon presentation and detail geometry. There are
no page errors, overflow, mutations or external requests. The naturally selected
forecast has no windy daily periods; the browser verifies absent badges against
those actual values rather than injecting telemetry. Earlier threshold tests
retain the windy-case coverage. The daily-PV API returns HTTP 200. Browser peak
is 324,775,936 bytes and 75 tasks, with zero memory/task-limit events.

The first natural publication's dated archive health reports 16,408 objects
and 3,563,474,933 bytes, with 16,360 aggregate object slots and 731,492,363 bytes
remaining. This is finite headroom, not sustained-retention qualification.
A subsequent scheduled capture and its 05:05:10 UTC writer also succeed. The
second state, `d4400187fe4bca86009279b3ec66049ce42bb7a0881985c3c56df27f701964de`,
publishes at 05:06:03 UTC with the original 05:05:15 forecast origin and validity
through 05:20:15 UTC. Its projection readback is confirmed separately.
The first closing read-only audit correctly refuses publication lock contention
during that invocation; its failed log remains separate. After terminal writer
success, the closing seal passes, rechecking source/model/selection, current
forecast validity, timer definition, all referenced evidence and both original
dirty-checkout/index fingerprints.

The dated closing inventory is 16,431 objects and 3,569,316,846 bytes. The
observed interval between the two completed publications adds 23 objects and
5,841,913 bytes. One interval does not establish a sustained rate. The byte quota
still has 725,650,450 bytes remaining; dependency-aware retention is the next
priority, before any additional observation scheduling.

The sealed operational `QUALIFICATION.private.json` SHA-256 is
`f6936487bc26e197bdcb642be5b44d5d0f8205d5bca84570c7caf8340884c420`.
`SECOND_NATURAL.private.json` separately retains the second publication and
projection evidence without changing that seal.

## Remaining shared-state work

This finite extension supplies serving headroom. Complete live consumer roots,
approved lifetimes, dependency-aware collection/recovery, sustained capacity and
the full original revision-4 gates remain required. No observation schedule is
enabled. The reviewed 619-source observation chain retains its original sealed
qualification, but its expected incumbent and old aggregate limit now need
fresh reconciliation before any operational selection. Do not rewrite its
manifests or transfer its dated selection readback to this recovery.

Evidence roots:
`artifacts/shared-observation-capacity-20261105.local/` and
`artifacts/shared-object-capacity-recovery-release-20261105.local/`.
