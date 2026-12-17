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
All 140 standalone Node cases passed at `fe5d04e`. The full isolated browser
fixture project passed 176 cases at `ad3cacb`, including forecast disclosure
lifecycle, historical thermal display and chart recovery. The separate
sensor integration project requires its disposable OpenHAB and LoRaWAN stack.

The safe-compat shared-state compiler audit classified 89 local application
modules across four JavaScript chunks, with zero forbidden entries. The
selected release `2b61c09e6897` served six checked files with matching hashes.
Vite client and raw source paths returned HTTP 404.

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

A separate 1,802-second recording matched the development baseline's browser,
workload and CPU affinity. The reported host RAM differed by 16 KiB and live
inputs varied. The selected predecessor measured 6.57% foreground renderer
CPU p95, 310 MiB all-renderer RSS p95, 25.01 ms two-frame round-trip p95 and
1.11 SSE events per second. Its inclusive background CPU p95 was 1.195% against
a 1% ceiling. All four exceptions straddled Shades-to-Controls navigation and
tab hiding. Fully hidden intervals measured 0.396% CPU p95 across 17 samples.
The repeat on manifest `2b61c09e6897` ran 1,802 seconds and passed all
eight measured budgets. Foreground and background renderer CPU p95 were
4.98% and 0.80% of one core. All-renderer RSS p95 was 305 MiB, two-frame
round trip p95 was 19.53 ms, and SSE traffic averaged 1.09 events per second.
Warm post-GC heap ranged over 296,360 bytes, with identical DOM node and
listener counts across four same-route checkpoints. All 67 reported request
failures were cancellations. One instrumentation sample lost its context
during navigation. Reported host RAM still differed by 16 KiB and two
controller test runs overlapped the repeat. These figures remain descriptive.


## Release and rollback

Follow the production recovery procedure in the [README](../../README.md).
Use the guarded selector for the installed release. Preserve the original
release directory, service fragments and private configuration. Verify the
manifest and its declared release/shared mode before selecting either
artifact. After a restart, verify the root, asset hashes, prepared views,
forecast identity and original deadlines. Development module routes should
return 404.

Release `2b61c09e6897` introduced retention of original weather, energy, storage and
conditional thermal displays as historical when the source is unavailable.
A historical thermal response carries its original issue and source validity,
the prepared trajectory and a stale label. It drops advice, candidate actions
and performance claims. The guarded selection verified all five forecast
views and household advice with the existing policy gates. A five-minute
live SSE check saw 110 available frames, including 24 thermal plots. Controlled
tests cover falling back to stale and returning to fresh data. The live check
did not exercise a natural stale transition.

The selected successor `d567701f9b16` preserves the browser assets and changes
only server SSE admission. Isolated TCP testing verified all five scopes for
each of 12 clients, HTTP 503 before replay when full, and successful admission
after a slot cleared. Live readback after selection verified five available
views from one issue and matching household advice.

The immediate rollback returns to `2b61c09e6897`. The recorded selector
verifies the owned drop-in before removing it and checks the predecessor
manifest, launch command and inherited environment after restart.
