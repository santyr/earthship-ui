# Observation-original publication binding

The existing state publisher supports an explicit retained observation original.
`assemble_observation_state` checks the exact predecessor, preparation chronology
and native observation order, retains the previous forecast unchanged, and requires
the caller's separately assessed advice/history. The prepared state declares an
`observation_original` component dependency. It grants no source or writer lease.
Original fields, source clocks and public operating context remain unchanged.

Under the existing publication lock, the publisher validates the actual retained
capsule, requires its exact typed snapshot, and checks original retention
availability, predecessor and producer. It independently repeats native ordering
checks, so bypassing the assembly helper cannot admit an older native reading.
Source/configuration selection, executing decoder qualification and actual owner
deadlines remain the caller's existing guard responsibilities.

The private `observation-originals/<snapshot_id>.json` marker binds that snapshot
to its identified capsule retention receipt. Its schema is
`earthship-observation-snapshot-original/v1`. The marker is durable before either
the candidate state or current pointer is exposed. Shared byte/object accounting,
disk reserve and interrupted-link recovery include this bucket. The publisher
rechecks marker and capsule after its checkpoint callback and before atomic
pointer replacement. Retention is not a physical confirmation or publication
receipt. Actual state-readback confirmation remains with the existing owner.

Later forecast/advice publications that retain the same snapshot inherit its
dependency and must load the existing marker. They cannot silently drop custody
or renew source clocks. A new writer revision may continue that original snapshot;
the original capsule's first predecessor remains its historical parent. The
publisher keeps existing marker bytes rather than retiming custody on retry.
Changing the snapshot requires its own appropriate source custody path.

The catalog registers state-to-marker-to-capsule edges and validates actual marker
and capsule correspondence. Unknown lifetimes remain unknown. Neither these
edges nor a successful read qualifies global consumer roots, numerical/binary
replay or collection authority. The public state/snapshot versions and closed
operating context do not change; the new component section contains only the
existing `available`/`reason` fields. It describes original custody, independently
of whether any physical field is still available at use time.

## Source and transaction checks

All 271 affected checks pass, including the 25 new transaction cases and existing
state, advice-original, source-handoff, observation, catalog/page/segment, blob and
archive-monitoring checks. Coverage includes missing/mixed/corrupt originals,
actual availability and predecessor refusals, per-native-clock ordering at both
assembly and publication, quota/object/disk reservation for markers, immutable
continuations, competing preparations and lost dependencies. Exact as-issued
forecast bodies survive observation advancement without model or advice calls.

Disposable child processes exit at two real transaction boundaries. Before
pointer exposure, the original pointer remains selected and retry reuses the
durable marker. After pointer replacement and directory fsync, the new state and
its original remain readable; an attempted old-predecessor recommit refuses
instead of relabeling the publication or regenerating a forecast. Interrupted
evidence is retained, not treated as an issued prediction or silently discarded.

Evidence is private under
`artifacts/shared-observation-publication-20261105.local/`. Jobs preserve measured
512–1024 MiB/24-task/90-second admission, the 3-GiB reserve, 6-GiB pool and no swap.
No production archive, Item, service, model/source selection or equipment changed.

## Integration and release boundaries

This source capability is not installed. A live new snapshot still requires
current selected-source/configuration/runtime qualification, original acquisition,
history/advice assessment and the existing sole-owner consume path. The common
forecast intake currently assumes its own physical frame remains current. Fast
observations must not cause that controller to discard a valid frozen forecast
opportunity or substitute later inputs into it. That coupling and signal claim/
admission/recovery behavior require separate implementation and fault tests.

The new marker namespace also requires compatible archive tools and a separately
qualified forward/rollback pair. Structural public-reader compatibility alone
does not qualify old writers: they do not inherit this new custody dependency or
account for its bucket. The prepared monitoring-only candidate and rollback stay
unchanged and must not be reused as an observation-feature rollback package.
Complete capacity/lifetime, rollout, natural-operation and full-plan gates remain
open, including S02/S03/S05/S20/S22.


## Actual retained-receipt probe and older reader

Signed source `1932de0006ddb64391cd297d02fadd54b502b54e` completed a private
publication at `2026-11-05T02:16:27.070094+00:00` using the previously retained
real PowerSnapshot receipt. A synthetic empty baseline supplies the isolated
current pointer; no production state is copied or replaced. This is a source-only
probe with explicit empty history and withheld advice, not a fresh telemetry
collector or a qualified operational consume.

The actual marker is present while the prior disposable pointer remains selected.
The new source state then commits and a second ordinary state publication inherits
its marker without a new retention argument. Marker bytes and mtime are identical;
the source's original native clocks, digests and epochs also remain identical.
All nine physical fields are unavailable at this later clock. No TTL was renewed.
Flat/paged catalog identity agrees and protected planning keeps every original.
`ACTUAL_PUBLICATION_PROBE.json` retains identities and scope separately from tests.

A new interpreter using the actual older immutable packaged publication,
contract and field modules accepts the exact new public state body. Module paths
and byte hashes are retained in `OLD_READER_STRUCTURAL.json`. This proves only
read-only structural compatibility; it does not qualify the old writer, its
archive accounting, full binary/source environment, rollback or production
selection. Those flags remain explicitly false. The source/controller/history/
advice and storage-aware rollout boundaries above remain mandatory.
