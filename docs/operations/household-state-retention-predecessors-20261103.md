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
