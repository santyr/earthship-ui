# Derived preparation parent custody pilot, November 6

The complete blob inventory found 411 preparation records and 375 thermal
result records, accounting for approximately 1.35 GiB of stored bytes. Those
records remain outside the registered lifetime rules until their full original
parent lineage is qualified. A header timestamp alone is insufficient.

A read-only pilot now verifies one actual preparation with the existing full
`forecast_originals.validate_original` validator. It uses the frozen 624-source
closure from commit `a622663bd197d0cb59323b99e1b5827ee19d9abd` and the dated
16,525-object catalog. Its snapshot manifest pins both the original source
namespace and the private archive copy. Original files remain available at
`/home/sat/.local/state/household-intel/shared-state`.

Preparation `c8c4e2ed64a5d47d684d890ea9885cc38a3d07e69834771841dea4df7dad3c9c`
retains input capture `2026-11-04T22:50:06.567704+00:00` and completion
`2026-11-04T22:51:11.561183+00:00`. Validation reconstructs the original bundle
`1b08f95b639d6865717aa65435210853e1b9e5dc3c4dff1b9ff9543d6dee4187`
without executing forecast inference or replacing inputs with current values.
This is the intermediate bundle returned by `validate_original`; the subsequent
retained-reader validator reconstructs the bundle with the preparation's byte
identity separately, as documented below.

The declared recursive parent closure contains 36 objects. Before and after
validation, every original file must retain its snapshot-recorded signature
and bytes, and every copied file its catalog signature and identical bytes.
The validator opens thirteen original parent files. An audit hook refuses a
read outside the declared closure or any production write open. Actual source
signatures are preserved; copied inode/clock values never replace them.
Source hashes, catalog identity and the pinned snapshot manifest are checked
again at the closing boundary.

The pilot passed in 24.43 seconds with a 295,755,776-byte memory peak under a
1-GiB cap and zero memory/task limit events. Private evidence is retained in
`artifacts/shared-derived-parent-custody-20261106.local/`: `pilot.py`,
`SNAPSHOT_PIN.private.json`, `PILOT.log` and `PILOT_RESULT.private.json`.

This proves one existing-original namespace path through the full validator.
It does not prove all 411 preparations or all thermal-result records, support
portable replay after the original namespace disappears, register derived
lifetime rules, assign a lifetime, or authorize collection. The reusable bounded
parent-custody adapter, complete coverage and fault qualification remain open.
The separate 5,929-blob lifetime inspection has since completed under its
original frozen source/index bindings. The reusable validator and complete
preparation coverage continuation are documented in
[Original preparation parent validator](household-state-original-parent-validator-20261106.md).
