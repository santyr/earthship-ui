# Home freshness alert presentation

Home no longer displays telemetry freshness alerts in the header winner,
additional count, expanded list or live announcements. The existing alert
projection and freshness rules remain unchanged. Other pages retain freshness
alerts; battery faults and other operational alerts remain visible on Home.
The visible alert ordering/count are recomputed after filtering, including
route changes. The previous SoC hold and removed last-reading label remain.

Signed source `20fc336ebe1435177741fc726ac6e918b3699fb6` changes only
`Header.svelte` and `HeaderAlerts.svelte` in the packaged UI. Twenty focused
header/console tests pass, including Home-to-Energy restoration and battery
fault priority. The production build passes. The isolated package preserves
exact public configuration bytes and all other UI files from the previous
`ui-1226a3505f1e` release.

The existing UI service selected `ui-20fc336ebe14` at 13:52:17 UTC, retaining
configuration and service resource properties. HTTP source checks, normal
routes and the calibrated-performance API pass. Actual read-only browser
checks at 1280×720 and 1340×800 pass Home/Energy/Home navigation with no page
errors, mutation requests or horizontal overflow; all ten Home weather icons
render. No active freshness alerts happened to be present in these live
samples; route-specific filtering is exercised by the focused fixture tests.

Two original browser navigation timeouts and a separate diagnostic failure
are retained, without passing credit. Kernel diagnostics proved the custom
64-task scope blocked Chromium startup. The runner's existing default 96-task
profile passes with the same 512 MiB/90-second bounds, two-CPU affinity,
472,961,024-byte peak, 78 peak tasks and zero memory/task limit events. No
production service or native-model ceiling changed.

Private receipts and rollback bytes are retained in
`artifacts/home-freshness-alerts-20261104.local/`: `UI_TESTS.json`,
`UI_BUILD_RESULT_V2.json`, `UI_PACKAGE.json`, `UI_ACTIVATION.json`,
`UI_BEFORE.conf`, `UI_SELECTED.conf` and `UI_LIVE_BROWSER_V4.json`.
The previous immutable release remains available. This presentation change
does not complete the shared-state plan or qualify a model or equipment action.
