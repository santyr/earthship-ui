# Source-only physical-state handoff

This implements the source-level S02/S05/S08 handoff exposed by the real
2026-11-02 02:04:45 UTC mass-temperature gap. It does not close the full shared
state plan or claim production activation.

The existing native cycle still owns acquisition. With `--source-handoff-store`
explicitly configured, its existing `CycleSourceCollector` can collect once in
the original pre-issue opportunity even if the thermal parent fails. The
original exception/withdrawal remains authoritative. A missing geometry
preparation or an earlier admission failure can use the same frozen opportunity;
no second attempt or fresh deadline is granted. With the option absent, original
collection and publication behavior remains unchanged.

Acquired v8 source originals are retained in a separate private store with a
versioned source-only envelope and atomic disposable pointer. The legacy
`observation.json` cache and its completed-forecast contract are unchanged.
The store requires a resolved absolute path and has a 16 MiB default admission budget, a 10,000-entry bound, original
and pointer readback, disk reserve and private serialized updates. Original,
control, interrupted and unknown bytes are counted and retained. There is no
collection authority; a refusal preserves the old pointer and existing bytes.

The existing component worker, under its original worker lock, consumes this
store only when the same option and shared-state publication are selected. It
checks the externally selected native stage, deployment marker, exact physical
execution/decoder closure and immutable receipt replay before producing a typed
snapshot. Declared missing temperature bindings are explicit nulls with reasons
and unknown native clocks; actual DC bus/PV controller/inverter points retain
their separate physical scopes. Original source timestamps and expiry are never
renewed. Expiry is evaluated at the current physical snapshot's assessment time.

A scoped shared intake lease prevents a cooperating producer from replacing the
input pointer through source decoding, history indexing and the state commit.
The existing shared-state predecessor check refuses a racing older writer. The
lease is released before observational HTTP projection. These tests qualify this
intake's lease only, not all owners or global retention/reader-lifecycle gates.

A still-valid preceding forecast is copied exactly, including bundle/product IDs,
input snapshot, origin and expiry. An expired forecast is omitted from the new
state but remains in its immutable previous state. No model, provider acquisition,
advice evaluator or component fit runs on this path. It creates no new calibrated
forecast receipt or multiday candidate and grants no equipment authority. Its
private result reports `source_state_published` and a source-only shared-state
publication. Missing physical evidence cannot become zero or a confirmed action.

## Verification and limits

Evidence is retained at
`artifacts/shared-source-handoff-20261102.local/qualification-20261102T030547Z`.
The exact previous cycle source reproduces two opted-in acquisition regressions.
The final 254 tests passed in 22.88 seconds under the existing 256–768 MiB,
24-task, 90-second backend runner. Coverage includes the synthetic complete
failure-to-original-retention-to-same-writer flow, actual decoder byte checks,
unknown mass versus retained power, unchanged forecast identity/expiry, expired
field/forecast behavior, original retention, late quota refusal, damaged/racing
pointers, changed source marker, predecessor race, intake lease and its release
before projection, plus existing cycle/native serving/deployment/resource paths.

The full-flow fixture uses actual physical decoder source hashes and replay but
synthetic measurements/configuration and a stubbed external native model-stage
admission boundary. Geometry admission tests are routing fixtures. Neither is a
real installed thermal failure, physical sensor qualification or new model fit.
Initial fixture constructor/input-envelope errors were corrected without
weakening production validation; pre-change regression reproduction and multiple
final checks are retained separately.

A read-only check of the latest genuine retained native sources at 03:22:02 UTC
verified the current selected stage and found seven differences across the
71-file physical decoder closure: ownership metadata, battery/energy outcomes,
model snapshot, resources, typed fields and the snapshot entrypoint. The candidate
refuses that mismatch. Both production services were confirmed to have the new
option absent. No production source, model, configuration, device, cache or
service selection was changed by this work.

Before activation, qualify matching source execution or original-producer replay
using its pinned interpreter; do not relax the equality guard. Then cold-package
both sides, prove genuine-input private operation, preserve source retention and
recurring-family selection, prepare the additional trigger on the same writer,
and complete normal activation/recovery/consumer observations. The original
receipt guard remains mandatory. Independent model/product migrations and every
remaining S00–S22 requirement remain open.

