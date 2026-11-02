# Independent thermal intake: source audit and next implementation boundary

Current implementation update (November 2, raw collector slice):
`SharedThermalCollection` now adapts one segmented native backend collection to
the common physical collector's supplied `native_reader`. It tightens the
existing backend deadline to the original physical lease and retains original
guards/request limits; started collection cannot be retried. The default common
collector remains unchanged until orchestration explicitly supplies the adapter.
`shared_temperature_points` replays the complete original query, clips its raw
rows to the current 120-second window plus one carry row, and requires the old
point codec to return the identical final receipt for each role. NULL/invalid
barriers and original snapshot strings are retained. Raw thermal inputs remain
separate from measured point packets, including the existing latent mass recipe.

The actual fixed production query projected in 1.325 seconds; its three point
packets total about 69 KB instead of repeating the full history inside the
original 1-MiB physical receipt. Every query byte and selected receipt remained
unchanged. This is historical source compatibility only. Fresh acquisition,
conditioning, one forcing selection, explicit common history-feature lineage,
coordinator wiring, cold packaging, complete retention and live recovery still
require qualification. The older sections below describe the preceding source
audit and its remaining full-plan obligations; they do not override this status.

The original revision-4 S02/S06–S08/S13/S18/S21 requirements remain normative.
Do not equate the privately qualified weather/energy strand with the completed
shared graph. Thermal preparation is still explicitly unavailable there.

## Existing numerical authority to reuse

The home already has native thermal predictions. Reuse their original selected
model and kernels; do not create a replacement predictor or fit/promotion path.
The actual source interfaces are:

- `native_model_serving_receipt.load_serving_selection`: constructs an opaque
  owned selection from an externally pinned deployment, verifies the actual
  stage/configuration/receipt/helper and candidate identity.
- `native_model_serving_receipt.read_serving_model`: rechecks original files and
  receipt, reusing only earlier numerical admission. No manually minted
  `ServingModel` or `OwnedServingSelection` is permitted.
- `native_thermal_forecast.build_serving_capture`: invokes the existing selected
  numerical kernel over original inputs, geometry and optional conditioning.
- `household.thermal_model.prepare_serving_native_projection` and
  `household.weather_context.prepare_serving_native_cycle_contexts`: existing
  adapters over an already computed original capture. Calling those adapters on
  a completed legacy forecast is compatibility/replay, not independent intake.

The actual core helper has an exact executing-source location/runtime binding.
If the common coordinator cannot construct that owner from its reviewed file
closure, execute the original kernel through its pinned original interpreter/
source context, as done for original physical-decoder admission. Do not override
helper hashes, use an unverified constructor substitute or copy a release PASS.
Such execution must remain a node of the common owner with frozen inputs,
bounded inherited resources and durable original outputs, not another publisher.

## Missing source custody

`ObservingBackend.collect()` receives the parent's original `inputs`, then calls
the existing household collector, and returns the parent's inputs. Its retained
collection currently contains the household collector's originals, not the full
parent thermal input packet. This is the earliest existing bridge to retain
already acquired parent inputs; no additional SQL/OpenHAB collection is needed.
The parent data must be retained before inference and before the original issue.

`SourceLiveBackend._collect()` retains original native query paths and supplies
forecast/current/origin-temperature/action inputs. Native operation also supports
a segmented source profile. Preserve the actual profile and all corresponding
original query bytes/bindings; do not flatten those profiles into guessed values.
Native mass initialization may be derived from history. Keep its distinction
from the measured mass-proxy observation and preserve the original causal recipe.

`native_thermal_live.publish_cycle()` already chooses geometry and the verified
serving model, collects inputs before issue, optionally captures weather
conditioning, reads eligible monitoring evidence, and invokes the numerical
builder after issue. Each of those input/authority dependencies must be frozen
and identified before common computation. Missing optional conditioning is an
explicit local capability state, not permission to substitute a later report.

The current `FrozenForecastIntake/v1` has native forcing, weather retention,
component selection and geometry but no thermal selection/input retention. Add
an explicitly versioned contract rather than smuggling a completed thermal
output into these source fields. Keep v1 exact replay intact.

## One collector and one coherent graph

