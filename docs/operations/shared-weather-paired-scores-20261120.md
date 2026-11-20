# Paired forecast errors for stored household weather scores

The November 20 read-only census covered all 1,670 stored scores in scope
`c678059b5ea3947fac8db20b439f3aed8c9b9e5c747e58ea8865c073253142d7`.
Every stored score matched its registered target and emission. All 1,670 had
compatible measurements and both raw and local forecasts. The 6,785 targets
awaiting discovery at the earlier census are outside this population.

The report reuses the existing scoring policy, giving equal weight to local
target dates, then distinct target intervals, then origins and versions.
Temperature uses the 80% interval score in °C. Wind uses mean absolute error
in m/s against the existing reference derived from native boundary wind
values. Lower values are better for both metrics.

| Kind | Forecast cohort prefix | Pairs | Distinct targets | Denver dates | Raw | Local | Supported subgroup regressions |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| temperature | 26aaab13 | 214 | 88 | 5 | 9.290 | 8.145 | 3 |
| temperature | 6f78f0dd | 238 | 125 | 7 | 8.667 | 10.964 | 11 |
| temperature | 8b5fffff | 558 | 87 | 5 | 9.651 | 7.555 | 0 |
| temperature | ec92734b | 128 | 88 | 5 | 9.941 | 8.756 | 5 |
| wind | 125c813e | 46 | 36 | 4 | 1.261 | 0.356 | 0 |
| wind | 1ec9bd15 | 309 | 47 | 5 | 1.009 | 0.290 | 0 |
| wind | 9555dc46 | 67 | 40 | 7 | 1.146 | 0.292 | 0 |
| wind | e70eddbc | 110 | 44 | 5 | 0.988 | 0.306 | 0 |

The original descriptive criteria passed for one of the four temperature
cohorts and all four wind cohorts. All comparisons retain the original
measurement cohorts, method and grid, observation and scoring policies,
runtime, and scoring source manifest. Each cohort covers four to seven local
dates. The results do not establish independent validation, seasonal
performance, coverage calibration or grounds for promotion.

Run `scripts/report-shared-weather-scores.py` with the supported weather Python
interpreter, `--database` pointing to the production scoring index and
`--scope` set to the recorded scope above. It uses one read-only SQLite
transaction and emits a bounded JSON report. A fresh run sees any later
scores. The retained November 20 report contains 182,395 bytes and has
summary identity `ae5fac2e01003a02fbc2362b9e4e29fdcc96a4eb0b6009512be37d9736646848`.

### Observed interval coverage

Each paired metric uses only targets and forecast versions for which both
sides supplied that metric. The score review uses that metric's distinct
target and date counts to assess support. This matters when a local forecast
has an interval and the native reference supplies only a point. The full
active-policy summary still describes everything the policy supplied.

| Temperature cohort prefix | Raw 80% interval coverage | Local 80% interval coverage | Raw mean width (°C) | Local mean width (°C) |
| --- | ---: | ---: | ---: | ---: |
| 26aaab13 | 63.1% | 76.8% | 4.825 | 5.375 |
| 6f78f0dd | 78.9% | 68.0% | 6.086 | 6.986 |
| 8b5fffff | 63.2% | 58.2% | 4.688 | 4.617 |
| ec92734b | 79.3% | 87.7% | 7.337 | 8.240 |

All four wind cohorts lacked a matched native interval. Their point errors
remain available. A separate read-only SQL aggregation reproduced coverage,
width and interval score for every temperature cohort. The eight primary
score reviews reproduced the earlier results. The corrected report identity
is `497fc4691b7adfc612d3aca6ba1fd6eef26757c7dde5c6c9d29a62c1263bcd72`.
The four to seven local dates per cohort support a descriptive coverage
estimate only. The operational probabilities and forecast selector are unchanged.

The captured command output and independent SQL check are
`metric-pairs.log` and `verify_interval_pairs.py` in
`artifacts/shared-state-handoff-20261120.local/r76/outcome-rollout/`.

### Retrospective model review

The offline evaluator now requires paired values for the primary metric and
MAE in its score and subgroup decisions. A probability-review decision counts
dates with actual candidate interval coverage. The evaluator continues to
report descriptive measures that only one side supplied, such as candidate
CRPS or WIS.

A checksum-verified review of the two historical experiment inventories
recomputed eligibility from the archived metric support. In every overall
and subgroup comparison, all forecast pairs had both primary scores and both
point errors. The original score and probability-review decisions reproduced.

| Retained inventory | Cohorts | Comparisons | Met score criteria | Met probability-review criteria |
| --- | ---: | ---: | ---: | ---: |
| Marginal experiment | 25 | 67 | 3 | 1 |
| Native marginal experiment, including contiguous lead partitions | 29 | 80 | 12 | 4 |

These counts describe each inventory separately. A comparison can meet the
criteria for human review while operational probability calibration remains
unqualified. The audit used retained scores without refitting models. Evidence
and replay logic are in `verify_historical_metric_support.py` and the
`historical-metric-support.log` and `historical-native-metric-support-r2.log`
files in the same private evidence directory.

### Recovery of temperature observations from November 13–20

At 13:26 UTC on November 20, the unindexed emission backlog contained 6,785
distinct declared targets. Of these, 4,974 already had a timely retained
observation, 390 had passed the seven-day acquisition deadline, and 1,095
had yet to mature. The remaining 326 targets needed 18 distinct temperature
observations and 12 hourly wind observations.

The existing readers recovered all 18 temperature observations at 13:29 UTC.
A private replay scored 314 temperature targets from 182 original emissions.
Independent verification reproduced every raw point error and each available
interval score, and checked the original emission time, policy, observation
digest and assessment time. None of these targets had a paired local score.

All 12 wind hours had readings. Their usable coverage ranged from 870 to 3,210
seconds, below the required 3,420 seconds. The independent station temperature
reader reported 3,600 seconds of coverage in each of the same hours. Wind
scores remain unavailable for these hours.

At 13:37 UTC a read-only production check found zero of the 314 target IDs
in the live index and zero of the 18 observation files in the live store.
The verified private manifest and readback are in
`artifacts/shared-state-handoff-20261120.local/r76/outcome-rollout/observation-recovery/`
under `score-verification.json`, `station-history.json` and `live-readback.json`.

At 13:39 UTC two fresh scorer processes exercised one of the original
emissions in a private SQLite queue. The first registered all 19 declared
targets and scored the eight that were due, using the retained observations
without requesting new measurements. All eight scores matched the independent
replay on forecast, observation (including acquisition time), provenance and
metrics. The second process registered the same emission again and added zero
scores. All eight stored score bodies were byte-identical across restart and
both runs left 11 targets pending. The process receipts are
`restart-first.json` and `restart-restart.json` alongside the private manifest.

A separate private run at 13:40 UTC exited abruptly after its first score
commit. A fresh process registered the emission again, preserved the exact
committed score and completed the remaining seven. A third process added
zero scores. The 11 pending temperature targets run from November 20 at
19:00 UTC to November 28 at 19:00 UTC. All were still in the future.
The three audit exit codes were 73 (deliberate interruption), 0 and 0.
The evidence files use the `interruption-` prefix in the same directory.
