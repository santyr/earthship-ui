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
