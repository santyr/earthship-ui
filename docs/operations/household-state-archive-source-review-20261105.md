# Archive, reader and database source review

Eighteen further runtime paths are reviewed against exact original and staged
forward/fallback/recovery bytes. Current source matches all three staged roles
for every reviewed path. The review identifies no additional runtime correction.
Existing lifecycle/admission findings keep the overall release decision
**SOURCE_CORRECTION_REQUIRED**.

## Custody, readers and collection

Catalog v2 distinguishes required replay dependencies from historical links.
Required observation markers, requests, original capsules, forecast checkpoints
and bounded observation predecessor chains receive actual custody validation.
Previous state envelopes and captured opportunities' older checkpoints are
historical where replay is self-contained; their identities do not silently pin
an entire archive forever. This does not qualify an object for collection.

Protected plans derive exact state/confirmation custody pairs and retain current
and consumer roots. Explicit lifecycle proposals use only registered original
state-publication and confirmation clocks. Unknown lifetimes remain unknown;
publication expiry and file age never become evidence-retention policy.
Consumer completeness, selected policy and collection authority remain false.

Reader leases span original acquisition through consumer registration or
rollback on the existing publication lock. They verify its original private
inode and directory identity. Collector exclusion acquires declared owner locks
nonblockingly in order and releases partial acquisitions on contention. The live
capability can borrow only actual held locks and expires when its scope ends.
Declaring a lock is not proof of complete consumer coverage.

The separately gated collection engine requires explicit original approval,
qualified consumer/lifecycle selection, live exclusions and a bounded eligible
dependency-closed batch. It never collects current/control files. Durable intent
precedes no-clobber quarantine moves; a durable commit decision precedes deletion.
Precommit recovery restores original bytes, while postcommit recovery completes
the original decision. Conflicts and changed bytes refuse without overwriting
destinations. Expired approval cannot create a new commit; an already durable
decision remains recoverable after expiry. Terminal receipts are dated
transactions, not current archive inventories.

## Census and audit boundaries

Participating analytics writers retain a shared transaction advisory lock
through commit or rollback. A collector holding file exclusion first probes a
separate server-side transaction drain, then opens its read-only repeatable-read
census. This addresses the interval between client/file-lock loss and server
transaction completion. The primitive requires correct deployed writer pairing;
source tests do not prove that pairing in the live database.

Census capture uses bounded ordered pages and original database/projection
clocks. Complete root binding verifies every page and referenced original; root
protection does not depend on numerical projection correctness. Strict projection
replay remains separate. Empty census binding invents neither a page nor
authority. A live collection session binds its exact held census and roots;
after scope exit its census is dated evidence and its capability is invalid.

Segmented scans bind the complete literal namespace, file/directory signatures
and parser sources, refusing gaps, overlap and drift. Paged catalogs retain the
same flat logical identity with bounded pages and final custody revalidation.
Incomplete manifests cannot open as complete catalogs. Private archive snapshots
hold a short shared source lock during copying/checking, then validate private
bytes after release. Their completion manifest claims no continuing live lease.
Audit CLIs keep reports isolated from originals and preserve explicit unqualified
consumer/lifecycle/execution status.

## Execution evidence and remaining scope

All **334 distinct cases pass**, with no failures or skips:

| Batch | Passing cases |
| --- | ---: |
| Catalog, segmented scan, lifecycle and retention planning | 118 |
| Paged catalog and consumers | 36 |
| Collection, exclusion, ownership and reader leases | 74 |
| Database barrier, inventory, census and live-session contracts | 63 |
| Energy/thermal roots, snapshot and archive monitoring | 43 |

These are source/fixture qualifications. Filesystem and process-loss cases use
disposable stores and synthetic authority; database protocol cases use modeled
connections. No live collection is attempted, no real collection approval is
created and no live database drain or consumer completeness is claimed. All five
batches finish under unchanged 256/512-MiB, 24-task, 90-second admission requests
and existing shared resource guards. The largest batch takes 76.90 seconds.
Direct logs contain no cgroup peak/event measurements; none is inferred.

The cumulative 65-path ledger now has 48 scoped reviews, six partial lifecycle
reviews and 11 pending paths. Remaining source review covers native lifecycle/
training/history and scientific/feature consumers, including their reader and
transaction integration. Finish those reviews before coherently packaging all
required corrections. Full runtime review/approval, operational collection
policy and coverage, effective installation, actual source rollback, natural
cadence and every wider plan gate remain open. OpenSpec task totals do not change.

Evidence: `artifacts/shared-archive-source-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`802c052a4d74b702c342ddc8668b300d0f840e1784a00c23f803039be66a5dc5`.
It binds per-file notes, exact source roles, the cumulative ledger, terminal
reports and preserved dirty checkout/index fingerprints. References in the
previous owner and observation review records are byte-rechecked. No runtime
source, immutable package, installed actor, selector, Item, model or equipment
state changes during this review.
