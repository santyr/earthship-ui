# Common-cycle weather publication source

The common publisher path is installed and its natural publication and browser
readback are verified. See the rollout record below. It does not complete
S07–S09, S20–S22 or the full plan.

## One existing selection and acquisition

`component_household_worker.py --shared-weather-config PATH` reads the existing
selected production configuration through `household/cycle_weather.py`. It uses
that configuration's single model profile, original release/profile pins and
original gate files. The profile still validates the actual model artifacts,
admissions and original numerical runtime. A changed source/profile/gate is
refused; it does not trigger another model search or registry.

The native plan's immutable weather context supplies the near forecast and the
already-acquired outdoor receipt. The native site must match the selected
profile's reviewed site. The existing archive supplies extended weather at the
native acquisition cutoff. No provider call, sensor/database query, fit, ranking,
OpenHAB transport or device operation is introduced. The same preparation is
reused in partial and final shared-state assembly. The shared producer revision
is used when binding its public input snapshot, rather than borrowing the native
producer's different snapshot identity.

Preparation has a 45-second optional allowance within the existing 80-second
worker opportunity and 85-second issue lifetime. Its guard retains the original
resource checks. Current originals are checked before and after preparation,
then before each publication; the multi-megabyte originals are not reread at
every numerical point. Preparation timeout or domain failure withholds weather
detail with a stable reason and preserves the independent energy path. Missing
PV calibration can still leave a valid partial weather/thermal publication.
Default construction, CLI behavior and v1 publication remain unchanged.

## Private originals before public pointer

`household/weather_originals.py` retains the exact provider, native forecast,
prepared production product, registered model/admission originals, numerical
policy, three configuration originals, configuration hashes and executing
production/adapter source manifest. It checks model membership, policy and
admission identities, original projection equality and source/view binding.
The private lossless capsule has a 16 MiB bound and is written before the public
pointer can advance. Public weather never contains private configuration or
source paths.

`publish_household_state(..., weather_evidence=...)` writes the private capsule
under `weather-originals/` while holding the existing publication lock. The
public root remains subject to its 512 KiB limit. Public objects, private weather
capsules and weather receipts share the existing total byte and 16,384-object
budget. No quota increase, deletion or separate unbounded store was added.
A failed pointer commit may retain a prepared capsule, but cannot manufacture
an issued forecast. Interrupted links use the existing original-preserving
recovery procedure.

After successful `current.json` readback, a separate
`earthship-confirmed-shared-weather-emission/v1` receipt binds the actual root,
bundle, weather, original evidence and exact root bytes. It records both the
root's original publication clock and the actual confirmation clock, with
`publication_target=household_shared_state`. It is not an OpenHAB emission and
does not change the original prepared product's `issued:false`, model clocks,
expiry, coverage or probability qualifications. Repeating an identical
confirmation is idempotent at the exact archive limit.

A confirmation-retention failure after publication is reported as
`FAILED_AFTER_PUBLICATION` while preserving the truth that the shared root was
published. The existing confirmed energy-cache emission is likewise preserved.
A subsequent pointer/source mismatch cannot create a false weather receipt.
The pure cold-replay API reconstructs the production calculation from the
retained sources, contexts, policies and fitted models under the exact original
runtime; it does not consult the live archive or operational inference cache.
Historical runtime mismatch requires dispatch to that original source version.

## Verification and activation boundary

