# Common-cycle weather publication source

This implements the opt-in common publisher path. It is source-verified and has
not been activated. The live component worker and UI still use their previous
source selections. It does not complete S07–S09, S20–S22 or the full plan.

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
