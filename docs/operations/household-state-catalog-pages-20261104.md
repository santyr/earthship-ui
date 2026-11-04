# Bounded catalog pages, November 4

Source checkpoint `c3f12a3` implements partitioned archive metadata in the
successor `.worktrees/shared-catalog-pages-20261104` worktree. The completed
snapshot's `88bcfa4` worktree, its original flat catalog and every retained
original remain intact. This is read-only audit infrastructure; no production
package, writer, model, equipment owner or collection policy is selected.

## Representation and bounds

The logical catalog remains v2. Its schema, field values, object ordering,
physical identities, replay dependencies, historical predecessor links and
canonical catalog ID remain unchanged. A v3 transport manifest references
individually identified page documents. The logical ID is computed by streaming
the same canonical JSON sequence, without constructing one large JSON wire.

Each document retains the existing 16-MiB limit. A normal page has at most 256
rows; larger row groups split before the document bound. The complete manifest
and pages have an explicit aggregate bound of 64 document budgets (1 GiB).
The original archive limits remain 16,384 objects and 4 GiB; existing planner
limits, including 65,536 graph edges, remain enforced. The new aggregate bound
is a format ceiling, not a tested latency guarantee for a 1-GiB metadata set.

Missing, reordered, rewritten, incomplete or inconsistent pages refuse.
Original required paths and historical links are resolved through the same
helper as the flat catalog. Cross-page closure, exact state/confirmation byte
pins, complete literal namespace and final source/directory signatures are
checked before accepting a catalog. The completed manifest is published only
after the pending set passes validation; cancellation retains unqualified
partial output rather than exposing a completed root.

`CatalogPages` is an immutable read view with a sized, reiterable object
collection and bounded path lookup. Existing catalog validation, protected
planning, lifecycle assessment and analytics census binding explicitly support
it. Path lookups reread pinned pages, not an unverified reconstructed index.
They cannot acquire sources, invoke models, renew clocks or authorize removal.
Unknown lifetimes and complete state/confirmation custody remain protected.

## Entry points

`household.state_archive_catalog_pages.write_catalog` exports an existing valid
flat catalog. It retains the flat reader's original bound and logical identity;
it does not make oversized flat JSON an accepted input.

`finish_capture(index, segments=..., segment_reader=..., directory=...)`
assembles the same logical catalog directly from bounded retained scan
segments. It reuses the original index/source/namespace checks and resolves
cross-segment dependencies without first building a giant catalog document.
Every input segment has an explicit original byte pin. `open_catalog` validates
the resulting manifest, pages and original filesystem signatures independently.

The existing `household_state_audit.py` accepts an optional
`--retention-catalog` directory together with its exact `--retention-store`.
Its v4 report writes `CATALOG_REFERENCE.json`, identifying the manifest by path,
content hash and identity, instead of serializing a giant flat artifact. The
existing flat v1/v2/v3 report modes are preserved. An incorrect store or a report
inside the metadata namespace refuses. Reference-only full census binding also
works through the existing Python API and preserves its explicit no-replay and
ended-lease qualifications.

Example operator read, under the normal resource launcher:

```sh
python3.12 openhab/scripts/household_state_audit.py \
  --retention-store /absolute/private-snapshot/archive \
  --retention-catalog /absolute/completed-catalog-pages \
  --retention-report-dir /absolute/new/audit-report
```

Use the existing supported Python 3.12 environment and measured adaptive memory
admission. The user authorized audit memory increases based on actual usage;
the 3-GiB host reserve, 6-GiB pool ceiling, sibling commitments, no-swap policy,
24-task limit and 90-second job body remain in force. Bounded pre-spawn waiting
is distinct from executing tests. Do not stop services or reset counters to
force admission. No per-document bound or archive data quota has been raised; the new
representation has a separate bounded aggregate metadata budget.

## Source verification

Initial tests establish the missing module. The first broad consumer run then
exposes a generator-count compatibility fault (74 passes, one failure); it is
corrected with a sized read-only collection. Final checks pass in separate
bounded selections: 146 catalog/scan/lifecycle/census checks, 42 operator/scorer
consumer checks, and 36 focused final page/consumer checks after adding bounded
lookup validation. These selections overlap; their counts are not a unique
whole-project test total. Initial failures and admission deferrals are retained.

Tests cover exact flat identity/row/plan parity, explicit lifecycle proposals,
confirmation pairing, full reference binding without numerical replay, wrong
stores, operator report isolation, changed/missing/reordered pages, duplicate
nodes, wrong dependencies/byte pins, incomplete segments, cancellation before
and after page preparation, final namespace races and per-document boundaries.
The boundary fixture lowers the test-only document ceiling; genuine production
metadata beyond the original 16-MiB flat ceiling is qualified separately.