Retaining the parent's existing raw inputs can be a reversible transition bridge.
It is not the final collection architecture. Final ownership extends the common
HouseholdSnapshot collector and retires duplicate operational acquisition and
legacy numerical publication. The native specialist must consume the common
frozen source context; thermal failure must not prevent otherwise capable
weather/energy preparation. The model selector cannot permanently depend on a
retired legacy forecast unit as its only authority.

Parent thermal forcing is currently selected earlier than the late household
power capture. The independent intake currently selects native forcing again
from the archive. Preserve actual cutoffs while resolving that duplication:
choose one original forcing/source selection for the common graph, or explicitly
retain a justified feature variant with original lineage. Do not replace an old
original with a newly selected forecast and call them the same input.
The optional thermal weather-conditioning source also needs explicit lineage
and point-in-time checks against that common forcing. A completed/newer weather
publication must not be backdated into preissue thermal inputs.

Retain raw observations, historical-temperature context, geometry and admitted
model identity independently. Missing indoor inputs should withhold thermal
products while preserving supported weather/energy; a shared source/ownership/
resource refusal must still abort globally. Recheck source stability and models
on restored preparations without rerunning known completed kernels. Unknown
started execution remains a refusal to recompute.

## Bounds and qualification still required

The legacy household originals cap is 1 MiB. Existing forecast/weather capsules
are separately bounded and share actual quotas/locks. Measure real parent input
sizes before adding fields: a full native forecast contains original source data
and cannot simply be duplicated into that 1 MiB packet. Any retained thermal
capsule/reference must use verified preissue file birth/readback, closed schemas,
original-preserving recovery and complete dependency/count/byte accounting.
Do not increase limits or exclude new storage buckets from the existing quota.

The 24-hour baseline and separately qualified 72-hour extension remain distinct.
Current frozen geometry permits at most three calendar packets; a rolling
72-hour interval can require four civil dates. Resolve this contract explicitly
before claiming complete multiday coverage, including DST boundaries. Ten-day
weather presentation does not qualify a 72-hour physical forecast by itself.

The 20:00 optimized private recovery succeeded in 84.384 of 90 seconds. That is
improved headroom in one sample, not sufficient sustained capacity acceptance.
Preserve source/resource verification while eliminating redundant transforms;
do not remove original physical-decoder admission merely to save process cost.

Next implementation must add source/selection custody, actual owner construction,
common numerical output/lineage and restart support, with exact old/new kernel
parity and genuine preissue publication/replay/fault qualification. Keep passive
solar geometry and existing shade/vent assumptions explicit. Historical indoor
and environmental evidence exists; absent shade-state labels cannot prove
shade-specific insulation or action effects. No equipment actuation or new load
approval follows from this work. Finish the original scenarios/advice/learning,
consumer migration, retirement and handoff gates after the full graph works.

## Implemented source primitive, November 2

`household/thermal_inputs.py` now supplies `FrozenThermalInputs/v1` and the
`freeze_thermal_inputs` factory. This is an input primitive, not an integrated
thermal node or a live producer. Its canonical metadata contains the exact
original input/model/geometry/report/conditioning documents and per-file source
identities. Immutable query bytes travel in a separate tuple, avoiding base64
expansion or duplication inside the JSON metadata. The tuple is part of the
validated object and cannot be omitted when restoring it.

For segmented inputs, the original binding observer enumerates the manifest and
every child. Fileless replay uses the existing `SharedTemperatureSource` byte
interface and original public replay codec. The complete original context and
all three selected grids must match. Compressed-v2 inputs retain the original
gzip containers; only that lossless envelope is unpacked locally, using the
original container constants, while the existing `replay_temperature_source`
continues to own native receipt decoding/selection/barrier/freshness semantics.
No thermal equations, candidate admission or prediction kernel is copied.

The primitive checks the original one-minute input opportunity, aligned issue,
source birth and stable signatures, exact forcing geometry grid, sensor epochs,
monitoring evidence, actual original serving model and optional conditioning.
`verify_dependencies` freshly verifies the real model, all original query files
and original conditioning bindings. Fileless byte replay alone grants neither
serving authority nor permission to ignore those dependencies.

