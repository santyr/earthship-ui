# Weather scoring consumer retention

## Implemented source

Implementation revision `c8871e38a25152b9fdce6c11d1907cc7cf3ea95d` adds a
query-only, transactionally consistent census of the existing five shared-weather
SQLite tables. It opens an existing bounded private database with `mode=ro`;
it does not construct a queue, create a database/table, acquire observations,
score a forecast or change publication. Each table is bounded to 10,000 rows,
aggregate census metadata to 16 MiB and the existing database to 256 MiB.

The binder resolves every retained registration to its original cataloged
receipt bytes and dependency paths. Targets must reference registered receipts
and original declared row identities. Attempts and every retained score scope
must resolve their target; retained score identity/receipt/issue bindings must
match. It neither numerically replays a score nor asserts scientific validity.

Every registration remains a cross-store dependency regardless of score scope,
target expiry or whether its targets have been retired. Recovery also scans
not-yet-registered receipts; the complete dated catalog supplies those discovery
roots, without treating a recovery cursor as release authority. Actual retained
scores additionally supply score roots. Observation references remain explicit
with external custody unqualified. No reference is silently dropped to allow a
lifetime candidate through.

The protected planner accepts a detached census explicitly, refuses a census
captured after the assessment time, and merges the exact roots with its existing
consumer protections. The result preserves false live/global consumer and
collection flags. The closed SQLite transaction is a dated snapshot, not a
continuing reader/owner lease. Default calls remain unchanged.

## Source checks and initial discovery

The initial 11-check scope passes database-byte preservation, missing-database
noncreation, bounded reads, unknown-table refusal, orphan target/attempt/score
refusal and expired-receipt protection. Later scopes pass 63, 64 and finally
65 overlapping checks as all-scope scores, recovery discovery, callback mutation
and future-census refusal are added. These scopes are not summed as unique tests.

The 621-file cold namespace retains exact production bytes. The first cold
attempt stops during collection because a fixture import requests a test package
excluded from that production namespace. Test-only revision `361bec4` corrects
the import to the existing explicit fixture path; production bytes are unchanged.
Both attempts remain separate, and full cold results are recorded separately.

The corrected initial frozen-source run passes all 65 cases in 53.81 seconds
with a 148,459,520-byte peak and zero memory/task limit events. All 621 source
hashes and relative fixture inputs are checked before/after; production imports
cannot fall through to the mutable checkout.

A query-only transaction at 06:39:05 UTC independently discovers the actual
38,023,168-byte database with 1,480 registrations, 2,302 targets, 55 scores in
one scope, 41 attempts and one recovery cursor. Its observed journal mode is
`delete`. This schema/volume discovery is not typed source qualification, a
complete root binding or a live reader lease.

## Typed real census and memory correction

The typed query-only census at 06:55:29 UTC resolves all 1,480 registrations,
2,302 targets, 55 retained scores and 41 attempts against the dated archive.
All 408 not-yet-registered receipts are protected through recovery discovery.
There are 1,888 distinct cross-store roots and twelve receipt roots used by
retained scores. All references resolve; no catalog omission is accepted.
Observation references remain separate and their physical custody is unqualified.

The initial successful binding reaches its 512-MiB cap with 443 `memory.max`
events and zero OOM/task events. Its source/data output is retained but does not
qualify resource headroom. Revision `e68c91cf0be775cd1e36ac8ea698ebe733a8dc1c`
releases unused published-hour dictionaries after their complete original-byte/
identity checks; only scoring declarations and common lineage remain cached.
All 65 affected source checks pass again in 53.64 seconds; the new frozen
621-source namespace passes all 65 cold cases in 53.58 seconds with a
152,547,328-byte peak and zero limit events.

The independent real rebind consumes the exact original census bytes and clock.
It reproduces the identical 403,513-byte proof in 20.509 seconds, peaks at
274,083,840 bytes under the same 512-MiB cap and records zero memory/task limit
events. The original input SHA-256 is
`0ee0699a56156f9b1c5f9d5cd7398a4120c096e2963ddf807e8507a2a0c96262`;
the unchanged proof ID is
`1b10ed008afa1b42d42961248d963ab464a3821bb9ca8b8ee89596995cbc9212`.
The first memory-limit attempt and source namespace remain immutable. The
separate protected-plan check uses the census's actual capture time and unknown
lifetimes; it cannot silently reuse the earlier lifetime index's assessment
clock or source namespace.

Protected planning subsequently passes in 33.845 seconds, peaks at 201,940,992
bytes under its admitted 768-MiB cap, and records zero memory/task limit events.
It binds the exact original census/proof, uses five partitions with at most
8,323 local nodes and retains all 16,525 catalog objects with zero candidates.
Unknown lifetimes remain unknown. It does not combine a later census with the
earlier demonstration lifetime assessment. Plan ID:
`867abea77d4c4ecd8f9061e6c1caa34656eb5102c913adfc5a23d8b930d3d136`.

The original dirty checkout status/index fingerprints match their retained
baselines; frozen parser and selected production source revisions remain clean.
A separate live read at 07:02:03 UTC observes natural root
`b4a41f13b268bafc9fa5678af6540fb688863a3224033adfa8ad5bdc690a136a`,
published at 07:00:58 UTC with weather valid through 07:15:15 UTC, and successful
writer/capture last results. No audit action selects a service or source.

Complete qualification is sealed in
`artifacts/shared-weather-consumers-20261106.local/QUALIFICATION.private.json`,
SHA-256 `c6cf228457735fafc5dd0c19cd0cd998711d2c3f18261748876c3029b4b1d373`.

## Remaining qualification

Evidence is retained under `artifacts/shared-weather-consumers-20261106.local/`.
Typed cold-source capture and exact dated archive binding are separate from the
initial SQL discovery. A newer database census cannot be paired with an older
archive if it names originals absent from that archive; refusal must be retained
and a coherently dated copy/census acquired. Older lifecycle validation sources
and assessment clocks are not rewritten to fit a later census.

Complete live root/session coverage, observation custody, other domains and
lifetimes, operational policy and reference retirement, collection/recovery/
rollout and the remaining revision-4 acceptance gates remain open. Continue
preserving original sources/indexes and ordinary production publication. No
production service/source/policy is selected and no originals or database rows
are deleted.

The separate successor measurement artifact binds all 55 score claims in this
dated census to fourteen exact original files and qualifies private-copy
measurement replay. See `household-state-weather-observation-custody-20261106.md`.
The earlier consumer proof's false external-custody flag and sealed bytes remain
unchanged; the successor does not establish complete live/global ownership.
