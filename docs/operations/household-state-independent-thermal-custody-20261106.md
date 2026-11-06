# Independent retained thermal-result custody

The qualified dated preparation assessment covers 411 preparations and 370 of
375 retained thermal result payloads. Five results have no matching preparation
proof in that catalog. Inspecting those five shows v2 payloads, segmented source
inputs, common-weather parents, and complete declared input-capsule/weather
relationships. The inspection checks original/copy bytes but grants no domain,
clock, availability or lifecycle qualification by itself.

## Source implementation

`household.thermal_result_originals.restore_thermal_result_original` reconstructs
only the validation context from retained input/output fields. It requires the
original capture and thermal identities, then applies the existing native
thermal preparation and common-weather validators. A shared pure origin-binding
helper keeps normal validation and restoration consistent. The existing result
serializer must roundtrip the entire retained payload exactly. Nothing is
retained, selected, published or numerically recomputed by restoration.

`OriginalParentCustody.validate_thermal_result` checks the complete declared
parent set against the pinned original and private-copy namespaces. Frozen input
capsules and separate source buffers use bytes independently checked in both
namespaces; original native-source signatures in the capsule are preserved.
Genuine retained-weather references use the existing original receipt reader
under the declared-parent guard. Undeclared reads refuse. Original/copy bytes,
source closure and signatures are checked again before the final boundary.
The qualified bounded original hash mode preserves resource guards.

The proof validates original capture/computation clocks and retains exact IDs.
It explicitly leaves result availability null and availability/delivery
qualification false. It does not synthesize a missing thermal retention or
handoff receipt. Absence of a matching preparation in the dated catalog does
not prove that a result was never delivered elsewhere. Complete thermal
coverage, lifecycle assignment and collection remain false on each proof.

## Source checks

The new source module passes **21 cases** over legacy and common-weather output,
exact identity restoration, detached caller values, no numerical kernel entry,
tampering, fully resealed invalid clocks/runtime/trajectory/initial state/
confidence/authority, weather-retention causality, independent parent custody,
same-byte rewrite rejection and undeclared-parent refusal. A first attempt has
15 passing cases plus a common-fixture import failure; retain that attempt
separately. Corrected fixture wiring yields all 21 passes.

An additional **36 existing regressions** pass across thermal preparation,
handoff, original-parent custody and common-weather replay, including conditioned
and segmented source paths. These are 57 distinct source cases, not a statement
that 57 physical operations occurred.

## Closed verification and retained failures

Source is committed at `e87d651b339e1dc3dee3f0e7f1cd5f93bb1e3941` and frozen at
`artifacts/shared-orphan-thermal-custody-20261106.local/closed/sources`: 630 files,
including 612 runtime Python files and eighteen auxiliary files. Prior frozen
namespaces remain unchanged.

A combined 57-case closed run stops with exit 247 after partial progress. The
corresponding 512-MiB audit scope reports `oom-kill`; there is no final pass
receipt. Preserve the log and journal evidence and give that run no completion
credit. A first partitioned runner then fails before collection because of a
filename-construction error; preserve it as a separate runner failure.

The corrected runner executes the same complete, disjoint 57-case scope in two
fresh processes. The new 21 cases pass in 140.60 seconds, peaking at 417,894,400
bytes; the existing 36 pass in 215.62 seconds, peaking at 488,779,776 bytes. Both
use fixed 536,870,912-byte caps and report zero memory/task limit events. Every
production import uses the closed namespace, with source/fixture hashes checked
before and after each group. The 57 cold cases repeat the source cases rather
than adding 57 new cases. The failed combined run remains resource-unqualified.

`COLD_GROUPS_RESULT.private.json` and `COLD_GROUPS_TESTS.xml` verify exact case
counts and nonoverlapping test identities. Resource vectors remain in each
group's actual receipt; the aggregate does not invent a single-process peak.
All existing shared-pool, host reserve and additional production-headroom
guards remain unchanged.

## Actual five-record qualification

The actual driver consumes the exact unmatched IDs from the pinned, previously
qualified complete preparation assessment. It verifies that qualification's
evidence hashes, preserves its catalog/snapshot/original binding, and explicitly
records the newer validator namespace. All five original-result proofs pass in
**59.25 seconds**, peaking at **239,546,368 bytes under a fixed 512-MiB cap** with
zero memory/task limit events. The five declared parent sets contain thirty
distinct original/copy objects.

Kernel-entry monitoring observes its control once and zero entries into the
native numerical function or selected model rollout code. All frozen source
hashes are rechecked. Exact original/copy bytes, source signatures and original
clock values remain bound. Result availability stays null, and availability,
handoff/delivery, lifecycle, collection and complete thermal-coverage flags remain
false. These are five independent custody proofs, not new forecasts or evidence
of previously unrecorded delivery.

`QUALIFICATION.private.json` has qualification ID
`46cb80487439f01cb6c9d9daede034e7ddc3ce5942597651cbe1f87cb9d4e19e`
and SHA-256
`789a8c508f3ef70fa38d376b414891a70e6e68cdfd064d91bb88b4af6c6e3556`.
It pins source/cold/actual results, discovery evidence, retained failures, driver
bytes, original checkout/index preservation and live observations.

After validation, the 13:19:02 UTC API readback is fresh: state published at
13:16:05 UTC with weather valid through 13:30:15 UTC. Pool max/high remain
6,442,450,944 / 5,368,709,120 bytes. No production recovery or limit change was
needed after the audit-only test OOM.

## Remaining scope

The existing 370 preparation-linked thermal proofs and five independent proofs
still need a complete, source-bound thermal coverage assembly and closing checks
before lifetime-policy integration. Do not rewrite the older preparation
assessment's five-unmatched flag: those records still lack preparation proofs
even though they now have independent custody evidence. Portable copy-only
replay, complete live ownership, operational policy, collection/recovery and the
full shared-state plan remain open.

Evidence is under `artifacts/shared-orphan-thermal-custody-20261106.local/`.
No service, source acquisition, model, Item, database,
equipment authority, pool limit or production resource allowance changed.
