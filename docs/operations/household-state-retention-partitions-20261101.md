# Bounded cross-partition retention composition

The historical score/source and native-runtime inventories form a recorded graph
of 17,588 nodes, larger than the existing 16,384-node monolithic planner accepts.
`household/state_retention_partitions.py` now composes their pinned custody proofs
into bounded partitions and computes exact cross-partition protection. The
original planner limit is unchanged; each local plan includes its import boundary
nodes and must still fit within that limit.

Composition verifies each original artifact pin and preserves literal node IDs,
byte counts, dependencies, lifecycle, source metadata and per-authority original
row digests. Shared physical nodes keep both custody provenances and the union
of their dependencies. Conflicting original metadata or lifecycle refuses the
composition. Custody authority labels do not assert filesystem collection rights.
Missing cross-partition targets, excessive imports, fanout, byte/edge or metadata
budgets also refuse. Input and output metadata remain within the existing 16-MiB
envelope; physical bytes remain within 2 GiB, with 64 dependencies per node and
65,536 edges. No physical original or virtual identity is dropped to fit a limit.

Planning follows named roots plus the existing unknown/unexpired-lifecycle rule.
A bounded per-partition worklist propagates protection across explicit imports,
including cycles. The new `cross_store_dependency` root kind records protection
received from retained parents in another partition. Each local result is checked
against the original planner. Import placeholders represent no physical bytes or
evidence lifecycle; their assessment-instant marker only disables automatic
rooting of the placeholder. It never changes the target's original expiry. These
placeholders are excluded from owned candidates and physical byte accounting.

## Actual qualification

The final source-specific proof completed at 2026-11-01 17:27:32 UTC:

- All 17,588 recorded nodes and 22,842 dependencies preserved.
- 858,359,936 physical bytes, accounting for shared identities exactly once.
- Native-runtime partition: 13,654 owned nodes, zero imports.
- Score/source partition: 3,934 owned nodes, nine explicit imports.
- Maximum local plan size 13,654, below the unchanged 16,384-node limit.
- 12,849,334-byte composition, within the unchanged 16-MiB metadata bound.
- All nodes retained, zero collection candidates; whole proof 1.081 seconds.

The child retained the original 256–768 MiB, 24-task, 90-second profile. All 107
focused partition/source/runtime/lineage/catalog/retention checks passed in
2.11 seconds. Coverage includes monolithic parity, cross-partition cycles,
unreferenced expired imports, unknown lifecycle, shared physical provenance,
metadata conflicts, missing targets, deterministic composition and detached
inputs during guard callbacks. An 18,000-node cyclic test still fails the original
monolithic API and passes as two 9,001-node local plans. A separate import-growth
case refuses when its local plan would exceed the original limit.

Final composition source SHA256:
`f6d894b700aca752fcb937e9d548d1ae5b940d18e3e9c554b56b8f610a8eb053`.
Original planner source SHA256:
`916ea3144b17cbe26ece014d3c279275b28b63e5da69b6b985726b3d7af1b355`.
Composition ID:
`f1e84b09b8c852ed8ddd4aee80835e0e9f2a6469339d1ecdbbd49992c047d965`.
Evidence is `artifacts/shared-retention-catalog-20261101.local/partitioned-closure/`:
`LATEST.json`, immutable source and planner, `COMPOSITION.json`, `PLAN.json` and
`VERIFICATION.json`. Prior source-specific proofs remain separately retained.
The actual input proofs were read and pinned without changing originals or
reissuing forecasts. Latest ordinary publisher/scorer results were successful
at 10:26:22 and 10:26:10 MST respectively.

## Remaining qualification

This establishes dependency closure for the supplied recorded custody graphs.
It is not a complete live consumer inventory, a filesystem ownership/collection
policy, historical numerical replay or a continuing lease on original files.
The eight historical interpreter-binding gaps and original legacy-path
uncertainty remain. Other domain and unclassified evidence, fit/experiment/
explanation/rollback/feature roots, approved lifecycle, commit-time revalidation,
collection and interruption/recovery still require qualification. No collector
was installed or enabled; execution/global-root/full-plan acceptance remain false.
All remaining S00–S22 requirements stay open.
