# Historical links and replay dependencies

The archive catalog v2 distinguishes historical identity links from required
replay paths. This corrects transitive retention of the complete publication
and opportunity history without changing original state or checkpoint bytes.
It does not authorize deletion or assign evidence expiry from forecast validity.

For a state, `previous_state_id` is a historical link. Publication compares the
identity with the current state for compare-and-swap ownership; state validation
checks its digest shape. Neither recursively reads ancestors. Advisory replay
retains `previous_report` inline in its original capsule. Current pointer to
current object, original/confirmation to state, input blobs, weather originals,
and numerical/physical-state references remain required dependencies.

For an opportunity checkpoint, `previous_checkpoint` is historical only in
`captured`. `_read_for_input` follows at most three within-opportunity phases and
stops at captured, even when that captured checkpoint names a prior opportunity.
Preparing and prepared predecessor links remain required. No recovery check or
publication clock was changed.

Catalog rows preserve `historical_paths` and their resolved physical object IDs
(or null for an unavailable historical object). `required_paths` and
`dependencies` describe replay closure. A missing required path still refuses
capture. Historical identities remain visible even when their bytes are absent;
the catalog no longer confuses that condition with an unavailable replay input.
The schema changes to v2. Old v1 catalogs retain their original source-bound
interpretation; they are not silently revalidated as v2.

A read-only probe at 23:35:38 UTC verified an actual preparing/captured
opportunity chain while forbidding reads of the preceding opportunity. It also
replayed the confirmed advice from state f357e6b6 while forbidding reads of its
predecessor a48deb36. The original head and state bytes remained unchanged,
advice matched exactly, and both forbidden-read counts were zero. It took
4.77 seconds, with no model evaluation, source query, file deletion or production
change. Evidence:
`artifacts/shared-retention-predecessors-20261103.local/ORIGINAL_READ_BOUNDARIES.json`.
This proves the inspected actual readers, not completeness of all external
history consumers.

The protected-plan wrapper still supplies unknown lifetimes for every object,
which protects them as roots. Unknown consumer/lifecycle qualification remains
false, and execution remains unauthorized. A fixture with explicit expired
lifetimes shows the current pointer still protects its actual object while an
unreferenced historical state can become a candidate. That fixture is not a
live expiry policy. Remaining work is a complete consumer-root/lifecycle policy,
actual bounded catalog qualification, race-safe collection/recovery and
sustainable capacity verification. No production archive has been collected.

Validation: seven individually bounded catalog, weather-custody, lineage,
ownership, monitoring, score-custody and advice suites passed 92 checks. Weather
and score suites took 45.66 and 61.89 seconds respectively; every job retained
the 90-second bound. The earlier combined batch timed out and is not counted as
passing. An initial collection attempt omitted the weather fixture directory
from PYTHONPATH; that invocation failed collection and was corrected without
changing tests or production code. The initial catalog/retention/publication
batch passed 57 checks before the additional explicit-lifecycle regression.
`REGRESSION_RESULTS.json` and per-suite logs retain the final results;
`SOURCE_VERIFICATION.json` pins the source and actual-original probe. Strict
OpenSpec and whitespace checks passed. No runtime release or collector was
selected by this change.

## Live catalog and scorer-root qualification

The v2 read-only scan completed at 2026-11-03T23:42:38 UTC in 71.99 seconds,
within the existing 90-second managed job. It began after the scheduled writer
became idle, with time remaining before the next capture. Original signatures
revalidated. The actual archive contained 7,564 objects / 1,147,518,519 bytes,
25,790 required replay edges and 1,743 historical links; all historical targets
were present. The unchanged limits are 16,384 objects / 2,147,483,648 bytes.
Every unknown lifetime remained protected, yielding zero collection candidates.
Evidence: `LIVE_CATALOG_V2.json`, `LIVE_PROTECTED_PLAN_V2.json`, and
`LIVE_CATALOG_VERIFICATION.json` in the evidence directory above.

The existing shared energy and thermal retention readers both qualified against
that catalog. Each references six forecast states and has five retained score
revisions across six indexed origins. The thermal proof also retains 40 raw
query-file references. Revalidation and composition at 23:44:43 produced 14
score roots and 16 pending-outcome roots (these sets can overlap). These are
physical object/confirmation roots, not counts of independent predictions.
`ENERGY_CONSUMER_ROOTS_V2.json`, `THERMAL_CONSUMER_ROOTS_V2.json`,
`SCORE_PROTECTED_PLAN_V2.json` and `SCORE_ROOT_COMPOSITION.json` preserve exact
identities. Scorer inventories qualify those consumers only; current/rollback,
legacy weather/component scoring, fit, experiment, explanation, feature and
analytics consumers still need complete cross-store composition and lifetimes.

