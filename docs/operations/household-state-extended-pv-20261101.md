# Extended PV from the existing selected shared graph

Source implementation and private qualification are complete for this candidate.
UI adapter 8b8bf26 is selected and live-qualified. The extended publisher remains
unselected pending shared future custody within the existing archive. The
independent daily producer remains active until complete consumer inventory, ownership and rollback gates
pass. This work does not complete the shared-state plan.

## Selection and numerical contract

FULL_PLAN section 7 permits a newer short weather run and an older extended run
under one central composite. Actual retained near-term source packets contain
48 hours. The first draft's assumption that this packet contained the complete
ten-day outlook was incorrect: it cannot support a complete next calendar day
beyond the rolling 24-hour prefix. No archived source was substituted to hide
that missing support.

The existing CycleWeather already prepares the composite at the original native
acquisition cutoff and retains both source originals. The new component-worker
option `--shared-extended-pv` consumes that already selected extended original;
it performs no additional archive/provider selection. The same ComponentOwner,
physical configuration, original issue and calibrated model are used. The
original native 24-hour PV intervals are preserved literally. Only the suffix
uses the native calendar endpoint grid. The exact join and two source identities
are retained; differences between grids/runs are not claimed as numerical parity.
All storage, load and thermal products keep their original horizons and values.

Native suffix energy is summed at explicit UTC-hour boundaries. Local midnights
are hour boundaries in America/Denver, including DST. No five-minute future
power values are invented from these hourly sums. The established native
five-minute scoring population must refuse hourly suffix intervals.

## Original custody and bounds

`household/extended_pv.py` retains a separately identified receipt referencing the
literal near-term component receipt, all original native calendar packets and
source/model/profile/runtime identities. It includes the selected composite
provider identity and the extended original native forcing capsule, projection
window, exact energy aggregation and original acquisition cutoff. The public
PV product references this receipt; it does not inline the original window.
Independent replay reopens the original calendar and component files and uses a
new ComponentOwner/cache at the frozen original assessment time. It does not
consult current selection to replace historical geometry or weather.

The worker uses its existing calibrated-energy archive and 2-GiB/10,000-entry
capacity checks. Each extended receipt is bounded at 8 MiB. Existing native
calendar originals remain under their existing owner; no additional cache owner,
native calculation, timer, acquisition or training is introduced. Missing,
changed, late or mixed support withholds only the extension and preserves the
near-term selected product. Full dependency-aware retention and GC remain open;
this source change grants no deletion authority.

The existing public 576-interval product, 512-KiB state, owner-local 1,024-entry
numerical cache and original service resource limits remain unchanged. Identical
suffix preparation reuses one graph node within the existing selected owner.

## Private evidence

The original 11:40:15 UTC issue was re-prepared through its retained native
producer, using the unchanged selected component fit. All near-term numerical
outputs matched the actual selected original literally. A ten-date extension
contained 312 unchanged near intervals plus 212 hourly suffix intervals. The
resulting public state was 442,151 bytes; the external receipt was 2,079,529
bytes. All non-PV products were literal matches. Independent original replay and
same-owner numerical reuse passed. Ten dates were available; November 1 retained
its actual 90,000-second local day.

These are private frozen-original checks, not natural production publication or
physical accuracy claims. Evidence is under
`artifacts/shared-extended-pv-20261101.local/`, particularly
`PRIVATE_QUALIFICATION.json`, the private receipts/state, and qualification
scripts. The final 11:55:15 original input proof also verifies identical native
five-minute score constituents and refuses hourly future bins in that population.
The original astronomy runtime is reopened from the retained near-term capture
and must match every calendar packet; model/site binding alone is insufficient.
The browser reader validates the actual private state integrity, all ten Python
calendar totals, original expiry and eight rolling-24-hour chart periods.
Final full-worker and operational rollout evidence are recorded separately.

The first full private worker retained a confirmed near-term component emission
and a valid extension but refused the final shared-state publication. That
refusal remains under `worker-20261101T114515Z/`; its exact exception was not
captured. File clocks place it across the next native issue, but this does not
alone establish the cause. No continuity guard was removed. The next instrumented
full private run published all ten days with confirmed advice and weather
originals and independent extension replay in 45.372 seconds. It verified live
state, model and registry bytes were unchanged and performed no OpenHAB
projection. This is private frozen-time qualification, not natural production
execution. See INITIAL_WORKER_REFUSAL.json and
worker-20261101T115015Z-115149/VERIFICATION.json. Final native-runtime binding
qualification is recorded separately; operational source selection remains open.

