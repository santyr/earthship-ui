# Daily PV API migration to selected intervals

Integration source bcb5b8e adds a shared-mode branch to the existing fixed
GET /api/daily-pv-potential route. It reads the committed household state through
the existing private file and root/wire-integrity checks, then derives only
selected array DC potential calendar values. It does not invoke Python, fetch
providers, query persistence, fit/evaluate models, write state or command devices.
Unavailable, expired or corrupt shared state fails closed without reading the
independent daily cache. The legacy fixed-cache branch remains unchanged when
shared mode is explicitly disabled for a corresponding rollback build.

The bounded v5 response includes current state/snapshot and original forecast
input-snapshot identities separately, plus original bundle/scenario/product,
issue, earlier bundle/product expiry, horizon and native-step distribution.
Ten calendar dates are requested, not ten days of supported forecast. A complete
daily total requires coverage through exact Denver midnight. Partial energy is
named coveredKwh with its own exact bounds; missing later dates have null totals.
The v5 reader validates scope, boundaries, coverage, authority and original
freshness. Existing v1–v4 parsers and dailyForDate behavior remain available.
Selected interval tooltip wording does not imply a separate fitted daily model.

Thirty-three isolated affected daily/API/legacy/root-reader/DST checks pass.
The shared route works with the legacy cache absent, refuses mutation and query
file selection, and withholds expired or corrupt root state without fallback.
Exact local-midnight tests cover both 23- and 25-hour days. On the retained actual
06:45:15 UTC state, all ten dates match the backend calendar projection's status,
scope, bounds and energy to 1e-9 kWh, with identical original state/bundle/product
and expiry. No original source clocks were reissued. Evidence is
artifacts/shared-daily-api-20261101.local/ACTUAL_ORIGINAL_PARITY.json and
ACTUAL_ORIGINAL_V5.json.

The UI-only source a5c1a53b8b394a78a5064f2458d600a3db7cff63 is isolated on the
exact selected 743809c UI. Its package preserves public relative connection
configuration and introduces no model or equipment authority. The immutable
build was deferred by normal resource admission; no build pass or activation is
claimed. At the subsequent observation the normal thermal-native-daily service
was actively running under PID 3613396 with live child 3613404. Existing resource
reservations and limits were preserved. The original UI remains selected.

The private static preview harness is prepared to exercise the new package's
actual middleware, all six normal pages and both read-only routes, plus the daily
API's same-state identity and held-input expiry with its independent cache absent.
It has not yet been run against a completed build. Resume only after the existing
resource owner releases admission; a deferred request is not a failed build or a
reason to restart normal training.

Package/build, browser qualification, guarded selection and actual live API
verification remain open. The independent daily publisher/scorer and retained
geometry cache are still active under their separate migration/retirement gates.
This reader source does not qualify extended numerical coverage, retire a writer
or complete the full plan.

## Immutable build, selection and live qualification

The original training job completed successfully; the subsequent 06:59:45–
07:00:24 native forecast ended unsuccessfully. Its new selected native stage
and service observation were retained separately. No post-training numerical
continuity claim follows from UI reader qualification; that gate remains open.
A second build opportunity was deferred while that job held admission. Once
it was terminal, the identical immutable package built in 5.78 seconds under
unchanged frontend limits. Existing Home accessibility/chunk-size warnings
remain. No resource guard was weakened or numerical job manually invoked.

Private browser checks passed all six ordinary pages at 1340×800/1280×720 and
both read-only summaries at 1280/650/380. Original state identity persisted as
clock-only expiry removed values. The actual packaged daily middleware used an
independent private copy of original committed state, returned v5 with exact
state/bundle/product identity, and returned 503 at original expiry with the
legacy cache absent. Configuration and normal OperationalApp bytes are exact
against the prior selected package.

The UI-only source a5c1a53 selected at 07:03:10 UTC through the existing service
lifecycle, preserving connection configuration/resources and exact previous
743809c override for reversal. Independent live six-page/summary checks passed;
Home screenshot was inspected. All requested wording/status/metadata/icons and
Energy/thermal views remain qualified; no mutation or page error was observed.
The live daily API at 07:03:54 UTC exactly matched the stable committed state
and selected interval projection. Its original issue 06:55:15 and expiry
07:10:15 UTC were preserved; its retained response is rejected by the client
parser at exact expiry without a replacement response. No complete daily date
was supported on that fallback-day issue; partial coverage was not relabeled.

Evidence in the same artifact directory includes BUILD_VERIFICATION.json,
PRIVATE_API_VERIFICATION.json, UI_ACTIVATION.json, live/browser.json,
LIVE_SUMMARY_BROWSER.json, LIVE_WEATHER_BROWSER.json, LIVE_API_VERIFICATION.json,
LIVE_DAILY_VIEW.json and original served state. Reversal restores ui-before.conf
through the existing UI lifecycle; do not change numerical producers or archives.
The original pending-build paragraphs above describe the earlier observation.
Daily scoring/geometry dependencies, external clients, native post-training
continuity and all remaining full-plan gates stay open.
