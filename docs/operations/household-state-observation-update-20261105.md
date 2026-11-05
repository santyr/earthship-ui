# Observation-only preparation source qualification

`household/observation_update.py` prepares a bounded immutable input capsule from
an existing complete `PowerSnapshot` receipt and `PreparedEnergyConfiguration`.
It reuses the original power/BMS/AC decoders and the existing typed field adapter.
It acquires nothing and requires no forecast issue, handoff, weather product or
numerical model. This supplies the preparation step for the independently
arriving observation route identified in the cadence diagnosis.

The capsule retains original raw receipts, decoder manifest, configuration,
declared producer revision, expected preceding state ID, actual preparation clock
and the exact derived typed snapshot. Its canonical `update_id` binds that whole
document. The 1-MiB bound is explicit; oversize input refuses preparation rather
than widening an archive or resource budget. A detached immutable snapshot can
be passed to the existing state assembler. The original forecast remains a
separate parent; it is never included or recomputed by this preparation.

Native observed/receipt/availability/expiry times and source epochs stay original.
Preparation at a later clock marks expired observations unavailable; it cannot
refresh their TTL. Declared bank context is projected from its original bytes at
that assessment time and remains a declaration, not capacity calibration. Missing
domains remain partial. A source's absent physical clock stays absent.

The typed adapter adds explicit `retain_incomplete_sources=True`, requiring
`include_unavailable=True`. This preserves native unavailable fields whose
evidence has no validity/observation clock, including original missing reasons
and raw source references where available. Default behavior stays unchanged.
The capsule uses that option; historical replay and selected source call sites
do not opt in. Preparation metadata stays in the private capsule so the existing
closed public operating-context schema remains intact.

## Verification

All 162 affected tests and two subtests pass: new capsule/source/default-mode
checks, original power/configuration/publication/handoff behavior, receiver
temperature context, charger context and independent energy bundle contracts.
Checks cover changed raw receipts, forged derived values, wrong runtime or
predecessor, future configuration/acquisition, mutated caller/returned data,
canonical/byte bounds, unavailable native PV/BMS fields, missing physical clocks,
expiry and no acquisition/model/advice calls. A real state-assembly check advances
the snapshot while retaining the exact original forecast bundle, IDs and clocks.
It does not prove numerical skill or operational activation.

Initial method testing retained 19 passes and two failures: the missing native
field was being omitted and extra preparation metadata violated the public
context contract. Both were corrected without weakening that contract. A later
test invocation named a nonexistent historical test path and ran no checks; its
diagnostic is retained, followed by the successful complete invocation.

A separate GET-free comparison reads one actual retained source frame and the
selected immutable adapter. At the original frame's interpretation clock, the
default adapter output is byte-for-byte identical to the selected version.
`LEGACY_PARITY.json` binds both method files, original handoff/power receipt and
snapshot identity. This is one original replay case, not an assertion about all
historical versions or continuing live observation availability.

Private evidence and source checksums are in
`artifacts/shared-observation-update-20261105.local/`. Qualification uses measured
512–1024 MiB/24-task/90-second job admission, preserving the 3-GiB host reserve,
6-GiB pool and no-swap rule. One job deferred until normal admission succeeded;
no admission or service policy was weakened.

## Remaining route and release work

This is an in-memory preparation contract. No production intake, archive schema,
readiness signal, writer, timer, Item or source selection is installed or changed.
Matching the supplied runtime/predecessor in `replay_observation_update` is an
original-content check; it does not qualify current executing code, selected
source/configuration, freshness at use time or publication permission.

The existing owner still needs to retain the capsule under the shared aggregate
quota, expose its actual receipt/availability, bind archive dependencies and
recovery, and consume it with fresh source/configuration/predecessor/deadline
guards. It must reassess advice against current facts and original forecast inputs
through the existing policy owner. Signal claiming must precede resource admission
and survive refusal without adding another publication owner or per-model poller.
Complete source/profile packaging, paired rollback, private interruption/parity
qualification and natural fresh observation-to-state execution remain required.
The prepared monitoring-only release remains separate and unchanged. This source
work does not authorize its pending live controller rehearsal or close S02/S05.


## Actual retained-input preparation and cold replay

Signed method `f67ba3542cf03b9ac86c84522634493a098216d2` prepared a 190,229-byte
private capsule at `2026-11-05T01:32:02.801664+00:00` from actual retained source
receipt `144cb08ae2cce3be89d1b4ca24a92abd7ec5f1b56eb0459bdce66b500dcfcd82`.
The original source and operational pointer remained stable through the check.
The unpublished candidate snapshot has nine fields, all unavailable at that
actual later assessment clock. This confirms that preparing an old receipt does
not restore expired physical availability; it does not demonstrate a new fresh
source feed. Its original forecast bundle was retained exactly.

A separate fresh interpreter reconstructs and replays that exact capsule without
changing its bytes or ID. `ACTUAL_PREPARATION_REPORT.json` and
`COLD_ACTUAL_REPLAY.json` retain the independent checks. The diagnostic candidate
withholds advice and records no history; neither action changes production.
Executing decoder-runtime closure and current source selection remain explicitly
unqualified, and no archive retention or publication authorization is inferred
from declared manifest/predecessor equality. Complete runtime, custody, advice,
history, owner wiring and fresh-input qualification remain required.