## Consumer and rollout requirements

`sharedEnergyForecast` must clip its explicitly rolling-24-hour total and chart
periods at origin plus 24 hours. Otherwise a longer PV horizon incorrectly
inflates Home/Energy's 24-hour potential and curtailment. Daily selected-PV
projections continue to aggregate the complete shared interval product. The UI
adapter must be qualified and selected before the extended publisher, retaining
an exact compatible reversal.

Next gates: complete source/worker/browser/scorer checks, immutable focused
packaging, v3 replay registration without dropping aliases or originals,
paired UI/producer reversal, natural ten-date same-bundle API/UI/readback and
scorer continuity. Daily producer retirement requires the full external
consumer inventory and ownership gates, not merely this new option.

## Final source-candidate observations

The final native-runtime-bound worker run used the original 11:55:15 issue and
frozen 11:55:35 clock. It published a 441,853-byte private state, confirmed both
advice and weather custody, and independently replayed the extension in 45.257
seconds total. Production state/model/registry bytes were unchanged. Evidence:
worker-20261101T115515Z-115825/VERIFICATION.json. Its source runtime is
82a5aca0bec5d2a409145c73bb7db752f216ecf79c5c4a41f524013f4a7c2fee.

The separate final input proof, input-proof-20261101T115738Z/, retained literal
near-term and non-PV parity, identical native score constituents, ten original
calendar packets and independent replay. Its state was 441,772 bytes, with a
2,077,578-byte external receipt. Browser parsing verified its complete state
integrity and all ten Python calendar totals. Rolling-24-hour PV remained
3.400120241736705 kWh rather than the full 129.13906455675397-kWh outlook; the
chart retained eight periods, storage ended at 24 hours, and original expiry
withdrew both views. See FRONTEND_ORIGINAL_PARITY.json.

The five frontend suites passed 24 checks in 1.21 seconds. The first new test
attempt tried to extend the parser's intentionally frozen interval array; its
synthetic fixture now clones that result. Parser immutability remains intact.
Backend fixture failures (missing analytics import, normalized snapshot hash
shape and local-midnight construction) and the original full-packet assumption
were corrected without weakening source/clock guards. Final backend results and
source packaging are recorded separately; no operational source selection is
claimed by any of these private checks.

## Final guarded candidate, 12:08 UTC

The final source passed **114 backend checks in 25.62 seconds**, including late
calendar/component-byte mutation and child/parent computation-clock ordering.
The final shared worker verified original bytes again before publication and
inside the existing shared publication guard. The remaining-day derivative
cannot predate its extended-PV parent. Twenty-four frontend checks and strict
document validation passed.

Final original input proof input-proof-20261101T120244Z/ used 312 native prefix
intervals plus 211 hourly suffix intervals: 523 intervals, 440,406 public state
bytes and a 2,076,312-byte external receipt. All ten dates, literal prefix/non-PV
parity, independent replay and the native scoring-population boundary passed.
The final browser proof validates that state and ten Python day totals.

The final complete worker proof is
worker-20261101T120515Z-120723/VERIFICATION.json: ten dates, confirmed state,
weather and advice originals, independent extension replay, unchanged production
state/model/registry bytes and 45.627 seconds total under original limits. The
source runtime is
65385c8d34eda2724a595ee55ac3cacc21b4aeb24d4ab9a47b4c8bf2178f0dce.

An intervening private attempt successfully published and cold-replayed but
failed its later mutable-live-observation postcheck when the next native issue
arrived. The qualification now uses a literal copy of the actual original
observation, preserving all clocks and original references, throughout its
frozen-time replay. Production continuity guards are unchanged. Both attempts
and POST_REPLAY_POINTER_ADVANCE.json remain retained. No operational source,
timer, model or control was changed. Focused immutable packaging, compatible UI
selection, paired reversal and natural runtime qualification remain open.

## Focused packages and UI selection, 13:00 UTC