The byte cap is 53.4% used, leaving 999,965,129 bytes; 8,820 object slots remain.
Comparing the verified 2026-11-01T15:02:55 snapshot with this one gives mean
observed growth of 16.34 MB/hour over 56.66 hours. Holding that rate constant
would reach the byte cap in 61.2 hours and the object cap in 82.2 hours. This is
a two-snapshot capacity scenario, not a forecast: the producer mix changed and
future growth is not qualified. `CAPACITY_SCENARIO.json` pins both measurements
and the calculation. It motivates finishing retention, not raising limits or
inventing expiry. No collection, model activation or production-source change
occurred. Both scan and scorer-inventory handles finished successfully.

## Shared-energy score ownership follow-through

The calibrated owner's namespace map omitted the existing
`.shared-energy-outcome-v1.json.gz` format, leaving correctly retained shared
scores classified as unknown. It now recognizes that hash-named immutable
format under `outcomes`. This is namespace recognition only: content validation,
consumer roots, lifetimes and collection authority remain separate. The mutable
`shared-index.json`, malformed score names and thermal score files in the wrong
owner remain protected/unknown. All 18 ownership/inventory checks passed.

At 23:47:42 UTC, all five immutable score files in the pinned energy-consumer
proof were rehashed, totaling 129,944 bytes. Original file signatures and private
ownership checks passed, and their composition classified all five as recognized
immutable archive files. `SHARED_SCORE_FILE_CUSTODY.json`,
`SHARED_SCORE_OWNERSHIP_COMPOSITION.json`, `SHARED_SCORE_OWNERSHIP.json` and
`SHARED_SCORE_OWNERSHIP_VERIFICATION.json` retain that proof. It is explicitly
scoped to those retained revisions, not completeness of a later index or the
entire owner namespace. Thermal outcome ownership, its external queries and
other cross-store consumers still require composition. No file was deleted or
made eligible for collection by recognition alone.

## Thermal owner and original-query custody

The ownership classifier now accepts an explicit thermal owner and its existing
shared lock as a required pair. All owner roots must remain disjoint. Recognition
is limited to hash-named `.shared-thermal-outcome-v1.json.gz` files in that
owner's `shared-thermal-outcomes` directory. Mutable indexes and query archives
remain protected/unknown, rather than being implicitly made collectible.
Existing shared/calibrated callers retain their original two-owner behavior.
All 19 ownership/inventory checks passed, including missing-lock and overlapping
owner refusal and score-versus-query/index boundaries.

At 23:49:48 UTC the five thermal score revisions and all 40 original query files
from the pinned thermal-consumer proof were rehashed under its existing lock.
The 45 physical nodes total 131,589 bytes, with 40 score-to-query dependency
edges. Exact score receipt identities and query byte pins matched. Ownership
recognized the five score files and kept all 40 query files protected. Evidence:
`THERMAL_SCORE_FILE_CUSTODY.json`, `THERMAL_SCORE_OWNERSHIP_COMPOSITION.json`,
`THERMAL_SCORE_OWNERSHIP.json`, and `THERMAL_SCORE_OWNERSHIP_VERIFICATION.json`.
This qualifies the pinned score revision set and its query dependencies, not a
later index, all thermal files, complete cross-store closure, reader leases,
expiry policy or collection. No model or query execution, service change or
file deletion occurred. Shared-state dependencies remain bound by the earlier
thermal-consumer root proof and must be composed with these physical nodes.

## Recorded shared-state and score graph composition

The pinned v2 catalog, energy/thermal score custody and original-query custody
were composed at 23:51:20 UTC. A separately pinned binding artifact attaches
each of the ten score originals to its exact shared state and confirmation,
adding 20 cross-store edges while preserving the 40 thermal query edges and
all original graph metadata/provenance. Nothing was omitted to satisfy a bound.

The result has 7,614 nodes, 25,850 dependencies and 1,147,780,052 physical bytes.
All 1,743 historical links remain recorded. The largest local partition contains
7,564 nodes; output metadata is 11,244,269 bytes, below the unchanged 16-MiB cap.
The partitioned plan retains all 7,614 nodes and yields zero collection
candidates. Qualification took 0.92 seconds within the existing managed profile.
Evidence: `SCORE_STATE_BINDINGS.json`, `RECORDED_SCORE_STATE_COMPOSITION.json`,
`RECORDED_SCORE_STATE_PLAN.json`, and `RECORDED_SCORE_STATE_VERIFICATION.json`.

This is closure of the supplied recorded graphs, not a fresh lease on mutable
pointers or complete live consumer inventory. The former current pointer in the
catalog is a snapshot; ordinary publication has advanced it. Complete consumer
coverage, lifetimes, current revalidation, ownership composition and collection/
recovery remain required before any deletion.