## Original-producer physical replay qualification

The consumer now distinguishes valid original source custody from equal current
execution. Only a specific execution-runtime mismatch selects a bounded child
under the original family's explicit pinned interpreter. Damaged deployment or
source pins still refuse. The child imports the original physical decoder and
its globals from the retained stage, checks the complete original runtime, and
replays the entire power receipt exactly. Its fixed protocol binds the request,
nonce, adapter, interpreter, original module paths and response digest. Socket
acquisition and subprocess creation are refused before importing the decoder.
No forecast or numerical model is executed.

Live handoff replay is bound to the original handoff ID. A separate retrospective
receipt result cannot authorize state publication. The existing service deadline
and original 85-second source opportunity bound the child; its own maximum is
25 seconds. The consumer reassesses time after decoding, so elapsed decoding
cannot preserve an expired field or forecast. The producer validates its raw
receipt and configuration before retention without importing the consumer's
newer typed renderer.

Evidence is retained in
`artifacts/shared-source-handoff-20261102.local/original-replay-20261102T034848Z`.
At 03:49:06 UTC, the genuine 03:20:08 physical snapshot replayed in 7.54 seconds
under its selected Python 3.12 interpreter and all 74 original runtime pins.
The entire receipt matched, with original bytes and metadata unchanged. Seven
original pins differ from the current decoder, whose manifest has 71 entries.
The retrospective proof has no handoff ID and issued no new source envelope or
forecast. This proves original physical replay, not fresh handoff installation,
physical sensor accuracy or natural missing-source operation.

The final 264 regressions passed in 29.58 seconds under the unchanged bounded
backend profile. Added real-child fixtures cover original global imports,
immutable replay binding, retrospective/live separation, damaged receipts,
elapsed deadlines, network/process refusal, changed nonce, writer routing and
post-decoding expiry. Their model-stage admission and family-interpreter selection
are synthetic; the genuine retained-input qualification uses actual admission
and actual interpreter selection. Neither production service has the intake
option enabled. Cold packaging, genuine fresh private producer/writer flow,
recurring-family persistence, same-owner trigger selection, ordinary activation
and paired recovery remain required before claiming this handoff deployed.

## Cold writer and persisted cycle selection

Focused writer source `154727803b2ad875e0094f5f3a2cf66f9e6e4caa` starts from the
selected b9aa34f writer and changes exactly twelve declared files. The private
`writer-package-02` cold archive retains 2,920 source pins and passed the same
264 regressions in 29.74 seconds with bytecode and test-cache writes disabled.
The original fitted component model is byte-identical. Only the worker entry
point differs in this package's component runtime manifest; its private unselected
profile changes only that manifest digest. The first packaging attempt refused
because it counted the prior package's four untracked pytest-cache files as
archived sources. Both attempts and all prior bytes remain retained; final
comparison uses the original source manifest and separately records those caches.

Recurring-family persistence now has source support through a closed cycle
configuration v2. It adds an explicit `source_handoff_store` in the existing
observation owner's directory. Legacy v1 remains closed and default-off. The
native cycle reads the persisted setting; a conflicting CLI value withholds
observation without replacing the configured intake or suppressing the independent
forecast. Stage creation binds the setting in the original cycle digest, without
changing model configuration or creating a store. Ordinary training and retained
activation-retry packaging inherit it from the currently selected cycle. The
native daylight reader accepts the new sealed cycle version without inference.

Three focused tests reproduced the absent persistence support. The final 191
affected configuration, producer, original-decoder, family, handoff, installation,
daylight and retry checks passed in 48.79 seconds. Retry fixtures exercise real
packaging control flow with synthetic model-stage/family boundaries; they do not
establish production retraining or activation. The earlier cold writer package
predates this configuration change and must be refreshed coherently, including
the daylight-reader source/profile pin, before a v2 producer is selected. Native
source staging, fresh private flow, actual recurring-family preservation and
same-owner trigger/activation/recovery remain open. No live setting was changed.

## Genuine-input producer dependency refusal

