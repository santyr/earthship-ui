# Effective service consumers and monitor migration

The read-only user-manager census at 2026-11-01 18:48:14 UTC covers 103 distinct
installed or loaded non-template service/timer/path units. Source/name matching,
followed by declared trigger closure, retains 62 relevant units: 34 services and
28 timer/path units. Exact effective properties, 175 unit/drop-in/environment
files and 53 executable/module source candidates are retained privately. The
source candidates are declarations, including repeated launcher/module files;
they are not 53 distinct producers or proof of interpreter import resolution.

Evidence: `artifacts/shared-service-consumers-20261101.local/LATEST.json` identifies
the immutable capture and its SHA256. The capture retains the original six
structured lists, full effective properties and exact file bytes. Environment
values are private. Only literal source-root/PYTHONPATH assignments are interpreted;
remaining variables, interpreter search and transitive imports remain explicit
gaps. Earlier partial captures remain distinct: repeated systemd properties need
arrays, timer/path units lack executable properties, and unresolved variables
must not create false `/scripts/...` source candidates.

## Operational migration boundaries

| Service or family | Observed role and dependency | Migration / retention boundary |
| --- | --- | --- |
| `household-calibrated-energy` | Selected component/shared-state writer, revision `9b22ba2f55e4`; triggered by `observation.json` changes. | Retain the snapshot/selected numerical upstream and shared archive; publication is not model training. |
| `earthship-ui` | Selected UI `8b8bf26cd816`; reads shared state and same-state selected daily PV, while preserving telemetry and diagnostic reads. | Retire compatibility routes only after named UI/backend readers migrate. |
| `household-calibrated-score` | Selected scorer `fda97f510a06`, every five minutes. | Preserve original issue/score histories and pending outcomes. |
| `daily-pv-score` | Migrated reader with explicit shared-store and `2026-11-01T09:00:00Z` cutover. | Preserve historical daily issues and pre-cutover scoring. |
| `weathernext-evaluate` | Migrated selected-weather scoring reader `8c1e5ff8cd40`, hourly. | Preserve original weather/profile and observation provenance. |
| `daily-pv-potential` | Retained daily native component producer `f457f1f0c230`, hourly. | Its legacy publication still has the analytics acquisition reader below. Do not retire from UI migration alone. |
| `weathernext-publish` | Retained selected-weather publisher `ee074b76419c`, hourly plus boot trigger. | Upstream selected weather and legacy acquisition are still consumers. |
| `thermal-provisional-forecast` | Selected native household cycle `c963d1d10b98`, five-minute calendar schedule. | Retain immutable snapshot, thermal and household originals consumed by the shared writer/scenarios. |
| `thermal-provisional-score` | Selected native scoring source, with both installed calendar expressions retained. | Preserve its own issue/maturity rules and historical outcomes. |
| `thermal-native-geometry-prepare` | Selected native geometry preparation, five-minute calendar schedule. | Shared publication does not remove physical geometry/forcing requirements. |
| `thermal-native-daily` | Selected retraining entrypoint in `native-thermal-trace-20261101`; six-hourly timer active, service failed at capture. | Do not reset/retrain/activate from census work. Failure repair and model selection are separate evidence. |
| Five `thermal-native-activation-owner@…` instances | Loaded failed lifecycle owners; no timer/path trigger in the capture. | Preserve their recovery/rollback evidence; failure is not authority to rerun an activation. |
| `energy-current-forecast-snapshot` | Compatibility analytics acquisition from selected analytics release `7c772c873aa8`. | Reads `Forecast_10Day_JSON`, `daily-pv-potential.json` and `energy-observation.json` separately; these are **not an atomic same-state forecast**. Migrate this reader before retiring those publications. |
| `energy-ui-publish` | Analytics reader release `2fd49d818476`, five-minute schedule with `--current-forecasts`. | Reads the acquisition's database families and emits its compatibility UI payload. Preserve measured accounting; migrate forecast attachment separately. |
| `energy-ac-day`, `energy-daily-aggregate`, `energy-data-quality`, `energy-monthly-report`, `energy-backup-check` | Accounting/quality/report/backup entrypoints, with individually retained schedules and module candidates. | These declarations do not prove all transitive dependencies; preserve their measured DB/report ownership. |
| `weather-sensitivity` | Existing observational scenario sidecar; selected native originals read through `read_current_originals`. | Retain stress-case provenance; it is not yet the shared coupled scenario implementation or a probability claim. |
| `weathernext-capabilities` | Existing capability/atmosphere sidecar, hourly. | Retain separate learned-capability evidence; not a shared-state retirement proof. |
| `weathernext-ingest` | Existing hourly upstream collector with source root from ordered environment files. | Preserve the one provider collection owner; no new collection or download was run. |
| `local-forecast-shadow`, `local-forecast-train`, `thermal-model-shadow`, `thermal-model-train` | Installed compatibility/training entrypoints with their corresponding timers disabled/inactive. | Disabled schedules do not prove unused source, absent manual callers or disposable replay evidence. |
| `pv-calibration-train` | Installed training entrypoint without a discovered trigger. | Retain selected calibration, source and fit provenance; do not infer a scheduled run. |
| `thermal-primal` | Separately owned recurring observational profile with a monotonic timer. | Preserve profile/owner and existing communications boundaries; its full transitive consumer inventory remains open. |
| `ml-reminders` | Shell entrypoint reads its reminder schedule and sent ledger; its declared daily timer is included through trigger closure. | Existing notification path was never invoked during review. It is not a forecast producer. |
| `openhab-sanity` | Installed checker reads runtime evidence and a legacy scalar `Forecast_Temp`; monotonic ten-minute timer. | Migrate forecast health to the shared projection as described below. Preserve BMS, owner-rule, range and notification policies. |

