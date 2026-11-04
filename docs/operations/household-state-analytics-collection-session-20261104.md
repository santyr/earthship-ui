# Live analytics session and collection bridge

Source and disposable integration qualification, 2026-11-04. Production
collection remains disabled and these sources are unselected.

The existing census-only context kept publication exclusion internally, but
could not pass its actual live owner capability to the filesystem collection
engine. `analytics_collection_session` now retains that acquired capability
alongside the exact census. The legacy `analytics_collection_view` delegates
through the session and continues yielding only the same detached census data.
Its original read-only flags and end-of-context lock behavior remain intact.

A session starts with existing owner exclusion, the separate read-only server
COMMIT drain and then the fresh repeatable-read census. It keeps exclusion
through caller work. Access to the census or borrowed owner exclusion, binding
and engine invocation all verify that the session remains live. Context exit
invalidates the session; retained census bytes remain dated evidence, with
`collection_authorized=false` and no complete future-consumer claim.

`session.bind_census` requires the exact manifest bytes produced inside that
session, then revalidates all pinned census pages and original archive parents.
`session.collect` reconstructs that binding, requires the plan to identify it,
and independently requires every analytics root to remain retained and outside
the proposed batch. It supplies the actual owner exclusion and session guard to
the engine. Other collection/lifecycle/approval gates still apply; the session
never changes their false flags. Caller mutation cannot replace its frozen
census or detached binding/plan inputs.

The root binder now handles a successful complete **empty** census explicitly.
Its v2 result records the pinned manifest and zero pages/roots. Invalid counts,
incomplete acquisition, failed connections, unknown authority or inconsistent
page lists cannot become an empty-root proof. Existing nonempty v1 output bytes
are preserved. The actual dated 753-row binding reproduces byte-for-byte in
18.059 seconds, ID
`7d454f1fa909278e9c8319e598659609a3cf10c435d92ea724cf97d8cc1edba9`.
That is original custody replay after its earlier lease ended, not a current
database census or a renewed lease.

## Actual disposable PostgreSQL sequence

The final probe uses the complete pinned collector copy and the exact selected
publisher package in a separate process. PostgreSQL 18.6 listens only on a
private Unix socket; its data-directory identity and process cgroup are checked.
All rows, states, lifecycle settings and positive authorization are synthetic
fixtures belonging to that disposable database/archive.

1. The selected publisher takes its actual shared file reader and transaction
   advisory lock. A disposable deferred trigger pauses the server in COMMIT.
   The new collector refuses before opening a database connection while that
   real reader remains active.
2. The producer is killed with SIGKILL during the observed COMMIT/PgSleep phase.
   Its file descriptor closes, but the transaction remains server-side. The
   session's database drain refuses before opening any census or collection
   transaction. The server subsequently commits one marker.
3. A new session reads that marker and binds its exact original state. Even a
   self-qualified fixture plan cannot collect the referenced state/confirmation
   pair. No collection intent or approval is created for that refusal.
4. After deleting only the disposable marker row, another fresh session obtains
   a complete empty census. The synthetic scoped policy/approval permits two
   expired disposable originals. The real engine collects them under that exact
   live session, preserving the current state, controls and all other bytes.
   The ended session then refuses reuse.

The final PostgreSQL instance stopped successfully. Its measured job-cgroup
peak is **199,450,624 bytes**, with zero memory/task limit events. The probe
requested the unchanged 512 MiB minimum / 1024 MiB preferred, 24-task and
90-second profile. Selected publisher and closed collector source manifests
match before and after execution. No production database was contacted and no
production archive, authorization, service, policy or resource limit changed.

The first probe stopped before server startup because its setup incorrectly
required byte-identical publisher and collector lease modules. Inspection showed
the selected publisher's reader-only implementation and the collector's
backward-compatible shared/exclusive refactor. The corrected probes pin both
exact sources and verify real cross-version exclusion and COMMIT coordination;
the common database-barrier source is byte-identical. The failed setup and
earlier successful probe remain retained separately.

## Verification and remaining work

The affected group passes **241 tests**, including inventory, complete/empty
binding, paged consumers, lease/barrier, lifecycle, ownership, planner and
collection/recovery checks. All **241** pass again from the final separate
1,421-file source/companion/fixture tree, using its own working directory.
The focused group includes 16 new session cases. Actual PostgreSQL qualification
uses the same final source bytes. Private manifests, logs, complete results and
`QUALIFICATION.json` are under
`artifacts/shared-analytics-collection-session-20261104.local/`.

This closes the scoped session and analytics-to-engine software integration.
Complete current non-analytics consumers, cross-store roots, approved lifetimes,
qualified operational authority/admission, full quota and recovery behavior,
coherent deployment and natural operational observation remain open. The
disposable approval is not a production approval, and this qualification does
not close S20/S22 or any remaining original revision-4 acceptance gate.
