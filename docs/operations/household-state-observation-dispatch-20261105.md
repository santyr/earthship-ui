# Observation readiness and single-attempt dispatch

## Source lifecycle

`--shared-observations --shared-observation-capture` runs bounded physical
acquisition and retains the exact original capsule/request. The same worker
exclusion covers capture and source qualification. It releases `worker.lock`
before exposing `observation-capture-ready.json`; this invocation does not
publish facts, ingest history, refresh advice or deliver a projection.

Ready/claimed pointers use a closed, identified metadata contract binding the
exact immutable request and its original clocks. The common archive inventory
counts both controls. Flat, paged and segmented catalogs register
control -> request -> original dependencies and check actual cross-references.
Control filenames must match their payload type; forecast and observation
namespaces cannot be interchanged.

`--shared-dispatch-observations --shared-observations --publish` enters a cold
metadata path before numerical-worker imports. It atomically moves one ready
pointer to `observation-capture-request.json` under common publication exclusion
before calling the existing launcher once. The launcher arguments retain the
production role, 256-MiB minimum/768-MiB preferred memory, 24 tasks and 90 seconds.
The admitted worker receives the exact `--shared-observation-request` identity.
This source contract does not qualify startup permission for an unselected
release; actual installation/admission remains a separate gate.

An absent ready signal does not fall back to an old claimed request. Admission
refusal, child failure, unknown exit or interrupted supervision leaves the exact
request available for explicit recovery without another automatic admission
attempt. An expired signal is claimed off the watched path and retained without
launching a child or extending its original deadline. Malformed or older ready
hints are retained off the watched path as interrupted metadata, preventing a
`PathExists` loop; their immutable originals remain untouched.

Successful worker recovery acknowledges only matching operational pointers.
Newer signals survive. Acknowledgement failure reports separately from the
actual publication result and leaves the claim available for diagnosis/recovery.
Direct observation mode retains its normal publication/projection exclusion;
capture-only mode skips projection. Ordinary forecast dispatch rejects mixed
observation flags before it can consume a forecast signal.

## Evidence and boundaries

**252 distinct checks pass**, including 41 new cases and 211 existing cases:
137 metadata/forecast-dispatch/catalog/request checks, 102 worker checks and 13
exact-recovery checks. Final jobs completed in 12.05, 53.82 and 66.96 seconds.
Earlier overlapping runs are retained but not added. The original audit
512-MiB minimum/1-GiB preferred, 24-task and 90-second bounds stayed unchanged;
ordinary shared-pool deferrals were honored without forced admission.

Private software logs and source hashes are retained under
`artifacts/shared-observation-dispatch-20261105.local` in the main workspace.
Cases use real disposable files, catalogs, publication and history, with fixture
source/stage/selection boundaries. A launcher callback runs the actual worker
for the capture -> ready -> claim -> publication -> acknowledgement check;
production admission itself is an injected boundary in that case.

Real child processes exit immediately after ready or claim metadata is renamed
and its directory fsynced. Exact pointers and originals survive, and a claimed
unknown outcome does not automatically launch again. Another real child holds
the metadata lock while the claimant waits within its existing ten-second
budget. These prove process interruption/locking, not power-loss or live service
acceptance. A separate cold script process forbids numerical-worker imports and
successfully handles absent readiness without entering those modules.

The qualification covers quotas/object counts/disk reserve, expiry, malformed
signals, mixed modes/types, newer-signal preservation, admission/child outcomes,
readiness failure and acknowledgement failure after actual private publication.
No permission, resource limit or retry policy is relaxed to make a test pass.

## Actual-source isolated lifecycle probe

Committed source `e56b856216b46f8824292f297ac591e2899af19e` completed actual
read-only acquisition and ready exposure at **2026-11-05 06:41:56 UTC**. The
private store had no current pointer and no history ingestion at capture return;
the actual worker lock was released. A separately admitted audit job then claimed
that exact ready signal and exercised the existing worker's delivery mode, with
physical acquisition forbidden. It published and confirmed a private root,
recorded history, acknowledged both operational pointers and made zero admissions
on a second dispatch call. Original capsule/request bytes were unchanged.

The dispatcher launcher boundary was an injected callback inside that admitted
audit job. Its production command prefix and exact request were checked, but
production startup/admission and installed path-unit behavior were not exercised.
No forecast or advice was present in the private archive. This qualifies actual
inputs and private lifecycle behavior, not installed automatic operation.

Six energy fields were available at original preparation; two unsupported-clock
and one source-unqualified field stayed unavailable. The private publication at
**06:42:27 UTC** was **33.447 seconds** after snapshot preparation. Five fields
remained qualified then: inverter AC power had crossed its original short expiry.
That deadline was preserved, not renewed. The separate-job/tool handoff is not an
installed latency estimate, and acceptable coupled cadence remains unproven.

Production pointer digests and native selections matched in the bounded
before/after reads for each phase. No production store, service, timer, release
selection, projection or equipment was written. The exact probe results,
originals, publication-freshness assessment and launcher-boundary statement are
retained privately in the dated dispatch artifact directory. Nested custody
files must not be chmodded or rewritten.

## Remaining full-plan gates

No service, path unit, timer, release selection or production state/history was
changed. The CLI modes and metadata protocol are source implemented; an installed
automatic source event route, guarded production startup, compatible forward and
rollback packages, cold installed closure and natural operation remain open.

Both observation phases still share the existing worker exclusion with forecast
preparation. The coupled schedule must demonstrate acceptable observation delay
during long numerical work and preserve original forecast inputs/deadlines. A
predecessor change during computation remains a refusal; this change does not
rebase numerical results or claim that coupled cadence is solved. All broader
S00-S22/Q01-Q34/H01-H06/G0-G7 requirements and equipment boundaries remain intact.
