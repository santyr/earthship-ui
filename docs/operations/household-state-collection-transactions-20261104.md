# Collection transaction and recovery engine

Source implementation, 2026-11-04. The shared-state plan previously had
dependency/lifecycle planning and owner exclusion, but no filesystem collection
transaction. `household/state_archive_collection.py` supplies that missing
transaction and recovery primitive. Operational collection remains unselected.

## Admission and remaining authority

`collect` accepts a catalog, identified retention plan, explicit bounded object
list, private authorization path, separate journal root, actual live
`OwnerExclusion` and selection verifier. It requires qualified execution,
complete live/external roots and selected lifecycle flags. The authorization
binds the exact catalog, plan, roots and lifecycle-policy identities, existing
owner locks, approval interval and object/byte budgets. Approval validity is
limited to one hour. All original private approval bytes and metadata remain
unchanged through the precommit verification.

These are admission contracts, not independent evidence that consumers,
lifetimes or collection authority have been qualified. The existing protected
planner continues producing false/unqualified flags. No operational admission
adapter or real collection authorization is created by this implementation.
The verifier must validate the complete source proofs under exclusion; copying
IDs or setting flags does not establish that evidence.

The caller must acquire the complete existing owner exclusion and perform the
analytics server-commit drain before its fresh census. That context must stay
live through collection. The verifier revalidates the original external
consumer/lifecycle proofs while exclusion remains held; transaction-owned moves
are represented by the durable intent rather than recapturing the half-staged
archive as a new catalog. Source-only lease tests do not establish complete live
reader participation. Integrating and qualifying that operational admission
path remains open.

Before any journal setup or file mutation, the engine checks the full catalog
and selected original bytes. Only recognized immutable files inside existing
shared-state custody buckets are eligible. Current pointers and control files
remain protected. Every surviving literal dependent and paired state/emission
custody member must be included in the same batch. A batch holds at most 128
objects and 64 MiB, under any tighter authorization budget.

## Durable sequence

1. Use a separate existing private journal on the same filesystem. Check its
   bounded contents, previous terminal transactions, 16 MiB metadata budget,
   128-transaction bound and the existing 32 MiB disk reserve.
2. Retain and fsync an intent containing all original paths, byte pins,
   signatures, directory identities and exact authorization. No original moves
   before that intent is durable.
3. Move selected originals into private quarantine with no-replacement
   `renameat2`, fsyncing both directories. Existing originals are moved rather
   than copied. Revalidate guards and the complete staged byte set.
4. Retain and fsync a commit decision before unlinking any quarantined file.
   Complete deletion under the same owner exclusion, then retain a sealed result.

The journal retains original intent, decision and result metadata. No metadata
expiration or journal collection policy is assigned here. Namespace recognition
alone confers no deletion authority.

`recover` uses a newly acquired valid owner exclusion. Without a commit decision
it restores every surviving original, refusing missing bytes, collisions and
changed files. With a durable commit decision it completes the earlier decision;
its approval may have expired after commitment. Expiry cannot turn an
uncommitted intent into a commit. Incomplete setup before the durable intent is
aborted only when no staged original or decision exists; interrupted metadata
bytes remain retained.

Rollback preserves original bytes, inodes, source clocks and mtime. Rename can
change filesystem ctime, so catalogs must be recaptured. The result records new
restored signatures. A completed receipt describes its original completion
time; it remains valid if a later authorized transaction collects restored files.
Returning that historical receipt neither reruns deletion nor certifies current
archive contents. A conflicting recovery destination is never overwritten.

## Verification

The affected group passes **178 tests** in the implementation worktree and
**178 tests** from a separate hash-pinned Python/companion/fixture copy. The
38 new checks cover admission, namespace/batch/byte limits, ended leases,
changed source/approval/selection, confirmation custody, terminal receipt
semantics, conflicting restore destinations and damaged quarantine. Eight cases
abruptly terminate actual forked children with `os._exit(77)` during intent,
staging, commit, deletion, restoration and metadata/rename fsync boundaries.
The kernel releases the real file lock; renewed exclusion and recovery preserve
the recorded commit decision. These are process-loss checks, not power-loss or
storage-hardware qualification.

The first closed-copy run lacked the Solar_PV companion import path and one
repository fixture. That failed log is retained. Completing the disposable
source/fixture copy produced the passing result; production guards and the
engine were unchanged by that setup correction. Jobs used the existing
768 MiB minimum / 1536 MiB preferred requests, 24 tasks and 90-second body
limits. Admission deferrals are retained. No production memory limit changed.

A separate negative check loads the actual dated 11,637-object paged catalog
and its original protected plan from the earlier retention audit. All objects
remain retained and there are zero candidates. The engine refuses that
unqualified plan before operational callbacks, approval access or journal
creation. This is a dated-input refusal, not a new live inventory or collection
attempt.

Private manifests, logs and qualification are retained under
`artifacts/shared-collection-transaction-20261104.local/`. All actual collection
and recovery operations in this qualification use disposable pytest archives.
No production original, database row, service, model, control or equipment state
was changed. Complete current roots, selected/approved lifetimes, cross-store
composition, analytics-drain/reader integration, quota/recovery qualification
and actual operational admission remain open. This source slice does not close
full S20/S22 or any remaining original revision-4 requirement.

The subsequent [analytics session bridge](household-state-analytics-collection-session-20261104.md)
connects the live drain/census exclusion to this engine and qualifies their
combined disposable PostgreSQL/filesystem sequence. Complete production root,
lifecycle and collection-authority admission remains unqualified and unselected.