The 16 MiB metadata ceiling does not enlarge existing source limits: query
buffers retain the original 24,000,000-byte aggregate limit, per-segment bound
and maximum manifest plus three children. Model and conditioning file references
remain subject to their original admission/custody checks. Durable retention must
still account for these references and all new byte buffers in the common quota;
there is no thermal storage bucket, new quota exemption or legacy packet change.

Evidence is retained in
`artifacts/shared-thermal-intake-20261102T2018.local/`:

- `thermal-input-regression-tests.log`: 22 checks passed, including original
  native serving/segmented binding regressions. New tests use synthetic native
  admission/query fixtures, with synthetic historical query birth times declared
  in the fixture. They do not qualify actual preissue operation.
- `RETAINED_QUERY_REPLAY.json`: a fixed original 20:15:15 UTC capture reproduced
  all three grids from its manifest and two segment files, 636,926 stored bytes.
  Original capture and source files were unchanged. This is an actual retained
  source-format compatibility check, not a new forecast, model construction,
  retrospective preissue claim or publication qualification.

Next integrate the separately bounded original buffers with existing complete
quota/retention ownership, version the common intake and connect the genuine
original thermal owner. Preserve conditioning selection clocks and remove the
parent collector dependency only after the common collector covers its inputs.
Complete numerical parity, original replay, process-kill restoration, actual
preissue publication and sustained capacity qualification before selection.
All original revision-4 requirements remain open where not individually proven.

## Durable thermal storage in the existing owner

`household.weather_originals` now owns `retain_thermal_inputs`,
`read_thermal_inputs` and `validate_thermal_retention`. Thermal data uses the
existing `weather-blobs` namespace, lossless blob encoding, `publication.lock`,
complete archive inventory, 16,384-object ceiling and selected byte budget.
There is no separate thermal store/quota. The common encoder was extracted
without changing existing weather/forecast blob bytes or input receipt schemas.

Retention constructs a bounded batch of original query blobs plus the thermal
capsule, deduplicates identical byte payloads, verifies every existing immutable
peer and admits the complete additional count/byte cost before writing. Every
query blob precedes the capsule; the returned closed receipt follows all writes,
readbacks, source checks and a terminal callback-free signature pass. Failed or
expired attempts expose no receipt or current pointer. Their immutable partial
batch remains counted and can be reused by an eligible retry. Existing pending
link recovery preserves uncommitted bytes as interrupted evidence.

The receipt binds the original capsule/input ID, ordered original source paths,
each blob's literal byte digest and fresh inode/size/mtime/ctime signature, and
actual preissue retention time. Restore snapshots the caller's receipt before
callbacks, reads every referenced immutable blob and reconstructs the exact
`FrozenThermalInputs`. It replays original temperature grids using retained bytes,
checks the original receipt chronology and finishes with fresh signatures after
all callbacks. Original query files can be absent for byte replay; computing
still needs `verify_dependencies` and the admitted numerical owner. Retention
is neither a model admission nor permission to rerun a started computation.

Focused tests cover both original formats, deduplication, source-file-independent
restore, all five existing archive buckets, the opportunity checkpoint,
interrupted originals, complete count/byte admission, lock contention, mid-batch
expiry/interruption, missing/changed/replaced blobs, resealed references, clock
bounds and caller callback mutation. The receipt birth validator is also checked
against actual filesystem timestamps; full model/query fixtures keep their
explicitly synthetic historic clocks. Test results belong in the task evidence,
not in a claim of genuine operational preissue qualification.

The code was consolidated into the existing owner rather than adding another
production Python module. Fresh readback confirms the selected native stage has
479 source entries and retains its original 480-entry cap. The integration HEAD
has 554 non-test Python sources under that archiver's inclusion rules. Those are
different component authorities: the whole integration tree cannot simply be
staged as a native release. Reconcile the common owner and original kernel's
admitted execution context in a focused package; do not raise the source cap or
remove protected/required inputs to make packaging pass. Source-count savings
alone are not package qualification.

Still required: versioned common-intake thermal references and qualification,
complete dependency/root retention integration, genuine original serving-owner
construction/execution in its pinned context, coherent numerical output and
restart handling, original-kernel parity and genuine preissue publication under
existing bounds. This storage primitive does not complete those gates or
permission a production source/model selection.

