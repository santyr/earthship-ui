# November 20 selected UI and forecast reconnect soak

Release manifest `022724ffa55aa3b5c0b30f91c5b57fa64d1fd24e30bdc12df9b4beeaffdc82fe`
was serving throughout the 1,802-second Chromium workload. Opening and closing
checks bound the same service process to all 211 release files and its private
configuration. Six cycles exercised eight routes, foreground/background
transitions and chart/detail dialogs. The retained development recording and
immediate production predecessor had matching workload settings and modal
counts. All measurements below are for the household host, with extensions
disabled. The laptop check is operator-owned.

| Measurement | Retained development | Immediate predecessor | Selected release |
|---|---:|---:|---:|
| Foreground renderer CPU median (% of one core) | 3.193 | 0.396 | 0.398 |
| Foreground renderer CPU p95 (%) | 18.711 | 4.187 | 5.763 |
| Hidden renderer CPU p95 (%) | 3.192 | 0.9975 | 0.9970 |
| Foreground app renderer RSS p95 (bytes) | 499,601,408 | 268,009,472 | 265,748,480 |
| Requests per second | 0.441 | 0.276 | 0.274 |
| SSE messages per second | 11.049 | 0.809 | 0.853 |
| Encoded network bytes per second | 49,257 | 13,770 | 14,222 |

All eight measured performance budgets passed. The p95 two-frame round trip
was 19.6 ms against a 50 ms ceiling. Hidden CPU was close to its 1% ceiling.
In four warm same-route checkpoints, post-GC heap ranged from 17,118,772 to
17,416,668 bytes. DOM nodes held at 2,932 and listeners at 45. The final route
had zero charts, zero intervals and one timeout. The guard recorded no memory
or task limit events. These finite measurements do not establish a memory leak
or isolate the effect of the reconnect change. Live household activity varied.
A bounded demand audit also ran on separate CPUs during this recording.

Across 85.8 seconds of consecutive hidden samples with unchanged document and
visibility revision, Chromium recorded zero requests, bytes or SSE events.
Connection counts cannot be inferred from traffic alone. All 95 failed requests
were browser-reported cancellations (66 event streams and 29 fetches). One
instrumentation sample lost its execution context during navigation. The
recording reported no application exception. The largest observed encoded
inline and modal chart responses were 162,724 and 293,025 bytes respectively.

The raw profile, input hashes, selection evidence, historical comparisons and
transport audit are in
`artifacts/forecast-reconnect-20261120.local/selected-soak-r1/`.
The rollback entrypoint is `artifacts/forecast-reconnect-20261120.local/release-r2/bin/node`
with `artifacts/forecast-reconnect-20261120.local/select-ui.mjs --rollback`
from the implementation worktree. The soak made no deployment change.
