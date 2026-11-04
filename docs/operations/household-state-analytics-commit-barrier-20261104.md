# Analytics client-loss and server completion

Collection remains disabled. The filesystem lease is necessary for acquisition
and publication coordination, but its release alone does not prove that a
disconnected client's database transaction has finished. This qualification
addresses that primitive; it does not establish finite lifetimes, complete
consumer coverage or permission to delete evidence.

## Controlled reproduction

`artifacts/shared-analytics-commit-probe-20261104.local/PROBE_RESULT.json` records
a disposable PostgreSQL 18.6 instance on a private Unix socket. A synthetic
deferred trigger delayed COMMIT for three seconds. The producer used the actual
selected filesystem reader implementation. After observing COMMIT/PgSleep, the
controller killed the client and acquired the collector's exclusive file lock.
Its repeatable-read snapshot saw zero rows. The server subsequently committed
one row, while that same snapshot still saw zero.

No production database was contacted and no archive file was deleted. The
disposable server stopped successfully. Peak memory was 176,750,592 bytes, with
zero limit events under the original managed 256–512 MiB/24-task/90-second
profile. This controlled delay demonstrates a possible omission at this lock
boundary, not a measured production incident. The existing unknown-lifecycle
policy still retains all objects, so no current collection loss is claimed.

## Candidate protocol

The canonical helper is `household/state_analytics_database_barrier.py`:

1. The existing filesystem shared lease still spans source acquisition through
   persistence/close. The analytics writer additionally takes a nonblocking
   shared PostgreSQL **transaction** advisory lock before INSERT. Commit or
   rollback releases it server-side, even if the client process has disappeared.
2. The collector first acquires its existing file/owner exclusion. It then
   probes the exclusive transaction lock in a dedicated read-only **autocommit**
   connection. An in-flight transaction refuses the operation before a census
   connection is opened.
3. The drain connection is closed before the separate, fresh repeatable-read
   census starts. The file exclusion remains held through caller work, so new
   participating acquisitions cannot enter between drain and census.

The one database/source/metric namespace is ASCII `ESHARCH1`, encoded as a
signed-bigint-compatible advisory key. Writer and collector import the same
helper; they must use the same authoritative database. Marker schemas, values,
timestamps, append-only conflict handling and ordinary file ownership are
unchanged. No table migration or new scheduler is introduced.

The implementation uses PostgreSQL's transaction-scoped advisory locks, whose
lifetime follows the transaction. See the [PostgreSQL 18 locking contract](https://www.postgresql.org/docs/18/explicit-locking.html#ADVISORY-LOCKS).
The experimental delay uses a [deferred constraint trigger](https://www.postgresql.org/docs/18/sql-createtrigger.html);
that trigger exists only in disposable test clusters.

## Verification and deployment limits

All 59 barrier, collector-view, census and analytics persistence checks passed
in 1.59 seconds. Cases cover invalid/autocommit writer transactions, contention,
rollback without INSERT, read-only drain ownership, factory failure, deadline
failure, fresh census ordering and original append-only/idempotent behavior.

`artifacts/shared-analytics-commit-barrier-20261104.local/PROBE_RESULT.json` then
uses the candidate's actual `persist_shared` and collector view in a second
disposable PostgreSQL 18.6 cluster. With the producer killed during COMMIT, the
collector refuses before opening any census connection. After server completion,
the new census includes the committed marker and holds file exclusion through
caller work. The server stopped; peak memory was 172,986,368 bytes, with zero
limit events. Rows and source fixtures were experimental, not production history.

This is source qualification only. Both sides must be packaged and selected
coherently, old-generation writer sessions reconciled, actual connection roles
and database identity verified, and natural publication observed before claiming
the live protocol is covered. The production analytics emitter is still the
previous file-lease release. Collector authority, other consumers, lifecycle
policy, deletion/recovery and the full shared-state plan remain open.
