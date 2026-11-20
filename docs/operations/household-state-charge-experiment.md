# Retained charger-phase diagnostic, 2026-10-31

The H04 endpoint diagnostic retains the selected operational storage baseline.
It does not qualify a taper/acceptance model, infer capacity from saturated SoC,
or complete S14 or the shared-state plan.

## Originals and interpretation

At cutoff `2026-10-31T23:28:06.198587+00:00`, the existing calibrated-outcome
index contained 94 origins. Its original bytes were frozen with SHA-256
`40072946c62f4f3f2145c579a0a70b2e146eb5d087bf665895210f9f23341f94`.
Eight read-only, one-second-paced OpenHAB persistence requests captured 313
`MPPT60_Native_ChargerStatusCode` events from October 24 through October 31
23:00 UTC. Original responses, acquisition clocks and hashes are retained.
No persistence write or new sensor collector was introduced.

`household/charge_learning.py` verifies original samples, complete scores,
endpoint source pins, forecast identities and original score arithmetic. Each
row keeps its actual selected calibrated-PV/profiled-storage baseline, raw-PV
comparison, initial SoC, physical bank and BMS source epochs. The data has one
bank/BMS cohort with 20.48 kWh nominal capacity. Missing or immature measured
endpoints are excluded, never filled from a prediction or with zero.

Phase is associated only inside a bounded pair of original persisted events;
unsupported codes, invalid barriers, unbracketed endpoints and brackets longer
than 24 hours remain unknown. These are **retrospective event brackets**, not
native acquisition times, confirmed physical phase-transition times or proof
that a stage was fresh/available at a historical forecast origin. The documented
current enum mapping does not establish a historical hardware/mapping epoch.
No row is relabeled as an as-served charger feature. Actual current serving
context has a separate source/expiry contract and rollout evidence in
`household-charge-model-context.md`.

## Candidate and evaluation

The diagnostic fits a median endpoint residual for each initial phase, requiring
at least three training rows for a phase. Unsupported/unseen test phases have
no candidate prediction. A training-only global median residual is the feature
ablation. Both corrections stay within 0–100% SoC and leave nominal capacity
unchanged. The initial phase is not repeated as a future phase schedule, and
this residual correction is not an identified physical acceptance curve.

Whole America/Denver days are held out. Training uses the last two eligible
complete days, a one-day embargo, purged overlapping target windows and actual
label-maturity cutoffs. Physical bank/BMS epochs and horizons are separate
cohorts; each row retains its original selected baseline/model identity. The
reported phase-support count is observational row support, not independent
charge-cycle support. Phase and time of day may be confounded. No fixed promotion
policy, prospective qualification or as-served phase reconstruction is claimed.

| Horizon | Qualified rows | Phase supported | Matched held-out targets | Matched coverage | Selected MAE | Phase MAE | Global ablation MAE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 hour | 93 | 88 | 47 | 68.12% | 0.61144 | 0.62504 | 0.62447 |
| 6 hours | 88 | 88 | 47 | 73.44% | 1.07710 | 0.84443 | 0.84667 |
| 12 hours | 82 | 82 | 42 | 72.41% | 0.99578 | 1.04131 | 1.11161 |
| 24 hours | 70 | 70 | 31 | 67.39% | 0.76540 | 0.93200 | 0.76625 |

MAE is in SoC percentage points on identical matched measured endpoints. The
candidate worsens overall MAE at three of four horizons. Its six-hour gain is
almost matched by the phase-free global residual. Upper-initial-SoC (>=95%)
slices have only 8/8/8/5 matched targets, with 26.67/32/33.33/25% coverage; the
24-hour upper-SoC MAE worsens from 0.26709 to 1.08139. There are no matched cases
with initial SoC <=30% or target SoC <=20%. Consequently there is no depletion,
storm-trough or full charge/discharge-cycle qualification. Coverage, phase,
upper-SoC and low-SoC slices, overprediction tails and fold parameters remain in
the machine-readable reports, including empty slices.

## Reproduction and verification

`scripts/run-household-charge-experiment.py` reads the frozen acquisition/index
and original scores. Invoke through the existing `household_job_run.py` launcher
and supported Python interpreter with `PYTHONPATH=openhab/scripts` plus the
Solar_PV analytics sources. Required arguments are `--state`, `--acquisition`,
`--output` and `--horizon-hours` (1, 6, 12 or 24). This CLI performs no network
acquisition, model selection, publication or equipment command.

