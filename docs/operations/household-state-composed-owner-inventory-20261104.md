# Inventories under existing owner exclusion

The collector's owner-exclusion context now yields a live callable lease, rather
than an unscoped verification callback. Borrowing requires both the exact owner
lock and the supplied shared store's publication lock. A borrowed context cannot
unlock its parent, outlive it, switch stores or substitute a similarly shaped
object. The lease verifies the original lock identities throughout its lifetime.
It is not a serialized authority or collection permission.

Energy and thermal retention capture accept an optional `owner_exclusion`.
Ordinary callers still acquire their existing locks. A collector that already
holds those locks can explicitly borrow them, avoiding recursive `flock`
acquisition. The protected planner passes the same live lease to its optional
scorer captures. Original schemas, identities, bytes, assessed clocks and proof
outputs remain unchanged; tests compare held-lease and standalone proofs exactly.

Four separately bounded suites passed: 28 exclusion/reader/collection-view checks
in 1.62 seconds, 8 thermal retention checks in 41.13 seconds, 12 energy retention
checks in 32.74 seconds and 48 catalog/analytics checks in 1.80 seconds. The first
energy test attempt was admission-deferred; both reserving scopes were confirmed
terminal before retrying the same command. No resource limit was raised.

This makes analytics and scorer-root discovery composable within one exclusion
window. It does not qualify unlisted consumers, assign archive lifetimes, perform
numerical replay, or implement filesystem collection and recovery. The selected
production packages, fitted models and schedules remain unchanged.

## Live qualification

At 2026-11-04 00:53:48 UTC, the combined read-only inventory completed under
all three declared owner locks and the shared publication lock. The lease lasted
45.13 seconds within the unchanged 80-second work guard and 90-second managed
job bound (256 MiB minimum, 512 MiB preferred, 24 tasks). It bound all 587
analytics references, seven energy score revisions, five thermal revisions and
40 thermal query files. Both scorer proofs were revalidated before release.
The protected plan retained all 7,873 objects, with zero collection candidates.
The lease has ended; this is timestamped evidence, not continuing authority.

Evidence is retained at
`artifacts/shared-owner-inventory-20261104.local/attempt-3/VERIFICATION.json`
and its four byte-pinned proof files. The catalog was captured at 00:52:42 UTC
in `attempt-2`, copied without modification, and revalidated throughout the
coordinated operation. All four result file hashes were independently checked
after the process exited successfully.

The first attempt completed its catalog scan but encountered owner-lock
contention. The second acquired exclusion and captured the census, then refused
a nonprivate harness evidence directory. Both failed attempts remain intact.
The successful attempt used a new mode-0700 directory and retried only lock
entry before database capture, within the same deadline. No checks were relaxed,
no scheduled owner was stopped and no model or runtime package was selected.
