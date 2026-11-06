# Explicit blob lifetime contracts, November 6

Source commit `a622663bd197d0cb59323b99e1b5827ee19d9abd` adds lifecycle
policy v2. A blob rule must name its embedded payload schema explicitly.
Registered common forecast intake versions 1–3 and frozen weather input
versions 1–2 use their original `captured_at`; forecast checkpoint versions
1–2 use `recorded_at`. Existing domain validators verify matched payloads.
Compressed wrapper bytes, expanded byte identity, canonical payloads and
file signatures are checked. File age and forecast expiry supply no clock.
Other schemas retain unknown lifetimes. Existing policy-v1 contracts remain.

Segment v2 records every inspected object, including unregistered payloads
with no assignment. Assembly requires complete nonoverlapping coverage,
unchanged parser sources/catalog, and exact assignments recomputed from
original bytes and clocks. Omissions and forged assignments are refused.
This does not establish complete live consumer coverage, select an operational
policy, authorize collection, or resolve prepared/thermal-result parent lineage.

## Inventory evidence

Private `artifacts/shared-blob-clock-inventory-20261106.local/complete/`
contains twelve completed inventory segments and a sealed aggregate:
`QUALIFIED_INVENTORY.private.json`, identity
`ac2cfff6fd902ed8974f5a40a2007ddc8ba871c537bf0f4a6a892314a26cbd37`.
All 5,929 blobs in dated catalog
`974d9c8d0f2382f18ffcef483c476eca0291a3315da9e6b54b439c6306f206cc`
are covered exactly once. Segment identities, script hashes, recorded source
checks and zero resource-limit events were checked before aggregation.

Largest stored classes are preparation records (757,523,092 bytes), thermal
results (658,003,017), opaque/non-object payloads (339,934,720), common frozen
inputs (194,718,460) and weather inputs (134,300,245). This inventory discovers
types and clocks; it does not qualify clock semantics or assign lifetimes.

## Tests and frozen execution

The initial affected source scope passed 92 checks; the expanded blob scope
passed 20 checks, including original weather/checkpoint clocks and malformed
payload rejection. The frozen 624-source closure passed all 146 cold checks
across blob, state/weather lifecycle, segmented assembly, partitioned planning
and archive scanning. Cold execution took 77.58 seconds, peaked at 188,289,024
bytes under a 1-GiB cap, and recorded zero memory/task limit events.

Evidence is in `artifacts/shared-blob-lifecycle-20261106.local/`: source manifest,
`SOURCE_TESTS.xml`, `COLD_TESTS.xml`, `COLD_RESULT.private.json` and logs.
Frozen `closed/sources` must remain unchanged. Tests use synthetic fixtures;
they do not substitute for actual archive or live qualification.

## Dated actual execution

The complete inspection index covers 5,929 blobs. Index creation took 19.17
seconds, peaked at 119,422,976 bytes and recorded zero limit events. The first
64-object segment took 24.58 seconds, peaked at 170,860,544 bytes and recorded
zero limit events. It assigned 35 validated lifetimes and retained 29 unknowns.

The remaining 92 segments were started through `run-batches.py` with at most
two concurrent, independently admitted 512-MiB jobs. At this documentation
checkpoint they are still running. Do not treat a partial index or segment set
as a complete assessment. Full segment coverage, assembly, protected-plan
verification and final resource/source preservation checks remain required.

The private 60-second policy is an unselected demonstration only. No live
producer, Item, database, service, model, equipment authority, collector or
operational retention policy was changed. Broader roots, lifetimes, live
ownership/session coverage and collection/recovery gates remain open.