The integration suite passed 43 checks in 27.76 seconds. Additional focused runs
passed all four worker success/failure/timeout cases and nine final site/custody
checks, including independent numerical replay of actual fitted fixture
products. The final confirmation case also checks idempotence at the exact
archive byte limit. Earlier failures were fixture contract errors (a bare
object instead of the provider's `to_dict` interface), corrected without
weakening the production API or assertions. The isolated fixtures do not claim
actual operational publication or physical qualification.

All runs used the existing 256–768 MiB, 24-task, 90-second admission. Strict
OpenSpec validation and source whitespace checks pass. Tests cover original
selector reuse, refusal of changed gates/runtime/site, no second acquisition,
public revision binding, immutable compressed custody, matched cold numerical
replay, aggregate quota refusal, failure after originals but before pointer,
actual readback-only confirmation, and weather failures preserving energy.

Before activation, reconcile the executing production weather source/profile
and config as one authority while preserving all eight selected models and
original admissions. The existing production configuration cannot simply be
used with a different runtime hash. Keep old releases/configurations for replay.
The current UI's v1-only parser also needs a compatible staging step before the
worker publishes bundle v2. Stage a parser-compatible UI that preserves current
native-weather presentation, verify the enriched worker on a shadow root, then
select the live worker and the strict shared-weather UI after a genuine fresh
issue is available. The actual owner/model/custody and browser readbacks, reverse
rollout and subsequent natural scoring remain required.

Shared-weather scoring/projection consumers, archive retention/monitoring,
whole-cycle numerical ownership and retirement of the independent legacy
weather publisher are separate remaining requirements. In particular, retaining
a shared-root receipt does not enqueue it in the existing OpenHAB-emission
scorer or establish a new physical qualification.


## Verified staged activation, 2026-11-01 UTC

Immutable source `ee074b76419c44bb5378398be488571a5079f45f` supplies the
selected component worker, condition-rich shared UI and compatible weather
publisher source. The intermediate parser UI `c1a9a3f` remains available for
rollback. Runtime-only weather and component profile changes preserve all eight
weather models, their admissions and the selected PV model. Exact retained
old/new weather outputs and all nine shadow numerical products matched. The
original resource limits, timers, private configuration and replay roots remain.

Two complete shadow origins (00:25:15 and 00:30:15) preceded selection. The
first live enriched origin, 00:45:15, retained original evidence before pointer
publication and a separately confirmed weather receipt after actual readback.
The 389,810-byte root contained ten weather days, eight models and the original
charger context; served bytes and SoC/PV matched the selected publication.

The scheduled independent weather publication at 00:47 completed at 00:48:01
with PUBLISHED status, CONFIRMED retention and all eleven Item readbacks. This
is publication evidence, not merely a successful service exit. The existing
legacy publisher is still active and is not yet retired.

The strict shared UI was selected at 00:47:29. All six pages passed live checks
at 1340×800 and 1280×720, including weather symbols/modal and thermal curves.
Expanded raw/local model ranges passed at both sizes at 00:52:48, retaining
original interval/scope wording. No browser errors, overflow, mutations or
legacy forecast API reads were observed. Earlier resource-cancelled and failed
private preview attempts remain retained alongside the successful full preview;
they are not counted as passing checks.

At 01:02:17 the previous compatible parser and worker definitions were selected
while the worker path was quiesced. HTTP readback succeeded; original state bytes,
expiry, resource caps and all replay roots were unchanged. Both current source
selections and the path were restored. Neither producer was invoked during this
rehearsal. This proves source-selection/parser reversal, not a full fault or
native-model reversal qualification.

Private evidence is in `artifacts/shared-weather-rollout-20261031.local/`:
`NATURAL_SHADOW_PARITY.json`, `LIVE_ENRICHED_WEATHER.json`,
`NATURAL_WEATHER_RESULT.json` and `SELECTION_REVERSAL.json`. Browser evidence
is in `artifacts/shared-weather-ui-20261031.local/live/browser.json` and
`expanded-live/result.json`. These references retain exact original timestamps
and identities; no evidence clocks were refreshed for this record.

Normal native and calibrated scoring succeeded around 00:46. Those runs do not
prove matured outcomes for the new 00:45 weather issue. The normal native daily
fit subsequently completed at 00:58:08; its numerical selection must be audited
separately from this source-only rollout. Shared-emission scoring integration,
long-running resource qualification and dependency-aware retention remain open.
The repeated private originals are bounded by the existing 2 GiB aggregate quota,
but need content deduplication before claiming sustainable five-minute retention.


## Deduplicated custody source (not installed)

The new capsule v2 codec retains repeated model, admission and provider-source
originals as immutable compressed content-addressed blobs. Reconstruction checks
both each original blob's bytes and the complete original packet hash/length;
original evidence identity, model clocks and expiry remain unchanged. Capsules
v1 remain readable and are never rewritten when already retained.

Publication recovers pending links and checks all missing blobs, capsules and
public objects against the same byte/object budget while holding the original
writer lock. It retains blobs before capsules and public pointers. A failed
commit can leave bounded originals, but cannot create a confirmation receipt.
Missing or corrupt blobs refuse reconstruction and confirmation without erasing
a previously published state. There is no deletion or quota increase. This is
storage deduplication, not the dependency-aware retention/purge lifecycle still
required by S20. Production activation and measured retained-packet savings
remain separate acceptance steps.

The final unchanged-source regression run passed 24 custody, codec, publication
and weather-owner checks in 24.65 seconds through the existing 256–768 MiB,
24-task, 90-second wrapper. It includes actual fitted fixture cold replay,
aggregate quota refusal, failed-pointer custody, missing-blob confirmation
refusal and v1 byte preservation. An initial invocation was refused because
the sandbox could not reach the user service bus; the first admitted command
then failed collection due to a missing import path. Both setup issues were
corrected without changing resource limits or dropping tests. OpenSpec strict
validation and whitespace checks pass. These checks do not establish real-data
storage savings or installed runtime behavior.


Five retained operational v1 packets were independently reconstructed and their
original public projections validated through the existing reader. Shared blobs
reduced total private custody from 11,074,009 to 3,431,940 bytes (69.009%);
19 unique blobs served all five issues, with 1,486,633 bytes of per-issue capsules.
No operational files were modified. The sample measures repeated originals over
a short period; it does not establish provider-refresh or seasonal retention
rates. Evidence: `artifacts/shared-weather-storage-20261101.local/MEASUREMENT.json`.


## Storage source selection, 2026-11-01 UTC

Immutable `372f8aeb7dd12d180859ecf19f79f6de6bc75d37` passed isolated
publication with the retained 01:05:15 operational issue. Exact originals and
forecast clocks survived reconstruction; nineteen blobs were reused for a
second publication at the exact aggregate byte quota. The original live root
was unchanged during this check. `SHADOW_CUSTODY.json` retains the evidence.

At 01:09:46 the existing idle component worker selected this source. Its
component profile, models, weather configuration, resource limits and UI
selection were unchanged; all 26 previous replay roots remain registered.
The same path watcher returned active. `WORKER_ACTIVATION.json` records source
selection only; natural v2-capsule publication and subsequent scoring remain
to be verified before claiming installed operation.


The normal 01:10:15 issue completed successfully at 01:11:11. At 01:11:30,
the operational root selected source 372f8ae and capsule v2. Exact original
packet reconstruction, model/admission custody and public projection passed;
the actual issued shared-weather receipt matched the exact root bytes, while
the original prepared product remained unissued. The common archive contained
192 objects / 32,294,889 bytes under its unchanged 2 GiB limit. Evidence:
`artifacts/shared-weather-storage-20261101.local/LIVE_VERIFICATION.json`.
This establishes natural storage publication, not mature forecast outcomes,
long-term retention, a purge lifecycle or completion of S20/S22.


The normal calibrated score service ran at 01:10:50–01:11:13 with Result=success.
This is downstream service evidence, not mature scoring of the 01:10 issue.
A read-only archive-health sample at 01:12:24 measured 32,294,889 bytes in 192
objects, including every public/capsule/emission/blob bucket; 2,115,188,759 quota
bytes remained. Disk reserve was available. `ARCHIVE_HEALTH.json` retains the
sample. The new observer holds a nonblocking shared publication lock and reports
an active writer as an unavailable sample; it never creates locks, recovers,
purges or invokes models. Four monitoring checks passed, including all-bucket
accounting, exact quota exhaustion, writer contention and missing-lock refusal.
This observer is source-only, without a new timer or service. Dependency-aware
retention lifecycle and full S20 monitoring remain incomplete.


## Existing result-owner integration (source only)

The component worker CLI now appends `shared_archive_health` to its existing
`last-result.json` after the publication opportunity whenever a shared store is
configured. It uses that store's actual configured quota. No second timer,
service, state pointer or numerical calculation is added. Busy/unreadable archive
inspection remains a separate unavailable health sample and cannot change the
confirmed component/shared publication status. Without shared-store selection,
the original result path remains unchanged.

All 27 affected worker/monitoring checks passed in 0.93 seconds through the
unchanged resource wrapper. The initial run lacked the existing Solar_PV import
path and failed imports; the corrected complete workload passed without test
removal or limit changes. These source changes require a new runtime profile and
immutable worker selection before natural result-file health can be claimed.
The operational worker remains storage release 372f8ae.

### November 20 verification of the storage rollout

The original November 1 measurement, shadow publication and activation records
establish their order. The implementation commit recorded the 24 preselection
checks, including fitted numerical replay and failed-pointer recovery. Shadow
publication reused 19 blobs at the exact quota before worker selection.

A fresh check verified the 2,858 files in the v1 source manifest and the 2,860
files in the deduplicating release manifest. The original five v1 packets again
produced 11,074,009 bytes in v1 storage and 3,431,940 bytes using shared blobs.
Each v1 forecast reproduced its entire production result using its own runtime.
The first natural v2 issue also reproduced its original production result and
matched its confirmed root bytes. All 24 frozen tests passed in the original
release working directory. Both source manifests matched again after the run.
The first test invocation used a working directory without the release-relative
fixture and failed collection.

The OpenSpec checks for deduplication and predeployment qualification are
complete. Evidence is in
`artifacts/shared-state-handoff-20261120.local/r76/weather-storage/` in the
implementation worktree. Historical activation artifacts remain under
`/home/sat/earthship-ui/artifacts/shared-weather-storage-20261101.local/`.
Archive-wide lifecycle and retirement requirements remain open.