The refreshed `317671c0d216ca45207bdb1c64a8212d391ad7e1` cold package includes the
cycle driver's actual UTC receipt helper and tests. Its 2,921 source files and
22 declared changes passed 388 checks in 60.15 seconds. Its unselected profile
changes only the runtime digest for the worker and daylight-reader source pins;
the fitted model remains unchanged. Earlier packages remain unselected.

At 04:25:27 UTC, a fresh original from the normal native cycle reached the new
retention helper under its genuine original decoder imports. The private check
refused because retention imported `_write` from the newer state publisher,
which is absent from the original native package. No pointer or common state
was published. `FRESH_PRIVATE_REFUSAL.json` and the original traceback preserve
this separate result; source tests alone had not exposed the producer boundary.

Retention now reuses the equivalent exclusive-create/fsync helper already
present in `household_cycle_deploy`. A new test reproduces the missing consumer
module before the fix and then qualifies its absence during retention. Existing
late-pointer fault injection now targets the actual write helper and still
proves that a late refusal preserves both the previous pointer and new original.
All 135 affected intake/replay/cycle/deployment/writer checks passed in 29.21
seconds after that repair. The cold package and fresh private flow must be
requalified with this fix before selection. No production model or unit changed.

## Fresh private flow and native archive preparation

Repaired cold writer `d3c17469a2cdad33f352407767e6578b96ef0a98` passed all 135
affected checks in 29.14 seconds. At 04:35:41 UTC, the new retention helper ran
under the actual original producer's physical imports over its naturally
acquired 04:35:08 snapshot. The cold writer consumed the private intake with the
actual pinned original interpreter, published a private source-only state and
indexed history. The complete operation took 14.81 seconds, with no collection,
forecast inference, OpenHAB projection or live source selection. Original source
bytes/metadata, fitted model, profile and all 2,921 packaged source pins remained
unchanged. Proof is `writer-package-repaired/private-flow-20261102T043526Z/QUALIFICATION.json`.

The original snapshot identity and native SoC observation, receive, availability
and expiry clocks are preserved; the assessment is correctly 04:35:41. An
earlier harness reached private state publication but incorrectly asserted that
assessment time equaled original snapshot time. That failed verification and
its separate private state remain retained. The corrected subsequent natural
input establishes the clock contract without rewriting that prior state or
reissuing a forecast. This is genuine-input compatibility and private writer
qualification, not installed cycle collection, a natural missing-mass event or
continuous production acceptance.

The native-focused candidate starts from the actual selected c963d1d source.
All 81 protected and 19 native fitted-runtime source pins remain identical. Its
initial checkout tests refused group-writable source modes; only this newly
created checkout's modes were corrected and all 128 affected checks then passed
in 21.31 seconds, with the original guards enabled.

Adding the retention module initially required 481 archive members against the
unchanged 480 bound. Source review identified the two synthetic
`*_test_support.py` modules as test callers only, outside both fitted manifests.
Future stage creation now excludes those modules, just as it already excludes
`test_*.py`; source checkouts and every historical stage retain their original
files. Original protected/native membership checks remain mandatory, so this
cannot discard a model-required source. A failing membership regression preceded
125 passing stage/family/handoff/install/retry checks in 39.76 seconds. The native
candidate needs final source admission and family staging; no source-count or
resource cap was increased. Retention capacity, actual recurring selection,
same-owner trigger installation, natural operation and paired recovery remain
pre-installation gates, along with the remaining full-plan requirements.

The exact committed native archive `5316ce2b15e8fdbe98f4f1d8d6be36b71712b084`
was subsequently reviewed at 04:39:45 UTC: 479 production source members,
5,270,028 source bytes and a 10,833,920-byte archive, within the original bounds.
All 81 protected/19 native hashes match; both excluded synthetic support files
remain in the selected historical stage. `NATIVE_SOURCE_ARCHIVE_QUALIFICATION.json`
is archive/membership evidence only; it created no stage or family.

`SOURCE_INTAKE_CAPACITY_PREFLIGHT.json` measures a genuine envelope at 383,139
bytes. The current 16 MiB default admits approximately 43 such originals, about
3.58 hours at the nominal five-minute cadence. This is a sizing estimate, not
continuous-runtime evidence. The intake must have an explicit qualified capacity
and ownership/retention policy before installation; originals cannot simply be
deleted to maintain that default. Current live readback still selects c963d1d
and b9aa34f, with only the original observation path triggering the writer.