Private originals and results are in
`artifacts/shared-charge-experiment-20261031.local/`. Each `h1`, `h6`, `h12` and
`h24` directory contains immutable index, acquisition, dataset and experiment
artifacts. All four CLI replays yielded identical dataset/experiment IDs; an
existing artifact with different bytes is rejected. The acquisition used the
existing 75-second read budget, eight-request cap and five-second request limit;
experiments and tests used 256–768 MiB, 24 tasks and a 90-second admission.

The final 47 affected checks cover the six S14 accounting/conditional-baseline
invariants, source expiry, original-score mismatch rejection, bounded inventory,
phase bracketing, unseen phase censorship, training/test isolation, separate
physical cohorts and the previously deployed phase-bearing model paths. The
first test run found two fixtures passing strings to the aware-datetime API;
the fixtures were corrected without changing that API or weakening assertions.

The numerical model and services were unchanged by this experiment. S14 remains
open for synchronized terminal/controller/AC boundary reconciliation, continuous
post-100% terminal-energy targets, independent charge/discharge/storm episodes,
identifiable acceptance candidates and full common-feature/serving integration.
Completion ETA stays unknown. Neither Float nor terminal charge energy becomes
extra recoverable capacity or an automatic battery reset.

### Selected overnight reserve in November

For the six Denver nights beginning November 13–18, the evaluation chose the
last confirmed issue from the fixed shared hourly index before each 20:00
window. The window ended at 11:00 the next day. All six selected storage
products covered the window and matched the BMS stream epoch, physical bank and
nominal capacity. The existing read-only whole-night collector retrieved atomic
BMS receipts and retained its original coverage and sequence checks.

At all 90 forecast timestamps there was qualified meter evidence. For each
night, the minimum among the 15 matched meter readings equaled the lowest SoC
across the qualified observation intervals. BMS coverage ranged from 99.977%
to 99.990%. Every selected forecast overstated the observed minimum. Mean
overstatement was 1.446 percentage points and the largest was 2.788 points.
Holding initial SoC constant would have overstated the minimum by an average
of 12.333 points. Five of six final matched meter readings were above their
overnight minimum. Endpoint scoring alone would miss those dips.

The lowest observed values were 83–84%. These six windows provide no
low-reserve or first-cutoff timing qualification. Forecasts have an hourly
point grid and the BMS observations contain short gaps. Errors describe the
recorded points and qualified intervals.

Use `scripts/score-household-storage-night.py` with the shared store, indexed
outcomes directory and pinned compressed night packet. The six read-only
acquisitions, original confirmation markers, file hashes, reports and separate
point-matching check are under
`artifacts/shared-state-handoff-20261120.local/r75/storage-trough/`.

### November 20 whole-episode holdout

The original October 31 archive alone had no eligible whole-episode folds.
Extending the same calibrated-outcome source through November 4 at 12:00 UTC
yielded eight observed overnight returns to reported 100% SoC. Minimum SoC
was 80–84%. A return starts at the last reported 100% before a decline and ends
at the first reported 100% after it, within the same BMS stream epoch and
across a Denver midnight. One lasted nearly 45 hours. The longest individual
gap in qualified observations was 0.184 seconds. These are meter-defined
intervals. Physical charge completion and statistical independence remain open.

Only forecasts with both origin and target inside one interval enter the trial.
Each fit uses the last two eligible training intervals, with a 24-hour embargo
before the start of the held-out interval. Training requires its closing meter
reading, endpoint label and right-hand phase bracket to have matured. Original
October rows are retained verbatim as inputs. Later origins use pinned score
receipts and persisted phase observations. Historical as-served phase availability
remains unknown.

| Horizon | Eligible rows inside intervals | Test folds | Matched / held-out rows | Incumbent MAE | Phase correction MAE | Global correction MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 h | 108 | 2 | 57 / 61 | 0.534 | 0.627 | 0.542 |
| 6 h | 83 | 2 | 37 / 51 | 1.724 | 1.353 | 1.357 |
| 12 h | 53 | 2 | 25 / 39 | 4.783 | 5.985 | 5.819 |
| 24 h | 20 | 0 | 0 / 0 | — | — | — |

