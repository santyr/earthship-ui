# Attributing forecast work on HOME

Use two separate measurements. The systemd parent service can spend most
of its time waiting on a worker. Its CPU counter omits work in a sibling
scope. Conversely, an invocation of a numerical model cannot be inferred
from CPU time.

## Match managed workers

Run `scripts/review_worker_owners.attribute(samples, events, boot=...,
begin=..., end=...)` offline. Keep original samples private. Use UTC
microseconds for the half-open observation window and all event times.
Verify the boot before sampling and again when collecting journal fields.
Use SHA-256 hex digests for boot IDs, full worker unit names and systemd
invocation IDs. Normalize the boot ID to lowercase hex without hyphens.

* Sample the managed work slice once a second. Read each active scope's
  `cgroup.procs`. Follow the first process up to 24 parents using the
  process stat and cgroup files. Check start ticks before and after reading
  membership. Record a recognized service ancestor and its start ticks.
  Leave unknown ancestry empty. Keep no command lines.
* Supply one row per observed scope and time with `at`, `key` (scope
  digest), `owner` (service name and decimal start ticks as two strings,
  or null), `cpu` (usage_usec) and `peak` (memory.peak in bytes).
* Filter systemd user journal output to the supervised services and
  managed job scopes. Include a lead interval to identify service starts.
  Retain `at`, `boot`, `unit` (plain service name or scope digest),
  `invocation` (digest of USER_INVOCATION_ID or null) and `event`.
  Map service starting, started and failed records to `start`, `done`
  and `failed`. For a scope, `done` records successful startup.
  Its `account` record supplies `cpu_ns` from CPU_USAGE_NSEC and
  `peak_bytes` from MEMORY_PEAK. Omit missing counters.
* Keep exclusions, including scopes entirely missed between polls.
  Count unique service invocations separately from matched scopes.
  Sum CPU only over distinct matched scopes. Use the maximum individual
  peak for a service. Adding the peaks would assume simultaneous demand.
  Accounting can arrive after the last live sample. A terminal service
  record says nothing about forecast content or equipment activity.

## Count numerical work

For each successful reissue, match the existing last-result record to
the current state by both state and forecast bundle ID. Save the execution
report with these IDs and the forecast's original `origin`. Confirm the
archived state and its emission with `read_confirmed_state`. Verify that
the forecast's original clock and both identities agree before calling
`scripts/review_forecast_work.review_issue(row)`.

The report must have complete per-key counters and an intact report ID.
Count attempts, completions, failures, missing dependencies and cache hits
separately. Repeat attempts count evaluations beyond the first per key in
this opportunity. A hit can reuse a failed result. Zero hits cannot
demonstrate that a key was requested twice. Start over for each issue.
The counters exclude independent replays, API traffic, acquisition and
other processes. Compare against the actual publisher source for the
sampled period. Never treat missing or truncated observations as zero.

## HOME observations on December 25, 2026

The 09:25:15, 09:30:15 and 09:35:15 MST issues reached confirmed state
generations 27576, 27578 and 27580 after 64.45, 64.32 and 64.05 seconds.
The selected publisher and main readers agreed on all three archived
state checks. Both versions used identical numerical graph and
monitoring code. Their publication lock implementations differ.

Each issue reported three graph calls, eight distinct numerical keys,
eight successful attempts and zero missing dependencies, failed calls,
repeat evaluations or hits. Graph elapsed time ranged from 3.766 to
3.771 seconds, including guards. The two-call fixture in
`scripts/test_review_forecast_work.py` demonstrated a hit. Clearing
the results between calls produced a detectable repeat. The live sample
did not exercise that hit case.

### Worker measurements

From 09:26:29 to 09:37:29 MST, 660 polls captured 470 live scope
observations. The journal recorded 19 scope starts. Four were missed
between polls. Five of the 19 lacked complete accounting, including
those four. Two more scopes were already running when sampling began.
The 14 matched scopes belonged to 14 separate service invocations.

| Parent service | Matched workers | CPU seconds summed | Largest individual peak MiB |
| --- | ---: | ---: | ---: |
| household-calibrated-energy | 2 | 151.380 | 336.76 |
| household-calibrated-score | 2 | 115.327 | 422.16 |
| thermal-provisional-forecast | 2 | 50.001 | 220.00 |
| thermal-provisional-score | 3 | 33.866 | 407.54 |
| thermal-native-geometry-prepare | 2 | 10.642 | 184.48 |
| daily-pv-score | 1 | 8.973 | 115.14 |
| energy-current-forecast-snapshot | 2 | 1.494 | 70.57 |

The window covers the last two issues above. The first issue provides
numerical context only. The service counters include additional work
outside the reported graph. The October 31 service journal was unavailable
for a matched comparison. Earlier pooled scope counts include unrelated
work and lack the sampled parent links. These measurements cannot establish
a resource improvement or a change in downloads. Keep the legacy surfaces
listed in the [owner inventory](household-state-consumers-20261220.md)
until their consumer and reversal checks pass.
