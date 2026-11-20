# Overnight forecast continuity on November 20

The 00:50 MST learner needed two scheduled retries and completed at 01:32:23.
At 05:17 the geometry, forecast, outcome scorer and six-hour learner timers
were scheduled. A read-only replay followed the predecessor chain through
121 consecutive household state generations and verified their original root
confirmations. For the window from 23:45 MST November 19 through 05:15 MST
November 20, it applied the earlier of the original weather and forecast
bundle expiries to each successive state.

The confirmed weather forecast stayed fresh throughout the learner retries.
Two later gaps account for 425.113 seconds of the 5½-hour window, giving
97.853% confirmed freshness. The first gap began at 03:55:15 MST and ended
at 03:56:15.532. Two preceding publication attempts had refused a segmented
temperature read at its deadline. The second gap began at 04:35:15 and ended
at 04:41:19.581. Three consecutive preissue captures at 04:25, 04:30 and
04:35 reached the issue deadline. An intervening state explicitly withdrew
the forecast before the next successful issue. An earlier isolated preissue
refusal did not exhaust the previous forecast's freshness. The journal
identifies the checks that refused the data. It does not identify the specific
operation that consumed the available capture time.

Using root publication times instead of confirmed readback times gives
412.736 seconds of gaps. Neither measure is a browser uptime measurement.
The replay and six journal refusals are retained in
`artifacts/shared-state-handoff-20261120.local/r76/overnight-continuity/`.
The replay accepts its recorded starting state ID to reproduce the same
window as the live head advances.

### How far the refused captures progressed

All four preissue deadline refusals (04:10, 04:25, 04:30 and 04:35 MST)
left complete frozen forecast intake bytes in the shared archive. For each,
the input identity matched, the embedded handoff matched the separate original
file, and the weather and thermal receipts resolved to their recorded bytes
and file signatures. Each thermal capsule named the same forecast issue.

| MST issue | Weather retained, seconds before issue | Thermal retained, seconds before issue | Frozen intake file last modified, seconds before issue |
| --- | ---: | ---: | ---: |
| 04:10:15 | 7.924 | 3.042 | 0.625 |
| 04:25:15 | 7.808 | 3.353 | 1.581 |
| 04:30:15 | 8.083 | 3.261 | 0.895 |
| 04:35:15 | 7.890 | 3.073 | 0.695 |

These file modification clocks place all four failures after the frozen
input file was written. They do not establish terminal readback, checkpoint
commit or publication. For further timing work, measure the existing intake
verification and checkpoint stages against the remaining issue time.

The source diagnostic now classifies both observed deadline checks and
reports the calling line inside the capture operation alongside the guard
that raised the exception. The capture, score diagnostics and cycle driver
suites passed 83 tests in a private checkout with the pinned helper and
literal policy files. The initial mixed-source run refused the helper hash
and the first private package refused a symlinked policy directory. The
diagnostic has not been installed. Receipts and the read-only reproduction
are in `capture-steps.log` and `verify_capture_steps.py`.
