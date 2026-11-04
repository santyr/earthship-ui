# Typed receipt semantics, 2026-11-04

S01 requires rejecting a mismatched physical scope and preserving typed units
and entity identity. The existing normalizer ignored explicit contradictory
`unit`, `entity_id` and `physical_scope` metadata in a raw receipt, replacing
its meaning with the selected registry field. Three added regression cases
reproduced this gap (18 checks, three failures before implementation).

Normalization now checks those optional receipt declarations against the
canonical field unit and the entity/scope segments of its semantic key. A
contradiction, including an explicit null, raises an error before a field is
created. A receipt without these optional declarations continues to use the
existing selected source binding. A matching explicit declaration yields exactly
the same field bytes as the equivalent original receipt. No unit conversion,
new acquisition, model fitting or change to the v7 serialized schema occurs.
The existing legacy adapter still checks the source row unit before adapting it.

Twenty contract checks now cover identity, missing physical positions, native
clocks, expiry, epochs, types and field-group skew. The affected contract,
charger-context, snapshot, model-snapshot, evidence, receiver-context and
snapshot-composition run passes **95 tests and two subtests** in 13.20 seconds.
The group-skew case verifies that an unavailable combined feature leaves its
individual observations available. The expiry case preserves original clocks.
These are synthetic/source regressions, not complete S01 or live-source acceptance.

Private evidence lives in
`artifacts/shared-field-semantics-20261104.local/RED.log` and
`REGRESSION.log`. An intermediate `GREEN.log` retained admission deferrals and
then failed collection because the plan's proposed source-test filename is not
present; no tests ran in that attempt. The final run uses the verified existing
adapter test files. All jobs retain normal shared-pool admission, the 3 GiB host
reserve, 768 MiB minimum / 1536 MiB preferred memory requests, no swap, 24 tasks
and 90-second workload limits. No deployed source or equipment setting changed.

Full S01 acceptance remains open pending its complete original input/public
boundary and old-original replay audit, alongside the S00 ownership dependencies.