This is a scoped effective user-service inventory. It does not close system
services, cron, ad-hoc callers, all imported modules, every HTTP client or the full
S00/S19/S21 inventory. The original source map is a dated observation and is not
silently overwritten with current selections.

## Sanity checker forecast health

The installed scalar test only checked that `Forecast_Temp` was numeric. A retained
number could conceal an expired forecast; removing that compatibility Item could
also produce a false provider alarm. The source now reads
`Household_State_Projection_JSON` from the existing bulk Item response and uses
the common `read_openhab_projection` validator. It checks the identified original
projection and its expiry at the actual evaluation instant. There is no scalar
fallback, additional REST call, model execution, training or provider request.

The existing `fresh:forecast` fault key and rate/recovery behavior remain; all
runtime/BMS/Schneider/range/owner checks remain. Unavailable storage is not treated
as a failed forecast when the identified bundle itself is available. The monitor
does not grant device authority or interpret TTF zero as completion.

Source verification: all 22 checker tests pass under both the service's existing
`/usr/bin/python3` and supported Python 3.12. Added coverage includes missing,
malformed, changed-identity, future, expired and actuation-enabled projections;
numeric scalar values cannot mask these faults. A repeated original expires
without clock renewal. A receipt crossing the repeated Denver 01:00 hour uses
elapsed instants correctly. Tests mock all REST and notifier calls.

A separate read-only live projection check passed using the new pure validator.
It retained state/bundle identity, original expiry and source hash evidence in
`MONITOR_READBACK_*.json`. Neither checker main nor the notifier was executed.
Installation at 18:53 UTC selects the staged `d8f6457d481f` checker through one
new service drop-in, preserving the existing interpreter, working directory,
environment, resource settings and timer. The release retains nine pinned source
and test files; its isolated 22-test run passed. The original checker and unit
files remain unchanged. Installation called daemon-reload and did not start the
checker. `MONITOR_INSTALLATION.json` pins the source manifest, drop-in and property
comparison; removing only that drop-in and reloading restores the prior selection.
The unchanged timer naturally invoked the new release at 18:54:45 UTC. The
recorded command identifies the staged checker, invocation
`63133516ca8c4317a91a5762e8b5c7b6` exited 0, and its output was
`2026-11-01T11:54:45 OK (all checks passed)`. Exact journal/property readback and
`MONITOR_NATURAL_VERIFICATION.json` retain this separately from source tests and
installation. No manual checker start, provider request, model selection,
equipment command or change to the notification policy was introduced.
