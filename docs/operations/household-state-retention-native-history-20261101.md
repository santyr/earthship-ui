# Historical native runtime inventory and explicit gaps

The retained score/source graph had thirty remaining frontier claims: twenty-one
native producers, eight retained native copies and one numerical environment.
The runtime inventory now accepts the explicit retained-copy claim while keeping
its original producer-path qualification false. Its output schema advances to
`earthship-retained-runtime-root-custody/v2` to expose declared-file custody
separately from unresolved runtime dependencies. Earlier v1 proofs remain unchanged.

Existing deployment and retained-family validators remain authoritative. Staged
sources, model originals, verification receipts/helpers, source/service contracts,
dispatch, library configuration and pinned libraries retain literal byte and
metadata custody. Protected source helpers can have their original source mode;
private receipts and dispatch remain subject to the existing 0600 requirement.
The first broader source-only probe incorrectly applied the private-receipt mode
to six protected 0644 helper references. Only this inventory's role handling was
corrected; no historical source permissions or original stage bytes were changed.

Eight retained copies use service-family v2, which does not record an interpreter
binding. Their declared files are inventoried, but the result explicitly records
`historical_interpreter_binding_unrecorded` for each and leaves runtime-frontier
qualification false. Today's binary, another environment's binary or a matching
source file cannot fill that historical declaration. Missing original-path and
interpreter provenance remain separate from source-copy availability.

## Actual qualification

At 2026-11-01 17:09:15 UTC the final bounded read-only scan verified:

- 29 native stages: 21 producer references and eight explicit retained copies.
- One declared numerical environment and its exact binaries.
- 13,215 physical files / 279,859,119 bytes and 439 grouping nodes.
- All declared-file custody resolved; eight interpreter-binding gaps remain.
- Total time 10.946 seconds, with unchanged 256–768 MiB, 24-task, 90-second limits.

All 89 focused score-source/runtime/lineage/catalog/retention checks passed in
1.28 seconds. The checks distinguish source/helper and private-receipt modes,
preserve retained-copy provenance, refuse missing producer interpreter binding,
and prevent inference from another numerical environment.

Final source SHA256:
`7b180111fd5103c3ff1d51f42148f27bc0c3ba13fa8ba431e2c9429e049c6e68`.
Runtime custody ID:
`84c49d93b77f0beb2466bd948beba90e466a0df02dfe829e3a5b6b9b17cbc60e`.
Evidence is `artifacts/shared-retention-catalog-20261101.local/native-history-roots/`:
`LATEST.json`, exact source, `CUSTODY.json` and `VERIFICATION.json`, including all
eight explicit unresolved dependency records. No original inference, fitting,
source selection, service restart, equipment action or deletion occurred.

## Composition remains open

A direct union with the score/source proof would contain 16,123 physical nodes
and 1,465 virtual nodes, 17,588 total, exceeding the existing 16,384-node planner
bound. No oversized collection graph was accepted and no bound was raised.
Implement a bounded composition by actual ownership/collection scope and verified
cross-store boundaries, preserving every literal identity, consumer dependency
and unknown lifecycle. Do not discard physical copies or their provenance merely
to make a graph fit. This composition, historical interpreter/path investigation,
other domain roots, lifecycle policy and race-safe collection/recovery remain
open, along with the rest of S00–S22. Numerical replay, complete OS runtime,
global consumer-root and full-plan qualification remain false.
