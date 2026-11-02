# Pre-issue forecast intake capture

The existing component writer has an opt-in capture phase for its source-handoff
path. It runs under the existing worker and intake lease before original decoder
qualification. It freezes inputs without executing models or publishing a new
forecast. The default source-only mode remains unchanged. This source is not
selected in production.

`--shared-independent-capture` requires the existing published shared-state owner
and source-handoff store. The phase reads the selected native deployment, cycle
and original forecast configuration, checks their literal deployment pins, and
uses that configured archive/site for the native near forecast. It neither calls
a provider nor introduces another source, timer or service. Selected weather and
PV owners are optional; explicit absence preserves available native and energy
originals instead of requiring a thermal plan or an unrelated specialist.

The private `earthship-frozen-forecast-intake/v1` capsule retains the entire
original source handoff, its typed forecast input snapshot, exact selected PV
profile/model/physical configuration bytes and runtime manifest, and optional
native calendar originals. When selected weather is available, its existing
pre-issue retained blob is referenced rather than duplicating its full archive
sources. Without that specialist, the original native forecast is retained
directly. Neither case grants numerical selection or publication authority.

Both kinds of input use the existing content-addressed `weather-blobs` storage,
publication lock, object count, disk reserve and configured shared quota. No new
bucket is added. The original native handoff remains within its existing 1-MiB
bound; the new private capsule uses the existing 16-MiB blob bound. Neither quota
nor any service/job resource limit is raised. Actual readback/signature clocks
must establish retention by the issue time. Late completion leaves immutable
orphan evidence and no successful reference or forecast pointer.

Retained native geometry can be decoded from the exact saved calendar bytes
without opening a current cache or invoking astronomy. The existing calendar
validator still checks source identity, site, native runtime and original
availability. The archive catalog records the input capsule's weather-blob
dependency and original producer references. This closes storage edges; it does
not claim original numerical replay or complete consumer/retention qualification.

After capture, the existing consumer still verifies the original producer/runtime,
replays the original power decoder, updates physical facts, retains the existing
forecast and its expiry, and closes the intake lease before OpenHAB projection.
The writer reports a bounded retention reference and input identity separately.
A capture miss leaves that established source-only behavior available. A shared
source/resource refusal remains fatal on the existing common guard's recheck.
Capture itself does not run or approve a forecast.

Software evidence under
`artifacts/shared-independent-coordinator-20261102.local/` includes:

- `INTAKE_CAPTURE_CORE_FINAL_2.log`: 78 capture/source/writer cases in 7.49 seconds.
- `INTAKE_CAPTURE_FINAL_3.log`: all 17 final capture cases in 5.49 seconds,
  including the additional real-clock backdating refusal.
- `INTAKE_LEGACY_PROVENANCE.log` and `INTAKE_LEGACY_RETENTION.log`: all 15 existing
  independent-weather custody cases, split into unchanged 90-second jobs.
- `INTAKE_LEGACY_CATALOG_GEOMETRY.log`: 28 archive/geometry/mutation cases.
- `INTAKE_LEGACY_ARCHIVE_WEATHER.log`: 15 legacy weather-archive cases.
- `INTAKE_ORIGINAL_DECODER.log`: the actual isolated original decoder still
  loads its pinned globals and does not execute the current decoder.
- `INTAKE_CAPTURE_RETAINED_FIXTURES.log` and `intake-capture-fixtures-final/`:
  retained final synthetic capture, source, model and geometry originals.

These represent 138 distinct checks; the final capture cases overlap the core
batch. Original failed iterations remain retained: one test initially tried to
catalog a store before creating its required physical-state pointer, and the
first geometry capture passed a string where the existing private-file reader
requires a Path. The fixture ordering and capture path type were corrected.

Tests use synthetic observations and declared model/geometry fixtures. A
separate case uses the real current UTC/filesystem clock to prove pre-issue
readback, and another proves that a newly born file cannot be backdated into a
historical issue. Actual native deployment admission is explicitly stubbed in
the writer integration fixture; actual archive selection, source decoding,
retention and physical-state publication are exercised. No genuine source,
deployment, physical forecast accuracy or action-effect claim follows from
those fixtures. All jobs retain 256–768 MiB, 24 tasks and 90 seconds.

Remaining work is numerical preparation after qualified original decoding,
retained numerical-output/replay closure, one partial bundle committed by this
same owner, quota/lease/recovery qualification, measured genuine-input storage
and deadline capacity, compatible cold packages/configurations, and ordinary
runtime observations. The capture flag has not been enabled in production. The
full revision-4 S00–S22/Q01–Q34/G0–G7 plan remains incomplete.