Frontend geometry and numerical model training/replay were not rerun for this
observational Python change. No prediction-skill or physical-effect claim
follows from metadata parity.

## Retained actual catalog parity

The previous 11,467-object, 2,202,514,929-byte catalog exports to 45 pages. Its
largest document is 934,083 bytes. Every original row and the original logical
ID `eb02d86bb235482efb7092b1d7be6d26ca67c5e3943e38374fce9f7b1bbf6d08`
match exactly. All 745 dated analytics bindings and the complete protected plan
also match their retained flat results exactly. Every object is retained and
there are zero collection candidates.

Export, binding and protected-plan verification take 5.83, 17.63 and 25.28
seconds respectively. Their recorded peaks are 295,444,480, 396,988,416 and
437,075,968 bytes, with zero memory/OOM/PID-limit events. These are bounded
capacity/parity results, not a speedup claim.

## Fresh acquisition and qualification evidence

The fresh SELECT-only repeatable-read census at 19:00:52 UTC contains 753
references in 48 pages. The source copy completes at 19:01:24 UTC, retaining
11,637 objects and 2,250,900,076 bytes. Its source read lock is released within
10.03 seconds, before private verification or parsing.

That job requests up to 2 GiB but is admitted at 861 MiB based on then-current
host headroom and sibling commitments. Copying records file-cache memory-cap
pressure (10,019 max events), without OOM or PID-limit events. The subsequent
1,536-MiB private byte-verification job records 226 max events. These original
results remain distinct from parser and planner resource results; no zero-
pressure cold-copy claim is made.

Detailed fresh segment, flat-bound refusal/oracle, paged assembly, binding,
protected-plan, operator-CLI and live readback results are retained under:

`/home/sat/earthship-ui/artifacts/shared-catalog-pages-20261104.local/`.

`QUALIFICATION.json` and `REPORT.md` provide the final exact counts, wire sizes,
source pins, resource outcomes and limitations. Helpers and XML/log files retain
reproduction details. The completed source worktree is pinned for replay;
future Python edits should use a successor rather than rewrite that runtime.

## Remaining acceptance

This representation removes the single-document capacity constraint. It grants
no live collection lease or filesystem collection authority. A dated complete
analytics census cannot cover later inserts or unknown readers. Complete current
consumer/owner roots, their commit/reader coordination, approved original-clock
lifetimes, sustainable capacity and collection/crash/rollback recovery still
require qualification. All original S00–S22 acceptance remains normative;
metadata implementation and dated custody do not establish model accuracy,
physical commissioning, action effects or overall plan completion.


## Beyond-bound production metadata result

All 23 fresh segments complete, preserving 11,637 objects. The longest parsing
body is 19.70 seconds and their peak is 281,993,216 bytes, with zero memory/PID
limit events. A diagnostic observation of the unchanged flat assembly computes
its original v2 identity, then the original 16-MiB validation guard refuses
exactly as before. It does not publish or save an oversized flat catalog.

The canonical logical wire is 16,978,176 bytes, exceeding the old bound by
200,960 bytes. Direct paged assembly completes in 7.21 seconds and preserves
that independently computed ID exactly:
`a57c0d7405f3ba0ed5b3aa4631f52e975f3d716eaaab7d5b1ec9c080e92e8bb4`.
There are 46 pages; the largest document is 938,983 bytes. All internal paths
close without omitted rows, altered dependencies or a raised document bound.

All 753 dated analytics references bind in 17.93 seconds. Protected planning
reconstructs those bindings in 25.29 seconds, retains all 11,637 objects and
2,250,900,076 bytes, and proposes no collection. Assembly, binding and planning
record zero memory/OOM/PID-limit events. Their respective peaks are
119,504,896, 396,439,552 and 105,283,584 bytes. These results remain separate
from the original copy and private-byte-read pressure noted above.

The maintained operator audit completes in 11.43 seconds, writes its v4
manifest reference and plan, verifies the reference hash/identity, and records
zero limit events. This actual invocation is catalog-only; it correctly
reports no database completeness. The full 753-parent census binding is the
separate API qualification above. No numerical projection replay is claimed.

At 19:16:42 UTC, the unchanged live `4c16de3` producer has a confirmed, unexpired
19:10:15 forecast through its original 19:25:15 expiry. The sampled HTTP state
matches the original state exactly, and household-state/daily-PV GET routes
return 200. This bounded readback follows normal operation; no observer started
or restarted a model/service, changed equipment, or renewed a forecast clock.

The partitioned-metadata acceptance item is complete for source and these dated
real-data cases. This is not an installed source selection, a global reader
inventory, a lifecycle-policy approval, or permission to collect files.
