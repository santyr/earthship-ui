# Thermal scoring pressure diagnostic — 2026-11-04

At 01:39 UTC, the selected `thermal-provisional-score.service` had failed its
01:38:20–01:38:32 UTC scheduled invocation. Its managed child scope was
`earthship-job-9d050a611f674c36a20236636d1b248c.scope`. The child reported
`score_withheld`, `validation_refused`, with the failure site at
`household_forecast_score.py:41`, the already-refused pressure latch. The scope
recorded 512 MiB peak memory, 10.468 seconds CPU and 11.833 seconds wall time.
The peak is consistent with reaching the admitted cap but does not identify
the first pressure refusal by itself. No original exception was preserved in
that diagnostic; its precise cause remains unproven.

The selected scorer remains the immutable native stage
`shared-native-complete-7b57367-20261103T231134Z/final`, deployment
`54e9dfe7431d73949c95d10803676230b3bc2611f703a7a62f91669f92150826`.
The learner timer's next scheduled run was 01:50 UTC. This inspection did not
reset its exhausted activation retries, trigger fitting, or change any limit.

The source correction gives the sampled pressure latch a fixed failure category
captured from the first exception. Later callbacks report that category rather
than replacing it with generic validation refusal. The latch stores no original
exception or traceback and continues to refuse the entire invocation. Existing
fixed-category filtering keeps dynamic exception text out of diagnostics.

All 11 `test_household_score_pressure.py` tests passed in 0.77 seconds through
the existing 256–512 MiB, 24-task, 90-second test wrapper. Added checks cover
worker-limit refusal, RAM headroom refusal and I/O refusal across subsequent
callbacks, including omission of original exception text.

This change is not deployed. Qualify an immutable scorer package before
selection, then verify scheduled diagnostics. Memory usage and the underlying
runtime failure still require investigation; the source test does not establish
successful scoring or completion of S20/S22.
