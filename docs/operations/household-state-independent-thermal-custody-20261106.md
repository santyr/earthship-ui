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

Evidence is under `artifacts/shared-orphan-thermal-custody-20261106.local/`.
Closed-source checks and actual validation of the five records are pending at
this source checkpoint. No service, source acquisition, model, Item, database,
equipment authority, pool limit or production resource allowance changed.