## Explicit capacity and lossless source storage

Cycle configuration v3 adds a closed `source_handoff_storage` policy with
`encoding` (`plain` or `gzip`) and `maximum_store_bytes` (positive integer,
at most the existing 2 GiB bound). Configuration/staging bind it alongside the
same-owner intake path; normal training and retained activation-retry packaging
inherit it from the selected cycle. Legacy cycle v1/v2 and direct callers retain
the previous plain/16 MiB defaults. Staging creates no intake directory. No fitted
model configuration, source clock, issue deadline or resource cap changes.

Compressed intake uses a private v2 pointer to an immutable `.json.gz` original.
Its bounded decoder reconstructs the exact canonical v1 envelope; the handoff ID,
original receipt, source identity and native clocks are unchanged. Plain v1
pointers/originals remain readable and are never rewritten. CRC/truncation,
wrong-document and expansion-limit failures cannot establish a current source.
The expanded limit remains unchanged; at most 1 KiB additional encoded overhead
is admitted for gzip framing. Producer source guards include the opted-in helper.

Quota admission now inventories stable private file metadata rather than reading
all historical payloads on every publication. It still charges unknown/control/
interrupted files, keeps the 10,000-entry cap and 32 MiB disk reserve, and checks
the inventory again before pointer commit under the existing intake lock.
Changed inventory refuses the pointer while retaining the new original and prior
pointer. Current original integrity is decoded and checked on every use; this
accounting optimization does not qualify historical integrity or global leases.

The new storage suite first failed all twelve cases against the previous source;
two further configuration tests reproduced missing policy persistence. The final
314 affected tests passed in 67.22 seconds, including plain/packed failure-to-
writer flow, original replay, configuration, retry inheritance, daylight,
stage/family/handoff/install, history and state publication. An initial sparse
fixture had a group-writable parent; only that fixture was corrected.

Private evidence is `artifacts/shared-source-capacity-20261102.local/`.
`archive-qualification-20261102T050055Z/QUALIFICATION.json` re-encodes two genuine
already-retained envelopes without changing any original clock or byte/metadata.
With 8,640 sparse synthetic quota occupants of the measured 62,035-byte size,
admission/readback/refusal/recovery took 2.03 seconds under the existing bounded
backend profile. No synthetic occupant payload was read or treated as an input.
A one-byte-short quota refused before the second original and preserved the old
pointer. Successful admission preserved both genuine originals and every synthetic
occupant. This is storage qualification, not 30 days of physical operation.

The prepared capacity candidate is 1 GiB: approximately twice the measured
535,982,400-byte/30-day payload estimate, with 8,645 current fixture entries below
10,000 and over 1.3 TB filesystem free at qualification. Growth beyond those
bounds must stop optional intake; this grants no original deletion authority.
Cold source/profile packaging, a fresh packed private flow, actual stage/family
admission and native/writer selection remain required. Complete retention
ownership/reader leases and full-plan acceptance remain open; this is no global
retention or sustained-runtime claim.

An additional 77 resource/serving checks passed in 1.16 seconds. The first run
correctly refused the relocated routing fixture because it omitted the newly
guarded helper file. The fixture now carries its actual helper bytes; a separate
post-capture helper-drift case proves intake refusal while preserving the
independent geometry deferral and prior forecast bytes. No guard was disabled.

Actual UI environment readback found a pre-installation consumer dependency:
`EARTHSHIP_UI_SOLAR_ROOT` selects immutable 8b8bf26 source, whose daylight reader
accepts only cycle v1. Before selecting a v3 native cycle, qualify and select the
storage-aware reader source with unchanged horizon bytes through the existing UI
owner. Merely putting compatible `site_daylight.py` in the writer archive does
not change that live reader. No UI environment or service was changed by this
read-only trace; `UI_DAYLIGHT_SELECTION.json` records the selected path privately.

## Storage-aware cold package and actual family draft

Writer `60caccabf064d1f8c5efa2cbfc7f5c812a3623b1` has 2,922 pinned source files,
23 declared changes from the selected baseline, and 391 passing cold regressions
in 64.00 seconds. Its model is unchanged; the unselected profile changes only
the worker/daylight-reader runtime pins. Native source
`ff3f1008ded07f3af4bfad593fe8da69ab641263` passed 221 independent checks on its
original fitted-source baseline in 22.15 seconds.