Errors are percentage points of endpoint SoC on identical matched rows.
Only one interval contained 24-hour forecasts. Six-hour error decreased, but
the global correction explains almost the entire decrease. The phase correction
increased mean error at one and twelve hours. Retain the incumbent.

The pinned acquisitions, four extended datasets, trial and independent arithmetic
check are under `artifacts/shared-state-handoff-20261120.local/r76/charge-cycle-holdout/`.
Run `python3 verify_extended.py` there to check the successful trial against the
original inputs. Report ID is
`028dff6e5ef279dd515a50d8cc215060e5ac7d7e984fa9009d822cd7c3b1f93e`.

### Charger phase actually captured at issue

A separate read-only audit followed the original scored forecast digest to its
calibrated forecast and then to the plan document named in that forecast.
It matched both plan digests and the internal receipt reference, the forecast
issue and snapshot clocks, and the phase field in the retained source snapshot.
For an available phase, the native update, acquisition and assessment all
preceded or equaled the issue, and the original expiry followed it.

Of 108 distinct eligible origins across the eight meter-defined episodes,
61 carried a valid derived charger phase. They comprised 40 not charging,
17 bulk and four float. Earlier plan inputs omitted the field at the remaining
47 origins. At all 61 captured origins the phase agreed with the retrospective
event bracket. The phase is derived controller context with an unknown hardware
epoch. The audit establishes its availability in the named forecast inputs.

All 61 one-hour, 51 six-hour and 39 twelve-hour held-out rows carried a phase
at issue. Applying the previously frozen training coefficients reproduced
every matched count and MAE in the table above. The 4, 14 and 14 respective
unmatched rows had phases with insufficient training support. When training
also required original issue-bound phase evidence, no fold met the existing
two-training-episode and embargo requirements. There was no 24-hour test fold.
A fully issue-bound predictive trial needs additional complete episodes.

Evidence is in the `issued-phase/` directory under the whole-episode holdout.
The report digest is
`8b3e585c2e6fe9883ae06ba306a1a28507329a5f87eb122c351c4f8e87e2c30b`.

### Shared forecasts with charger phase captured in training and test episodes

The November 20 read-only trial froze 162 hourly index entries from November
13–20 and read bank SoC through November 20 at 12:00 UTC. Thirty six-hour
receipt chunks yielded six overnight declines and returns to reported 100% in
one BMS stream epoch. The minima were 83–84%. The largest gap between qualified
readings within any episode was 6.81 seconds.

Within the six windows, 116 original confirmed forecast issues had indexed
scores. Of these, 115 had a valid initial charger phase at issue. Counts were
78 not charging, 26 bulk and 11 float. The remaining issue retained its
unavailable phase. Each score was checked against its confirmed publication and
original forecast preparation. A second readback verified the phase and its
original expiry against the charge context in the stored initial conditions.

Training and test both used the original phase, preserving each forecast cohort,
bank and stream epoch. A label could enter training only after both score
assessment and episode closure. The two-training-episode, 24-hour embargo and
three-training-rows-per-phase requirements were unchanged. All three horizons
with test support share one held-out episode beginning November 18.
Errors below are mean absolute percentage-point errors in reported SoC.

| Lead | Eligible endpoint rows | Matched / held-out | Incumbent | Phase correction | Global correction |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 h | 110 | 12 / 13 | 1.009 | 1.033 | 1.009 |
| 6 h | 81 | 8 / 9 | 1.011 | 0.580 | 0.570 |
| 12 h | 49 | 6 / 7 | 3.136 | 2.461 | 2.461 |
| 24 h | 5 | 0 / 0 | — | — | — |

Each unmatched held-out row had an unsupported float correction. The phase
correction did worse than the single global correction at one and six hours,
and gave the same twelve-hour error to the reported precision. Retain the
incumbent. Additional held-out episodes, lower reserves, and measured charging
energy are still needed to evaluate taper or reserve protection.

The server-side command `scripts/evaluate-household-charge-episodes.py`
takes a pinned dataset and episode inventory. It preserves original issue,
target and label timestamps alongside the split clocks. The command reproduced
the previous four historical horizons and all four new shared horizons.
Forty-one focused tests passed. No serving process or model was changed.

The private packet is `artifacts/shared-state-handoff-20261120.local/r76/shared-charge-holdout/`.
The verified result is `result-r2.json` with identity
`5f5240b07d598899373b6482b010e30b10128cb780be713984203c774b6cda47`.