The isolated writer authority is 21ea26bf6ce5f42a7f6d29211b74d291b6b8f8df,
based on the actual e98b5e publisher. Its explicit calendar and registry-reader
dependencies passed 146 cold checks in 27.52 seconds. Newly checked-out sources
initially inherited group-write modes; only disposable worktree modes were
corrected, with no source guard change. Original resource deferrals remain
recorded. Its immutable package exactly matches the integration numerical
runtime 65385c8d34eda2724a595ee55ac3cacc21b4aeb24d4ab9a47b4c8bf2178f0dce.
The selected fit and physical configuration are unchanged; candidate profile
2d872f5b168c4ab925f06ec8983fcfae51f200937b5bfcfacee130f34c1c0e1d changes
only runtime identity. This publisher has not been selected or registered.

UI authority 8b8bf26cd816e668b4c4226f94a23c9a3525bfa3 is based on selected
e2f4d01 and changes only the energy-view source plus its regression fixture.
It passed 24 cold checks, a 6.08-second immutable shared-mode build and built
six-page/two-tablet audit. The initial build omitted the shared-mode build flag;
its unqualified output was preserved separately and the flag corrected. Later
resource-deferred attempts also remain separate. The successful build preserved
all source/configuration bytes and normal resource/pressure checks. Existing
Home accessibility and chunk warnings remain visible.

UI 8b8bf26 was selected at **12:32:53.381883 UTC**, preserving the exact public
configuration, shared-state flag, native geometry owner, service resource
properties and equipment permissions. The live six-page/two-tablet audit passed:
icons, thermal curves, original advice/details, next-low-SoC footer, single-line
weather metadata, actual charger label, no overflow/errors/commands/retired
forecast reads. The 1280-pixel Home and extended-data Energy screenshots were
visually inspected. Exact old drop-in bytes and immutable release remain for
reversal; no numerical publisher/model selection changed.

The packaged writer separately published a **private actual-clock** 12:35:15
issue at 12:36:13.358590 (58.358590 seconds), with confirmed weather/advice
custody. Its final controller check incorrectly equated observation decision
time 12:35:24.889406 with forecast issue time. Those original clocks remain
distinct; ACTUAL_WORKER_CLOCK_VERIFICATION.json verifies the real publication
from retained bytes and the controller comparison is corrected. The original
controller is not reported as wholly passed. The actual private extended state
then passed the built six-page/two-tablet browser audit and same-bundle ten-date
daily API readback before its original expiry. No OpenHAB projection was enabled.

## Capacity gate before publisher activation

The live calibrated archive has an existing 2-GiB/10,000-entry envelope. A stable
metadata scan and current headroom are recorded in writer/ARCHIVE_CAPACITY_GATE.json.
The actual private receipt uses 2,071,723 bytes, of which 1,760,892 are repeated
future-window details. At the declared five-minute cadence, extension receipts
alone project about 596.7 MB per 24 UTC hours. This is a capacity estimate, not
an observed daily growth rate. It warrants shared custody before activation;
limits were not raised and historical originals were not deleted.

The private backbone experiment reproduced every native suffix step and hourly
public interval literally while preserving the near prefix. The complete
2,005,392-byte original compresses losslessly to 245,954 bytes. A constructed
five-minute-later duplicate-dependency probe produced identical full-window
numbers; it is not a naturally served second forecast. This proves the proposed
reuse arithmetic/storage path, not an installed cache or a completed retention
lifecycle. See writer/BACKBONE_NUMERICAL_QUALIFICATION.json and the retained
original; implementation/qualification is specified in
[the extended PV design](records/shared-household-state/extended-pv-backbone-design.md).

Final operational status: UI selected; old publisher/model/registry and daily
producer retained. Backbone implementation, final publisher selection, natural
ten-date publication/scoring, paired reversal, complete consumer inventory and
full retirement/acceptance gates remain required. Full-plan completion is false.


## Dependency-keyed backbone v2 qualification, 14:06 UTC

The existing component worker now has an opt-in v2 extension using one immutable
future numerical backbone per consumed-dependency key, with lossless closed
capsules for the backbone and per-issue original. It preserves v1 replay,
literal first-24-hour intervals, the existing model and physical configuration,
original calendar/forcing custody and the existing archive/resource budgets.
No operational publisher selection has changed.

