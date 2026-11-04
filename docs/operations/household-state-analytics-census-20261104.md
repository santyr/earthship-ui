# Continuing analytics publication census

The selected `energy-current-forecast-snapshot.service` still uses the immutable
`analytics-bcdb010950e0` release and `--shared-state-store`. Its adapter appends
one `household_shared_state_projection_v1` / `household.shared_state.publication`
marker per captured publication. A historical six-row capsule therefore cannot
represent the continuing database consumer set.

`household/state_analytics_inventory.py` now provides a dedicated SELECT-only
reader. It verifies read-only repeatable-read settings, fetches 16 rows at a
time by increasing database key, validates original marker clocks and projection
wires, and returns a hash manifest only after exhausting that snapshot. Oversized
inventories, malformed markers, changed callback pages, callback failures and
deadline failures do not return a complete manifest. The bound is 16,384 rows;
no existing catalog, snapshot binder, resource or collection limit changed.
The combined inventory/original-binding suite initially passed 38 tests in 1.60 seconds. The final reader also refuses
nonpositive keys instead of omitting them; all 39 checks passed in 1.62 seconds.

Live evidence is under
`artifacts/shared-analytics-census-20261104.local/`. The first combined capture
and original-state verification reached its 80-second deadline. Its partial
pages remain under `capture-20261103T235832Z`, without a completeness manifest.
This is a failed bounded attempt, not complete evidence.

The separate database capture completed at 2026-11-04T00:00:08.439418Z in
0.165 seconds. It retained **575 references across 36 pages** under
`capture-20261104T000008Z`. Census identity:
`15aaff63b4f4cae04c7232d31728a3a346aa6b690b40f0f075d5b593d06ff77a`.
The exact manifest SHA-256 is
`12c334cf9063640d972325c314eaa72aae1202d31981061f79a8bf25d7c64968`.
Projection reproduction from original states is a separate bounded operation
against these frozen pages; the database capture does not claim it.

This is one source/metric at one database snapshot. It is not a continuing
reader lease, complete cross-system consumer inventory, lifecycle assignment,
collector activation, production source deployment, or physical qualification.
Collection remains unauthorized. Later publication references must be protected
by the eventual coordinated publication/retention policy.

The five independent parent verification jobs reproduced all 575 projections
from distinct immutable shared states. Each job remained within the original
90-second managed limit; measured work took 12.13–26.72 seconds per batch.
`capture-20261104T000008Z/PARENT_VERIFICATION.json` binds every page and batch.

The final reader was independently exercised at 00:03:19 UTC. That snapshot has
576 rows in 36 pages and took 0.159 seconds. Its census identity is
`bd7a3f4bbea1b742c6279f153ef20be37a7a8c9951daf4e9f1145d6c9ae84195`, under
`capture-20261104T000319Z`. The later `PARENT_VERIFICATION.json` verifies equality
of all 575 prior database rows, revalidates their original file signatures,
and reproduces the one added projection from its original bytes. Earlier
per-batch byte verification is retained, not relabelled as a simultaneous reread.
The initial reader source is retained as `INVENTORY_CAPTURE_SOURCE.py`.

Complete census-to-catalog binding and protection of subsequent inserts remain
open. These observations do not authorize dropping any unknown consumer or
collecting any archive object.

## Census page integration and outstanding coordination

`state_archive_analytics_census.py` binds one explicit census page to a validated
live catalog. It verifies the manifest identity and byte pin, exact page count
and hash, ordered database keys, original clocks, projection identity, immutable
state bytes and catalog signatures. Each projection reproduces from its original
state. A page has at most 16 rows; the existing snapshot binder's limits remain
unchanged. The protected planner reproduces the binding to reject detached root
metadata and retains unknown lifetimes. The census/binding suites pass 52 tests
in 2.45 seconds, including page tampering, count mismatches, unsupported coverage
claims, altered database keys, detached roots and catalog identity mismatches.

