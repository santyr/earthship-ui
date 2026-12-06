# Server presentation migration

The household production server serves built assets, the existing same-origin
OpenHAB REST/SSE proxy, and household presentation and interaction middleware.
The browser renders prepared views and submits explicit interactions.

| Area | Server owner under `src/server/presentation` | Prepared output |
| --- | --- | --- |
| Home and live sparklines | `homeLive.js`, `homeHistory.js`, `liveHistorySparkline.js`, `batteryCard.js` | `home-metrics` and `home-sparklines` carry formatted readings, bounded series, original receipt provenance, and held tails. |
| Energy and Earthship | `energyLive.js`, `energyForecast.js`, `storageForecast.js`, `earthshipObservations.js` | `energy-live`, `energy-forecast`, `storage-forecast`, and `earthship-live` carry summaries, observation labels, thermal flow and original clocks. |
| Station, astronomy and alerts | `stationStatus.js`, `frontHouseTemperature.js`, `astronomy.js`, `telemetryAlerts.js` | Dedicated scopes carry units, status, availability, ordered alerts and accessible labels. |
| Daily, hourly and detail weather | `forecastDetails.js`, `dailyForecast.js`, `hourlyForecast.js`, `forecastProducer.js` | Prepared rows, conditions, rain and wind, chart options and tooltip text with original deadlines. Retained weather carries its original issue and a last-available label. |
| History and Bitcoin | `inlineHistory.js`, `modalHistoryOwner.js`, `historyChart.js`, `bitcoinChart.js` | Registered chart IDs select bounded series, extrema, overlays, tick labels, tooltips and leases. Candles are prepared on the server. |
| Model inspection and advice | `thermalModel.js`, `householdAdvice.js`, `energyMonitoring.js`, `profiledEnergy.js`, `weatherSensitivity.js` | Prepared labels, chart controls and uncertainty, cohorts, original deadlines and advisory availability. |
| Equipment and human records | The existing controls, Skylight, shade policy, preview and advice middleware | Permission, phase and status views and interaction tickets. Equipment commands remain under their existing owners and gates. |

The shared presentation transport checks ordering and liveness, coalesces
subscriptions, and withdraws a view when the connection cannot renew it.
A transient chart refresh failure can preserve the last prepared plot only
until its original lease. The server bounds history work and response sizes.
Browser geometry, focus, chart rendering and user event handling remain local.

## Evidence

The guarded unit suite at `19883be443a2` passed 3,458 tests across 238 files.
The separate Node suite passed 137 cases at `f6ad38d62999`. The safe-compat
shared-state build at `19883be443a2` classified 89 application modules in four
JavaScript chunks, with zero forbidden modules. All ten produced assets
matched the installed chart release. The installed server's legacy registry
limit differs from the review source. Both initialize in shared mode. Only
the reviewed source initialized in legacy mode in a no-network probe.

Five focused Chromium cases passed on the audited build, covering Controls
at the tablet and laptop viewport sizes, chart refresh leases, and a station
outage. The full browser fixture run and matched-affinity 30-minute repeat
remain pending after host memory pressure deferrals.

A completed 30-minute installed-release soak had 375 contained samples, six
route cycles, and no process or memory-limit events. Its eight in-run budgets
passed. The retained development baseline used different renderer CPU
affinity, so the following figures describe the workloads as recorded.

| Metric | Development baseline | Installed chart release |
| --- | ---: | ---: |
| Foreground renderer CPU p95, one core | 18.71% | 5.18% |
| Background renderer CPU p95, one core | 3.19% | 1.00% |
| Foreground all-renderer RSS p95 | 544 MiB | 302 MiB |
| Two-frame round-trip p95 | 22.08 ms | 25.52 ms |
| Warm post-GC JavaScript heap median | 29.00 MiB | 16.46 MiB |
| Requests per second | 0.441 | 0.104 |
| SSE events per second | 11.05 | 1.15 |
| Encoded bytes per second | 49,257 | 10,168 |

RSS and JavaScript heap are distinct measures. The comparison does not
establish a memory leak or isolate a cause for the CPU difference. Operator
laptop and YouTube verification are outside these host measurements.

## Release and rollback

Follow the production recovery procedure in the [README](../../README.md).
Use the guarded selector for the installed release. Preserve the original
release directory, service fragments and private configuration. Verify the
manifest and its declared release/shared mode before selecting either
artifact. After a restart, verify the root, asset hashes, prepared views,
forecast identity and original deadlines. Development module routes should
return 404.

The chart release's exact return artifact passed its 230-file manifest check
and started in a disposable loopback smoke test in its original shared mode.
The loopback test used isolated sources. A live switch and the external
middleware behavior on that switch remain unverified.