The key includes consumed temperature/wind brackets, source-hour solar energies,
geometry, grid/site, physical configuration, model/source runtime, scalar
numerical environment and the model admission regime. Interpreter, loaded math,
libm and libpython identities are retained when present. Built-in math is bound
by the interpreter binary. Availability is explicitly the original model result
in memory; it is not represented as an earlier durable-file publication. The
existing commit guards still require persisted original references before the
public pointer can advance.

The final source passed 125 focused capsule/backbone/worker/assembly/scoring
checks in 44.99 seconds. Earlier verification attempts retained two setup/code
failures: the command omitted the established weather-learning fixture path,
and the first numerical-environment implementation assumed math had a separate
extension file. The final command supplies the existing fixture path and the
source handles the installed built-in math implementation. No test, source-mode,
resource or temporal admission guard was weakened.

Actual retained issues 13:55:15 and 14:00:15 UTC were independently replayed using
their genuine original input sets. Both v2 hourly suffixes and every full public
PV interval matched v1 literally; near-term outputs, non-PV products and native
score constituents also matched. The first issue executed the suffix once; the
second reused the same key with zero suffix executions. Both independently
reexecuted the original model for replay. Total proof time was 35.652 seconds.

Per-issue capsules were 129,370 and 129,250 bytes, compared with 2,060,745 and
2,059,355-byte v1 receipts. Their shared backbone was 329,674 bytes: three objects
and 588,294 bytes total. Public states were 436,808 and 435,400 bytes. The
original selected model and registry bytes were unchanged. This is a new-format
counterfactual replay of genuine as-served inputs, not as-served v2 publication.
Evidence: artifacts/shared-extended-pv-20261101.local/backbone-v2/
originals-20261101T140544Z/VERIFICATION.json. Numerical runtime identity is
a38f63c2b6f482b00798cc34db8dff56e273b5b0e6a55615c07d183ee0f897e0.

Full private worker and real-clock cold-package/browser qualification, compatible
registration, natural publication/scoring and paired reversal remain separate
rollout gates. This reduction does not close dependency-aware retention, qualify
multiday storage or permit daily-producer retirement.


The complete v2 private worker also passed at 14:07:32 UTC, using the exact
retained 14:05:15 issue and an explicit frozen 14:05:35 assessment. It confirmed
shared state/weather/advice originals, all ten calendar dates and independent
extension replay. The public state was 435,375 bytes. Worker time was 45.752
seconds; total proof including replay was 50.349 seconds. Production state,
model and registry bytes were unchanged, and OpenHAB projection was disabled.
Evidence: backbone-v2/worker-20261101T140515Z-140641/VERIFICATION.json. This frozen
original-opportunity execution is separate from real-clock publication.


## Isolated v2 package, actual clocks and selection, 14:21 UTC

Focused writer 9b22ba2f55e496fd49bdde4143bf3c28e6df51e6 passed 170 cold
checks in 47.31 seconds. Its immutable release is under backbone-v2/writer/.
All packaged source hashes and the integration runtime a38f63c2 were verified;
profile 64db862cf3c1c55a6ba6fb31ca2b9a5513801fe1050a0aca4a1c17e4fc5b555f
changes only runtime identity. The selected PV model and physical inputs remain
unchanged. Two additional interruption checks passed in 3.58 seconds: a failed
atomic rename and a pre-persistence deadline leave no visible or temporary
originals. Those checks are additional integration evidence; the immutable
package source and its 170-check result remain unchanged.

Two real-clock private publications used genuine successive native issues in
one private owner store. The 14:10:15 issue published at 14:11:14.587925 (age
59.587925 seconds); 14:15:15 published at 14:16:12.442086 (57.442086 seconds).
Both confirmed state/weather/advice custody. The second reused the same
backbone. Independent replay then executed the original suffix model once for
each publication and reproduced both complete v2 receipts in 9.483 seconds.
Backbone computation and in-memory availability remained 14:11:13.274716 in
both issues; the second extension retained its actual 14:16:11.455420 clock.
ACTUAL_PUBLICATION_REPLAY.json binds immutable state paths and literal file
hashes, independently of the mutable private current pointer.

The built immutable UI rendered the real first private publication across all
six pages at 1340x800 and 1280x720. Weather symbols, thermal curves, original
advice/details, one-line outdoor metadata, actual Bulk text and Energy footer
passed with no overflow, page errors, mutations or retired forecast reads. The
same-bundle API exposed ten dates and the original root bytes. The Home 1280
screenshot was visually inspected. Evidence: ui/built-preview-v2-extended/ and
ui/PRIVATE_V2_EXTENDED_API_VERIFICATION.json.

