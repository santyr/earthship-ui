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
validator. Runtime file hashes are pinned in `SOURCE_FILES.json`.

A future collector must acquire the same lock exclusively **before** taking
its database census, and retain it through the applicable collection decision
and filesystem transaction. This lease alone does not qualify other consumers,
provide retention lifetimes, or authorize deletion. Database commit ambiguity
must continue to preserve references through a fresh database census under the
exclusive lock. No collection is enabled by this change.
