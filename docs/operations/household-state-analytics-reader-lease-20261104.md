# Analytics reader lease

The analytics snapshot entrypoint now takes a shared lease on the existing
`publication.lock` before reading the current state and keeps it until its
database connection has committed, rolled back or closed. Dry-run acquisition
also uses the lease. The unchanged legacy acquisition path uses no shared-store
lease. Contention refuses immediately; no retry budget or deadline is renewed.

The helper requires the existing private owner directory and lock, rejects
symlinks/hardlinks and changed lock identity, and releases the descriptor after
success, exceptions or process exit. Concurrent readers are allowed. Publication
and any future collector using the same lock exclusively cannot overlap a
reader. No lock file, collection operation, or new scheduler is introduced.

All 112 affected tests passed in the integration sources (1.14 seconds) and
the exact cold package (1.40 seconds). Tests exercise acquisition, successful
commit, connection/role/insert/commit failures, rollback, connection close,
exclusive contention and process exit. The first broad run was admission-deferred
by two live scopes; both were confirmed terminal before rerunning with unchanged
limits. An initial cold test collection failed because fixtures were staged at
the wrong relative depth; the disposable layout was corrected without changing
the tests or production.

The prepared package is
`artifacts/shared-analytics-lease-20261104.local/`. It preserves the selected
analytics and supporting source bytes except for the scheduled acquisition
wrapper and added `household/state_reader_lease.py`; test additions are separate.
The helper reuses the selected support library's existing private-directory
validator. Runtime file hashes are pinned in `RUNTIME_FILES.json`. The earlier manifest
included pytest caches that changed during tests; the original failed preflight
and cache review are retained. All non-cache source bytes remained unchanged.

A future collector must acquire the same lock exclusively **before** taking
its database census, and retain it through the applicable collection decision
and filesystem transaction. This lease alone does not qualify other consumers,
provide retention lifetimes, or authorize deletion. Database commit ambiguity
must continue to preserve references through a fresh database census under the
exclusive lock. No collection is enabled by this change.


## Selection and ordinary operation

UI support source `4b9c95a` and analytics source `c9b142e` are committed in their
isolated integration branches. Only `energy-current-forecast-snapshot.service`
selects the new package through `zzzzzzz-shared-reader-lease.conf`. Its executable,
arguments, memory/task/time limits and UTC timer remain unchanged. Publisher,
quality, selected numerical models and UI release are unchanged.

The first controller attempt after package validation compared systemd execution
timestamps within `ExecStart`; daemon reload reset those fields, so the check
restored the prior selection. The corrected comparison verifies executable,
arguments and error policy separately from runtime timestamps. A subsequent
00:15:10 UTC attempt encountered the real publication owner's exclusive lock,
refused immediately, and restored the prior selection. This is actual contention
refusal evidence, not an accepted acquisition. All failed attempts are retained.

At 00:15:51 UTC, after a nonblocking availability probe, activation-v4 selected
the package and invocation `d793f587745b434a9846f53736670648` succeeded. Read-only
database verification reproduced row 1948594 from its original state
`4a4f35374305cf8e31c5c04290aae293e520c182c69bb8763a84d427466511f2`.

The existing UTC timer then triggered naturally at 00:17:00. Invocation
`fc44fd0c1abe410db3f37685d7226c1e` exited successfully and inserted row 1948595
for state `f4bb928834d5ed68e9afab6c248dc8915d52ae1b2e8bf496ba957eee7a1655b4`.
`NATURAL.json`, the independent `DATABASE-20261104T001740Z.json` readback and
exact activation properties separate source tests, selected source and actual
normal operation. No native retraining, failure-counter reset or resource
increase occurred. Other readers and full retention/collection gates remain.

## Collector-side snapshot coordination

`publication_exclusive()` reuses the same private lock and validation as the
reader, with nonblocking exclusive acquisition. `analytics_collection_view()`
opens the repeatable-read database snapshot only after acquiring that exclusion,
closes the database before yielding its complete census, and keeps exclusion
through the caller's subsequent work. Exceptions and process exit release the
lock. All 41 focused coordination, inventory and binding checks passed in
2.60 seconds, including reader and exclusive-owner process-exit cleanup.
No deletion operation or scheduled collector is introduced; the selected
production reader package remains immutable and unchanged.

The first live census attempt encountered the normal publication lock and
refused before connecting to PostgreSQL. After lock inspection confirmed it had
been released, a second bounded run succeeded at 00:20:34 UTC. It captured all
580 source/metric references and held exclusion for 0.663 seconds. While the
context was open, the exact deployed analytics package's read-only dry run
refused with `BlockingIOError` before acquiring a state. This verifies both
directions of exclusion without running a database insert or deleting files.

Evidence is in
`artifacts/shared-analytics-census-20261104.local/capture-20261104T002034Z/`,
including `DEPLOYED_READER_EXCLUSION.json`, the pinned census pages and
`VERIFICATION.json`. Census ID:
`887c76ffc95ee311fd9b79bab1681f57653dc6384d031c9db0b088efba5e8478`.
The lease has ended; that census is dated evidence, not current collection
authority. Its 580 original parents are not yet fully bound to a current archive
plan. Other readers, producer locks, complete dependency closure, lifetimes and
filesystem collection/recovery remain separate requirements.