## Versioned common parent binding and actual owner-constructor evidence

`FrozenForecastIntake/v2` adds the closed `thermal_retention` field. The existing
v1 schema, bytes and readback remain supported. `bind_thermal` versions an
existing frozen v1 intake, preserving its original physical snapshot, receipt,
weather/component selections and geometry. It changes only the version,
thermal reference, causal final capture time and resulting intake identity.

`validate_thermal` requires the same original common snapshot ID, power receipt,
issue, source producer's stage/deployment pin and literal original native forcing.
When weather inputs were retained, that comparison uses the separately validated
original weather parent. Equal-looking rows or a newer archive selection do not
replace the original forcing. Input/receipt clocks must precede common capture
and the issue. These checks establish parent linkage, not commissioning or a
claim that independent thermal-history initialization equals every physical
snapshot observation. Complete common collector/history-feature ownership is
still required, including derived mass versus measured mass-proxy distinctions.

The existing forecast input reader/retainer validates the thermal child receipt
and byte buffers. Even inside the existing input-read lease, it rereads thermal
children rather than trusting only the cached parent. Consumer qualification
retains all thermal capsule/query blob paths and original signatures alongside
the original weather/forecast bindings. Every numerical point keeps fresh
source checks and these signatures without decoding bulk capsules again.

The preparation path now constructs the genuine thermal owner and invokes the
original public builder under the common opportunity. An unavailable/refused
serving constructor still aborts before kernels. Neither reference attachment
nor a source receipt grants numerical/model/publication authority.

Final evidence in `artifacts/shared-thermal-intake-20261102T2018.local/`:

- `thermal-common-final-regression-tests.log`: 57 passing common thermal/input,
  original intake, numerical preparation and restart checks under the unchanged
  90-second/768-MiB/24-task profile. Initial weather/native fixture combination
  correctly refused January weather versus September native admission; the
  final weather training, source and admission fixtures were constructed on a
  common later synthetic timeline using the original real constructors/gates.
- `ORIGINAL_THERMAL_OWNER_PROBE.json`: genuine constructor/read/binding checks
  succeeded in the selected original source tree and pinned interpreter.
- `COMMON_THERMAL_OWNER_PROBE.json`: those genuine checks also succeeded from
  the actual integration coordinator context, without source/path/hash
  substitution or a validator mock. The model remained
  `fd31c55620427315286ce1fcf4fad7b6f286efe77d9c9e54477dd1e92edc2c7f`,
  runtime `88cb3fb10ea74643ae9f00248ba58b830bd3e9eb9008683c45a4232551f1388b`,
  with the selected 479-source stage/deployment and Python 3.12.3. Both probes
  were read-only owner-construction checks: no numerical forecast, new model
  admission/training, publication or unit selection was performed.

The direct common-context owner therefore has actual constructor evidence.
The original `build_serving_capture` is now connected through that genuine
owner as a common graph node. Verify the same behavior from the eventual cold
source package. Preserve original preissue raw input/conditioning capture, monitoring,
geometry, clocks and source custody. Bind the result and its numerical lineage
into the coherent bundle and original-output/restart contracts. Prepared-output
recovery must retain literal completed results without inference; unknown
started execution still refuses recomputation. Complete common collection,
dependency retention, capacity, actual preissue publication, source selection
and all remaining original revision-4 gates before retirement or completion.

## Common thermal numerical node, original output and recovery

`ThermalForecastOwner` now consumes a consumer-qualified common intake, verifies
its separately retained thermal buffers/model/conditioning, and calls the
unchanged `native_thermal_forecast.build_serving_capture`. It uses the existing
common DAG/cache, with the original artifact/runtime, consumed input identity and
an explicit eleven-file adapter execution manifest. Fresh file signatures remain
inside the kernel guard. The owner binds one opportunity/input ID; a started
failure cannot be retried as a fresh numerical calculation. Current supported
common thermal output remains 24 hours; longer physical horizons need separate
qualification.