The selected analytics `scheduled.py` reads `acquire_shared()` before opening
its database connection and later calls `persist_shared()`. Its service flock
serializes analytics invocations, but neither function holds a shared archive
lease across acquisition and commit. `state_publication.py` independently uses
`publication.lock`. Thus a database snapshot cannot account for an in-flight
reference that has been read but not committed. A future collector must exclude
that race through an explicit coordinated reader/publication protocol, covering
failed inserts and process exits as well as successful commits. Merely filtering
objects by publication time or repeatedly scanning the database is insufficient.
No collection is enabled while this coordination remains unqualified.

At 00:08:04 UTC a fresh live catalog captured 7,675 objects / 1,176,994,603
bytes, 26,085 required dependency edges and 1,758 historical links. Catalog ID:
`7c326f28739af2c3d8c2d8441859efe92fc2ecd5bf488319649c509ad8e4d912`.
At 00:08:11 UTC census page 35 bound all 16 references to that catalog. The
protected planner independently reproduced the binding and retained all objects,
with zero collection candidates. Capture plus binding and planning took 78.87
seconds under the unchanged 90-second managed profile and 80-second work guard.
Evidence: `catalog-binding-20261104T0006Z/{LIVE_CATALOG_V2.json,PAGE_BINDING.json,
PAGE_PLAN.json,BINDING_VERIFICATION.json}` beneath the census evidence directory.
This qualifies one actual page, not all 36 pages. Later pointer advancement
requires fresh catalog validation; this dated successful check is not a lease.

## Complete reference protection versus numerical replay

The full-census path `bind_census_roots()` protects every original referenced by
a nonempty database census. It verifies all pinned manifest/page bytes, global
database-key ordering, row counts, projection identities/clocks, exact state,
snapshot/bundle/scenario parent IDs, original state bytes and catalog signatures.
It checks all original signatures again after the final page and revalidates the
catalog. A missing page, changed original, duplicate key across pages or detached
root list refuses the plan. Binding metadata remains bounded at 16 MiB.

This path does not recalculate a projection's forecast values. A consumer with
numerically incorrect values still references an original that must be protected
from collection. Accordingly its result explicitly leaves
`original_projection_replay_qualified` false. The existing strict `bind_page()`
continues reproducing the entire projection, and its tests still reject a
numerical discrepancy. Reference custody and numerical validity are separate
claims; the full root plan cannot grant replay or collection authority.

All 61 census, binding, inventory and coordination checks passed in 2.74 seconds.
The new tests prove cross-page coverage and duplicate refusal, rejection of a
detached complete binding, and protection of the original despite a numerical
discrepancy that the strict replay path rejects. No source validation, original
byte check, resource limit, or unknown-lifetime protection was removed.

At 00:27:39 UTC a fresh quiet-window catalog captured 7,761 objects /
1,196,016,995 bytes in 74.42 seconds. It preserved 26,315 required dependency
edges and 1,770 historical links. At 00:27:47 UTC every reference in the frozen
580-row census resolved: 37 pages, 580 exact state roots, all 7,761 objects
retained and zero collection candidates. Full binding plus independent protected
plan reconstruction took 6.76 seconds in a separate bounded job. Catalog ID:
`bb381af479a69d33ac81f0f0de4f483781c3cde809547fa77e308ca646927c8b`.

The complete path was then exercised inside `analytics_collection_view()`.
After exclusive lock acquisition, a new database snapshot captured 582 rows.
Every original reference bound to the fresh catalog and the protected planner
reconstructed the binding before exclusion ended at 00:28:36 UTC. The lease
lasted 6.748 seconds; all 7,761 objects remained retained. This establishes that
the database references were current throughout this actual planning operation,
not that the released census is indefinitely current. No object was collected.

Evidence is under
`artifacts/shared-analytics-census-20261104.local/full-binding-20261104/`,
including the fresh catalog, `FULL_BINDING.json`, `FULL_PLAN.json`, and the
separate `coordinated-20261104T002829Z/` census/binding/plan/verification. The latter
census ID is
`3e7671c8f433e61c37a09522b3d3881eb9f7bf267d35ac7f92506f30720aa4f3`.
Numerical replay, other consumer coverage, lifecycle policy and filesystem
collection/recovery remain separately unqualified. No service source, timer,
resource limit, fitted model or equipment authority changed in this check.
