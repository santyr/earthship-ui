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

The remaining 92 segments completed through `run-batches.py` with at most
two concurrent, independently admitted 512-MiB jobs. Including the first
segment, all 93 cover the 5,929 indexed objects exactly once. All worker
resource-limit counters are zero. The coordinator completed in 1,119 seconds.

Four additional protected-plan cases pass against both the source and the same
frozen parser: all common-input versions produce identical direct/segmented
plans, and a retained consumer protects an otherwise expired blob. These are
separate from the earlier 146-case cold scope. Commit `014fead` retains them;
`PLAN_SOURCE_TESTS.xml`, `PLAN_COLD_TESTS.xml` and the cold fixture-source hash
manifest preserve their execution evidence.

## Complete assessment and resource qualification

Full assembly assigns 2,267 original lifetimes: 479 common-input v3 records,
483 weather-input v1 records and 1,305 checkpoint v1 records. The remaining
14,258 archive objects retain unknown lifetimes. Assessment identity:
`d8105149e0719d4c630f44a47ea6ceff8584af924ef735c4292267c12040c546`.

The initial assembly and planning attempts passed their logical checks but
reached the 1-GiB cap, recording 3,158 and 2,027 memory-max events respectively.
They remain resource-unqualified. Measured pool usage showed roughly 3 GiB of
file cache; the host had approximately 9 GiB available with zero sustained
memory pressure. Clean cached pages were released only from the 16,525 private
audit copies, preserving all bytes and signatures and touching no production
file cache. Repeats used fixed 3-GiB job caps under the unchanged 6-GiB pool,
host reserve, pressure and admission guards. The plan waited for admission
before it started. No counter was reset and no timer or service was modified.

Assembly repeated in 77.86 seconds, peaking at 2,258,214,912 bytes with maximum
process RSS 175,828 KiB. Planning repeated in 91.82 seconds, peaking at
2,368,933,888 bytes with maximum process RSS 202,816 KiB. Both record zero
memory/task limit events and reproduce the original logical output bytes
exactly. Resource-v2 receipts preserve memory-stat and RSS measurements.

The five-part protected plan covers all 16,525 objects, with a maximum local
plan of 8,323 nodes. It retains 15,089 objects / 3,539,499,705 bytes and reports
1,436 metadata candidates / 53,434,298 bytes under the unselected demonstration
policy. This plan does not supply a complete external/live consumer census or
filesystem-ownership qualification. Its global, live, operational-policy and
execution/collection flags remain false. Plan identity:
`c96baab92d206281ab222cc080a051a9ca489b580fdf0d242e43f41f0acba781`.

`QUALIFICATION.private.json` seals worker coverage, repeated result identities,
resource checks, frozen source hashes and preservation of the original dirty
checkout/index pairs, frozen scanner and deployed source checkout. Earlier
cap-reaching receipts remain linked separately. `ASSESSMENT_RESOURCE_V2.private.json`
and `PLAN_RESOURCE_V2.private.json` are the resource-qualified copies.

The live API separately returns HTTP 200 at 08:59:03 UTC with verified canonical
state identity, natural publication at 08:56:04 UTC, and weather/forecast valid
through 09:10:15 UTC. `LIVE_FORECAST_AFTER.private.json` records this observation.

The private 60-second policy is an unselected demonstration only. No live
producer, Item, database, service, model, equipment authority, collector or
operational retention policy was changed. Broader roots, lifetimes, live
ownership/session coverage and collection/recovery gates remain open.