At 05:20:41 UTC the fresh packed private flow passed in 14.64 seconds. The
original producer's pinned decoder retained a genuine naturally acquired source
as gzip under the explicit 1 GiB policy; the cold existing-writer path consumed
it into private state/history. Original source/model/profile/package bytes,
source identity and native sensor clocks were preserved. No collection,
inference, live projection or source selection was invoked by the check.
Evidence is `writer-package/private-flow-20261102T052026Z/QUALIFICATION.json`.

Actual native family staging completed at 05:24:56 UTC in 22.12 seconds with
479 sources, all 81 protected/19 native hashes, unchanged fitted model/runtime/
forecast configuration/model-verification receipt, the original interpreter and
41 retained scoring stages. The v3 cycle binds gzip/1 GiB at the existing owner's
`source-handoff` path, without creating that store or changing a live unit.
`native-staging/STAGING_REPORT.json` records this draft; it predates the calendar
activation gate below and must not be installed as though it included that gate.

The actual proposed-stage daylight read refused its missing new calendar
namespace. The calendar namespace includes the reader's producer pin, so merely
accepting cycle v3 does not populate that namespace. Private checks retained the
busy-lock and reserved-window refusals and a bounded idle-wait timeout. A final
check waited for all five actual native/component owners and the nonblocking
lock, used a stricter 20-second active limit, and adopted all ten genuine legacy
packets with native acquisition forbidden. Warm reuse retained literal bytes and
original request/availability clocks. Independent read-only comparison matched
every daylight field to the live endpoint except current assessment time.
`CALENDAR_ADOPTION_VERIFICATION.json` preserves the proof and corrects the old
75-second reporting formula after the active limit was shortened; actual active
work was 1.50 seconds, not the original report's 56.50. Original reports remain.

The source-only upgrade now refuses intake-cycle selection unless the existing
preparer reports all ten calendar dates ready and the actual proposed current-day
cache can be read before unit replacement. Legacy v1 behavior remains unchanged.
Five new cases reproduced the absent gate; all 68 source-upgrade/calendar/family/
handoff/install checks then passed in 30.72 seconds. These fixtures qualify routing
and refusal; production cache preparation, actual reader selection, source/writer
installation, recurring-family observation and ordinary paired recovery remain
separate gates. No production cache or live selection changed in this work.

The gated native candidate `9be2635404affd7e48f4519e237ad056bc8bd477` passed all
13 focused source-upgrade checks. It was restaged through the actual same-model
family builder in 22.28 seconds with all 479 sources/41 historical scoring stages,
unchanged fitted sources/configuration/receipt/interpreter and the 1 GiB policy.
`native-staging-gated/STAGING_REPORT.json` records deployment
`4c5be21214a63ecb47870217f08cc07f003e31a3589a3598eee37cac425f8710`.
The earlier ungated draft is retained and unselected.

`CURRENT_READER_VERIFICATION.json` verifies the exact absolute-path command used
by the UI under its original 256–512 MiB/24-task/15-second reader profile. Its
entire daylight result matches the live endpoint except assessment time, with
identical horizon bytes. An initial relative-path qualification command refused;
the supported absolute-path command and its output are retained separately.
This qualifies the replacement reader against the currently selected v1 cache;
it does not select that reader or create the proposed production namespace.

## Installed intake selection, November 2 UTC

Evidence is retained in `artifacts/shared-source-capacity-20261102.local`.
The actual compatible UI reader was selected at 06:23:35 UTC, preserving the
frontend command, environment, limits, horizon and every daylight field except
assessment time. An earlier command-metadata comparison refusal and its successful
restoration remain separate evidence.

The first actual native handoff passed calendar preparation but refused the old
cycle-input equality contract before unit replacement. Prior selection and timers
were restored. Two actual sealed-family tests reproduced rejection of v2/v3
intake. The correction permits only adding supported intake fields in an
externally pinned upgrade, preserving all previous inputs and existing intake
settings. All 63 affected source/handoff/owner/rollback checks pass. The initial
missing-Solar_PV-import test run remains separately recorded.