The original thermal capture, completion clock, common snapshot/receipt and
execution manifest form an identified `independent-thermal-preparation/v1`.
Structural validation checks original candidate, inputs, source binding,
geometry, conditioning/report, initial state/actions and finite exact hourly
trajectory shape. It performs no inference. Numerical correctness is tested by
explicit `replay_thermal_preparation`, which invokes the genuine original public
builder in an independent calculation and compares the entire capture literally.
Recorded completion clocks are replay metadata, never new observations.

The common numerical preparation has an explicit v2 carrying thermal result and
status while preserving v1. The committed bundle exposes the existing hallway
`air_temperature` and mass-proxy `mass_temperature` model-state products with the
same original input snapshot, model identity, explicit parents and actual
completion time. Local numerical failure withholds that specialist; source,
model, conditioning or deadline failure aborts. The consumer reports real
thermal-only execution, and restored complete output reports no new inference.

Original readback/publication rebuilds only the typed result/bundle contracts.
Fresh-owner recovery of a prepared checkpoint restores literal original results,
requires the original executing runtime and performs no prediction. A durable
`preparing` checkpoint refuses unknown started execution. Catalog dependencies
include v2 intake/result blobs, every thermal query/capsule and external model,
conditioning-original/runtime and adapter-source references. Successful internal
archive closure is not permission to collect unresolved external originals.

Source evidence (all under unchanged 90-second/768-MiB/24-task jobs):

- `thermal-native-final-tests.log`: twelve native graph/cache/replay, source
  refusal, conditioned/segmented, completed checkpoint and unknown-start checks.
  Exact local Python monitoring observes the real `_numeric` code object plus a
  control event. No inference is observed in readback, publication/retry or
  completed-output restoration. Fault cases are explicitly synthetic; positive
  paths use original serving constructors and kernels.
- `thermal-originals-catalog-regression-tests.log`: 44 original output/catalog
  checks; `thermal-native-integration-regression-tests.log`: 31 targeted common
  parent/preparation/native cases. These groups overlap; do not sum them as a
  unique-test claim.
- `thermal-native-consumer-restart-tests.log`: fifteen thermal-only reporting,
  conditioned/cold recovery and original energy/weather restart checks, including
  the existing new-interpreter recovery coverage.
- `thermal-weather-coupled-tests.log`: three registered-weather/thermal common
  publication cases: both capable, weather arithmetic failure, and thermal
  arithmetic failure. Each preserves the other supported domain and exact
  original readback. Deployment/source admission and observations in these unit
  fixtures remain synthetic; these are not new production qualification.

### Actual conditioned source-context boundary

The actual fixed production capture (20:15:15 UTC, original file SHA
`889e34e7fb8b7ef1f6edafc6097fad59e989c6b501f9278793ed9f461a6f7ccb`)
was replayed through the genuine original model/public builder in its retained
native source context. The full conditioned, segmented capture was byte-identical,
including original monitoring/geometry/clocks; every original file was unchanged.
See `GENUINE_ORIGINAL_NATIVE_THERMAL_REPLAY.json`. This is explicit historical
inference replay, not a new preissue capsule, forecast issue or publication.

The initial common-context attempt correctly refused before the numerical kernel:
its conditioning context pins the earlier `weather_learning/provider.py`, while
the common/cold qualified source uses the later extraction of
`combine_publication_forecasts`. The other eleven conditioning sources match.
`CONDITIONING_SOURCE_AUTHORITIES.json` records exact hashes. No runtime pin was
relaxed and the old context was not rewritten to claim newer source availability.

`CONDITIONING_POINT_COMPATIBILITY.json` independently checks the unchanged point
decoder in the current source over the actual retained original production data:
all 25 points match, with originals unchanged. This is recipe compatibility
evidence only; it grants no new source selection or context qualification.
Before live selection, qualify a fresh private conditioning descriptor/context
against the actual chosen common source with real current/preissue clocks, or
consume the old context through its genuinely qualified original execution
context. Keep the original archived recipe and its replay intact.

Still required: genuine raw preissue thermal capture in the common collector,
conditioning/source configuration qualification, cold complete-package parity,
genuine private publication/process-kill recovery and sustained capacity, plus
all remaining scenarios, learning, consumer migration, retention and retirement
requirements in the original revision-4 scope. No live producer/model selection,
equipment action, production training or resource-limit increase occurred here.