A stable metadata scan at 14:15:40 counted 5,793 owner files / 1,110,798,253 bytes,
leaving 1,036,685,395 bytes and at most 4,203 namespace entries under the existing
2-GiB/10,000-entry bounds. The two retained-input capsule samples imply an
extension-only estimate of 37,258,560 bytes per 288 UTC-day origins, plus changed
backbones, compared with the former 596,656,224-byte estimate. This is neither
observed daily total growth nor full retention qualification. No file was
removed and no quota raised. ARCHIVE_CAPACITY_20261101T141540Z.json retains the
complete file metadata and stable-directory proof.

The v3 registry candidate preserved every original row and all five aliases,
revalidated exact alias source closures and the new pinned interpreter, and
passed with 28 canonical authorities. The first private registry verifier
incorrectly treated the executing package's unregistered fallback string as a
historical registered row; the corrected verifier explicitly permits its new
pinned record and still requires literal preservation of every registered old
row and alias. Both verifier sources are retained. Production was unchanged by
that qualification.

At 14:21:18.215390 UTC the idle/locked existing publisher selected the immutable
v2 release and the qualified v3 registry. The normal path was restored; no
service was started/restarted to force an issue. Existing production resource
command/properties, baseline advice, OpenHAB projection, selected fit, UI and
independent daily producer remain unchanged. Exact prior writer/registry bytes
are retained. ACTIVATION.json proves selection; natural publication, live
browser/scoring and paired UI/producer reversal are separate gates. Once v2
originals exist, source reversal must retain the new registry authority.


## Normal production and complete paired reversal, 14:37 UTC

The first normal selected issue, 14:25:15, published at 14:26:12.682806 with
confirmed state/weather/advice and exact OpenHAB Item readback/replay. The live
root API and ten-date daily API agreed on the original bundle. The state was
435,357 bytes with 521 PV intervals, and storage still ended at 24 hours. The
actual installed scorer selected the exact new source/adapter/pinned interpreter
for that original receipt. Its normal 14:30:50-14:31:09 and 14:35:58-14:36:17
runs terminated successfully. This is source/runtime continuity, not a mature
new-issue outcome or skill measurement. FIRST_NATURAL_PUBLICATION.json and
SCORER_SOURCE_DISPATCH.json retain the actual identities and scope.

The complete paired reversal used only retained source selections:

- 14:27:40: writer restored to e98b5e, with the full new replay registry retained.
- 14:30:15: prior writer naturally issued its original 24-hour product, published
  at 14:31:07.962372 with confirmed API/projection agreement.
- 14:31:25: UI restored to e2f4d01, followed by a passing live six-page/two-tablet audit.
- 14:32:27: UI 8b8bf26 restored first and passed the same live baseline audit.
- 14:33:08: writer 9b22ba2 restored under idle/path/lock guards.
- 14:35:15: forward-restored writer naturally issued ten-date PV, published at
  14:36:11.723720; confirmed API/Item agreement and all six live pages/two tablet
  sizes passed again. The final Energy 1280 screenshot was visually inspected.

The restored state is 435,176 bytes / 521 PV intervals. Its production backbone
is the same immutable original used before reversal, with computation and
in-memory availability still 14:26:11.367887. The restored extension's actual
computation was 14:36:10.710211. Independent original model replay reproduced
both actual production extensions in 9.57 seconds, without newer weather or
selection substitution. PRODUCTION_ORIGINAL_REPLAY.json binds both immutable
state/receipt paths and literal hashes. PAIRED_ROLLBACK_VERIFICATION.json binds
the four source/UI phases and their natural-publication/browser evidence.

All 28 canonical authorities and five aliases, selected model, normal schedules,
resource properties and equipment settings remain preserved. The independent
daily producer/scorer remains active. Current owner/requirement/rollout/reversal
reports were refreshed from final live service readback, with prior report bytes
retained in reports-before-v2-update/. Full external consumer inventory,
dependency-aware retention, new mature outcomes, coupled scenarios, scientific
and action-effect qualification, daily retirement and remaining S00-S22/Q01-Q34
requirements remain open. This scoped rollout does not claim full-plan closure.