Native source `078479fd51b85d541ff9be2ce1e9d1ca3a5b67d9` was staged with 479
sources, all protected/native fitted hashes, original interpreter/configuration/
receipt/model and all 41 scoring stages. Its guarded activation completed at
06:43:36 UTC with deployment
`844ff59517a93296ce070308c13c6bfb96376cf320c8e482e06e424ac744fdb4`.
The existing preparer timer was preserved and no native service was manually
started. The source-only cycle binds gzip and the 1 GiB intake quota.

Cold writer `60caccabf064d1f8c5efa2cbfc7f5c812a3623b1` completed a fresh private
full run at original issue 06:35:15 UTC. All nine numerical products match the
live writer exactly; retained candidate replay preserves original inputs and
clocks. At 06:44:00 UTC the same existing writer/lock was selected with the
qualified profile and an additional watch on the existing path unit. All 30 old
producer records and five aliases remain in the additive 31-record registry.
The public path-unit validation refusal and resource-admission defer remain
separate; neither selected a worker or bypassed its limits.

At 06:44:09 UTC the normal recurring learner source was changed to the qualified
native checkout. All 479 selected stage pins match it, with the original command,
configuration, schedules and resource settings preserved apart from source paths.
This did not start learning or activate another model. The archive baseline
contains 6,552 recognized energy originals and 1,491 history originals, including
all 6,102 previously captured originals unchanged. Ordinary operation, partial
source intake, paired recovery, downstream observations and all full-plan gates
remain unproven by installation alone.

The ordinary 06:45:15 UTC issue published all nine products through native
forecast invocation `75e71c2c9d8a4b2d89bbe7a6ca3c3274` and writer
`b43dbb4c2ff4401b85f11f6dc3e3f4da`. History, retained candidate and the
observational OpenHAB projection were confirmed; shared-state, daily and daylight
HTTP reads succeeded. Post-operation readback preserved all 6,552 energy/1,491
history originals (1,076,655,693 bytes), protected configuration, model, 2,922
package pins and original main-checkout index. The source-only store was absent:
this healthy full-forecast cycle is not evidence of partial-source operation.

The first ordinary scorer exposed a stale exact dependency pin: the UTC receipt
adapter had not been rebound after the intake cycle-source changes. The existing
real-loader test reproduced the refusal (one failed/four passed). The operational
pin was corrected without changing the receipt algorithm or weakening source
verification; all 38 affected UTC-reader/endpoint/source-upgrade checks pass.
Native source `c0c58ae9f1b592dca17943614309fc3a44058093` was staged with the
same 479 sources, model/runtime/configuration/receipt/interpreter and intake
policy, preserving 42 historical stages. Its existing guarded activation finished
at 06:54:31 UTC, deployment
`8cb339999db2749332969a551eeadcca7ab42c8e4400e4403913a0aabae4eeb3`.

The next actual 06:56:00–06:57:08 UTC scorer invocation
`bf2556bd1e714d6c8f922cf9083b7cc4` succeeded. A later ordinary 06:58:20–06:58:31
score also succeeded and was captured with UTC service timestamps, alongside
the successful 06:55:15 forecast and 06:55:31–06:56:28 writer. All 479 current
native source pins also match the clean recurring checkout. The original stale
invocation-ID capture assertion is retained separately from this UTC assessment.

Fresh-document browser checks at both 1340×800 and 1280×720 match Energy/detail
state and bundle identities, with no page errors, mutating requests or horizontal
overflow; both screenshots were inspected. The earlier cross-resize sequence
passed the first width but timed out opening Details after resize. It remains
retained and does not establish either a product defect or resize continuity.
The separately scheduled v6 analytics Item was still on its earlier valid bundle;
this browser check does not claim simultaneous identity across that schedule.
Paired recovery, actual missing-source publication, recurring-family execution
and remaining software/retention/scientific gates stay distinct and open.

The subsequent [intake recovery follow-up](household-intake-recovery.md) records
the explicit toggle protocol, real pre-arm admission failure, proven no-mutation
reconciliation and qualified durable pre-arm correction. It distinguishes source
qualification from the still-pending paired installation and recovery exercise.
