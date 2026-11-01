# Analytics shared-state migration: source and live-input qualification

The effective service review identified analytics acquisition and UI publishing
as readers of independently issued weather/PV/energy publications. Tracing their
selected scheduled module also found the hourly `energy-data-quality` reader,
including both qualified and unqualified quality paths. These three service
entrypoints must migrate together before the legacy acquisition is retired.

## Operational applicability across polling phases

Database acquisition and UI publication have different schedules from the common
household writer. The operational Energy detail therefore selects its forecast
from the existing `operationalHouseholdState`, exactly like Energy's chart,
outlook and other forecast tiles. It does not select a five-minute-old database
publication while the page displays a newer bundle. Missing/expired common state
withholds the forecast rather than falling back to the analytics Item; measured
analytics remain independently available. Stored v6 publications retain their
original as-of provenance for database history and quality monitoring.

The additional source check passes 132 frontend tests, including same-state
selection, clock expiry, missing-state no-fallback and measured-detail isolation.
Cold staging preserves the previously selected geometry source root because the
integration checkout's daylight helper differs. The initial cold build exhausted
a 768-MiB development leaf; the established 256–1024-MiB cold-UI profile with bounded
compiler pools passed without changing production/system limits. All partial
stages and browser diagnostics remain distinct from accepted release evidence.

## One shared publication

`household/state_analytics.py` projects one validated committed state into a
compact identified view. It retains state/snapshot/bundle/scenario, weather and
product IDs, original publication/forecast clocks, quality and entity/scope/unit.
PV uses the existing selected calendar projection, including native-step boundary
distribution and 23/25-hour days. Storage/thermal summaries include original
initial values. Missing coverage is unavailable, never zero. The older whole-home
thermal scope is preserved separately from the current hallway model scope.

The canonical projection string survives database/HTTP number formatting without
losing its original identity. The backend and browser validate the closed view,
content digest, clocks, local-day bounds and scopes. Read-time expiry, parent
staleness and day filtering do not alter that original. Expired forecast values
are withheld while measured accounting/AC remains available. The expandable UI
references retain the actual parent IDs; no new control or provider path exists.

The isolated Solar_PV change is based on deployment-aligned commit
`3213415309c9dee45597df64872a92bb100624cd`; its baseline affected modules were
compared to the selected reader before editing. Its
`earthship_energy/shared_forecasts.py` adapter uses the existing forecast table and
dedicated append-only role. One publication marker carries the compact string.
Both SQL marker timestamps mean the **original committed publication event**;
forecast origin and expiry stay separate inside the projection. Conflicting
immutable keys roll back, and an invalid latest marker cannot select an older
state or legacy families.

The source flags are explicit: acquisition `--shared-state-store`, UI publishing
`--shared-forecasts`, and data quality `--shared-forecasts`. V6 UI transport and
the old v5 flag are mutually exclusive. Shared UI assembly also skips the hidden
legacy `daily_pv_kwh` query inside the v4 accounting/AC base builder; the shared
attachment is its sole forecast source. Accounting, subsystem health and existing
quality/event policies remain. Compatibility source and original history remain
for named rollback/older callers, not an implicit operational fallback.

## Evidence and release boundary

Private evidence is `artifacts/shared-analytics-20261101.local/`:

- Original Solar_PV checkout/index/status fingerprints precede worktree creation.
- `LATEST_LIVE.json` identifies a read-only live state/projection capture. Its
  storage minimum matches the existing same-state OpenHAB projection; PV product
  identity and calendar totals match the existing common calendar projection.
- `LIVE_DATABASE_CONTRACT.json` retains actual table constraints and dedicated
  writer privilege verification from a read-only transaction. No table migration,
  database mutation or privilege change was performed.
- Targeted backend, browser/parser/modal tests and the application build passed.
  The first broad analytics run lacked sandboxed Docker fixture access; a later
  run with the existing cached PostgreSQL image passed. Final qualification is
  retained separately after the hidden reader-query removal.
- Both required browser sizes (1340×800 and 1280×720) passed geometry, expanded
  reference and retained-Item expiry checks. Screenshots were inspected: current
  quantities/references fit with panel scrolling, expired estimates disappear,
  and measured accounting remains. This does not qualify phone layouts.

Final source verification is pinned by `SOURCE_QUALIFICATION.json`: 953 analytics
tests (29.34 seconds), 28 common projection/calendar/view checks, 120 frontend
checks, build and two browser cases (6.9 seconds). Four retained screenshots have
content hashes; the current 1280×720 and expired 1340×800 captures were inspected.
The original Solar_PV status, index and HEAD still match their recorded values.

No production analytics/UI selection changed during source qualification. Next:
pin both repositories and the complete staged runtime dependencies, verify a
cold release and paired rollback, deploy the compatible UI reader first, then
acquisition/publisher/quality flags. Verify real append/idempotence, downstream
v6 publication, normal timer operation and current-state applicability. Add these
database publication parents to retained consumer/root evidence. Preserve all
original rows, selected upstream producers, equipment owners and resource bounds.
The full S00/S19/S20/S21 and other shared-state acceptance gates remain open.
