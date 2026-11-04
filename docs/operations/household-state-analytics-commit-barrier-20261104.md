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

At this qualification point, both sides still needed to be packaged and selected
coherently, old-generation writer sessions reconciled, actual connection roles
and database identity verified, and natural publication observed before claiming
the live protocol was covered. The production analytics emitter then used the
previous file-lease release. Collector authority, other consumers, lifecycle
policy, deletion/recovery and the full shared-state plan remain open.

## Closed package and actual selection

The subsequent immutable package is retained at
`artifacts/shared-analytics-commit-rollout-20261104-v2.local/`.
Its 2,763-file manifest separates the existing publisher runtime from the
complete collector runtime. The first package's cold test exposed a missing
collector import; that failed package remains preserved and was never selected.
The corrected package passed 38 publisher and 31 collector checks, with
137,756,672-byte peak and zero resource-limit events. A further disposable
PostgreSQL counter-case used only these closed role paths, reproduced the
required refusal and later census inclusion, and stopped its server. Peak was
212,533,248 bytes with zero limit events.

`DATABASE_ROLE_REVIEW.json` verifies the real writer's existing append-only
privileges, the collector's read-only connection, required advisory-function
access and identical primary database identity. Private configuration bytes
were pinned without exposing credentials or changing privileges.

At **2026-11-04 05:35:00.034872 UTC**, the existing analytics service's source
environment was atomically selected under its outer job lock and publication
exclusion. There were zero other writer-role database sessions under exclusion,
reconciling old file-only transactions before selection. `ACTIVATION.json`
records unchanged commands, resource limits and timer, with no manual service
start, model change or collection authorization. Runtime manifest SHA-256:
`233282479e544c2ba04b0061f2aabf709ee1df26a0b878004ffecf6f1bc8bcf7`.

The natural 05:37 invocation succeeded idempotently (`inserted=0`); the upstream
05:35 writer had refused admission, so this does not prove a new publication.
The natural **05:42:00.090444 UTC** invocation then inserted marker **1948659**
for state `36044b50e42fcf3fae2e2abdebbc4d8c4790f3c638be7bf601ec5426a2be8c3a`.
`NATURAL_INSERT_PUBLICATION.json` verifies the exact original immutable
projection, database payload, issue/target/publication clocks and capture after
service start. All packaged source bytes remained unchanged.

## Live read-only collector qualification

After verifying all four producer/scorer processes idle, the closed collector
completed a real database drain and fresh repeatable-read census at
**05:46:37 UTC**. `live-census/` retains **633 references in 40 pinned pages**;
census ID is `79eb4220929d61391e0a43287a0ae156d39c3db80dfeae1a100892453f514e86`.
While exclusion was held, the deployed publisher's read-only dry run refused
at the file-reader boundary before acquiring a source or writing rows.
Exclusion lasted **0.708 seconds**. No production rows or archive objects were
changed. This is one dated census; its lease ended on context exit.

The live transaction protocol is now selected and naturally exercised. This
census alone does not reproduce every immutable parent, assign evidence lifetimes,
cover other consumers or authorize collection. Complete root binding,
dependency-aware collection/recovery and all remaining revision-4 requirements
remain open. The concurrent scorer's 05:41 and 05:46 exits were explicit
resource-admission deferrals (75), not proof of numerical scoring failure.

Subsequent `live-census/PARENT_VERIFICATION.json` qualifies all 633 original
projections in 10.287 seconds. It verifies exact preservation of the preceding
575-row census and revalidates every original signature from its pinned parent
proofs, then reproduces all 58 added projections from bounded immutable state
bytes. Packaged source pins still match. This is complete parent reproduction
for that dated census; it neither extends its expired lease nor establishes
complete current retention roots, consumer lifetimes or collection authority.
