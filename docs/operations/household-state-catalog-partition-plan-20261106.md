# Bounded protection of a paged archive catalog

The complete paged catalog can exceed the local 16,384-node planner bound.
`protected_plan(..., partition_rows=4096)` now explicitly routes its existing
protection graph through the existing bounded partition engine. The default
call retains its original monolithic behavior and result shape.

Both paths use the same original catalog validation, physical IDs, current
pointer roots, optional consumer proofs, original-clock lifecycle assignments
and whole state/confirmation custody edges. All named roots are validated before
slice filtering. Unknown or malformed roots cannot disappear from a slice and
become an empty-root assertion.

Rows form deterministic catalog slices, with further subdivision if imported
dependencies exceed the original local node allowance. Each local graph still
has at most 16,384 nodes including imports, there are at most 64 slices, and all
existing byte, edge and composition-metadata bounds remain. The result retains
the partition engine's false filesystem/global-consumer/execution flags. Its
logical slices confer no new filesystem ownership. Unknown lifetimes stay
unknown; publication validity is never substituted for evidence retention.

`protected_census_plan` accepts the same explicit option after reconstructing
the exact original census binding. This does not qualify later database rows or
an ended reader lease. Default census-plan outputs remain unchanged.

## Source validation

The first regression reproduces the missing API path. The first broader run
finds a malformed-root boolean raising `TypeError` before the root validator;
the corrected path explicitly rejects root shape with `ValueError`. Both logs
remain. The final affected scope passes 113 checks, covering default and
partitioned retention parity, confirmation/lifetime/roots, adaptive import
splitting, invalid sizes/roots, partition count, paged consumers, census and
existing catalog/partition/lifecycle behavior.

Evidence: `artifacts/shared-catalog-partition-plan-20261106.local/`.
Real retained-catalog execution and closed-source qualification are separate
subsequent gates. No source is selected in production, no collector is enabled,
and no archive object, model, Item or equipment state changes.

The prior parser worktree remains frozen at `c079bbb` for replay of its literal
source-bound archive index. This successor worktree continues implementation
without invalidating that retained evidence.

## Closed source and actual retained graph

All 113 affected checks pass again from a frozen 619-file production namespace.
Critical production imports stay in that namespace, test helpers are separately
byte-pinned, and all source hashes recheck. Its peak is 138,240,000 bytes with
zero memory/task-limit events. The first copy setup's incomplete test-support
filter and resulting import failure remain separately retained; they supply no
passing credit. The completed closure uses the actual staged-source selection
rule, preserving both excluded test-support files as fixtures.

The actual explicit plan then reconstructs all 959 census bindings and protects
the complete 16,525-object / 3,592,934,003-byte dated catalog. It uses five
partitions with at most 8,323 local nodes, retains every object and proposes zero
collection candidates. It takes 41.590 seconds and peaks at 392,175,616 bytes,
with zero memory/task-limit events. All 619 source hashes recheck afterward.

Unknown lifetimes remain unknown. Global consumer completeness, filesystem
collection ownership, live root qualification and execution authority remain
false. This graph result does not select a lifetime policy or a collector.
Complete other consumer/owner roots and original-clock lifetime contracts, then
qualify operational collection/recovery and sustained capacity. Every remaining
full-plan gate remains open.

Actual reports are `ACTUAL_RESULT.private.json`,
`ACTUAL_PARTITION_PLAN.private.json`, `COLD_RESULT.private.json` and
`COLD_TESTS.xml` in the evidence directory above. The combined sealed evidence
is referenced by the aggregate-catalog operations record.
