# Retained demand experiment, 2026-10-31

This is an H01 diagnostic refinement, not complete H01 acceptance or a model
promotion. The selected operational demand profile remains unchanged.

`household/demand_learning.py` reads the existing calibrated-outcome index,
identity-verified samples and complete compressed original scores. The existing
outcome validator recomputes original AC interval accounting and score arithmetic.
The adapter checks complete-score/sample agreement, original AC source pins,
actual label knowledge cutoff and one native AC stream epoch. It retains each
origin's selected demand-model identity and compares predictions on identical
qualified covered intervals. Missing coverage is never changed to zero or
expanded into a nominal full-hour truth.

The diagnostic candidate splits the observed current-AC anomaly relative to the
selected hourly demand forecast at a training-only median. It learns group
residuals from training days and compares with the selected baseline and a
training-only global-residual ablation. Whole local days are held out with a
one-day embargo and target/label maturity checks. Observed AC anomaly is not a
confirmed behavior mode. Clouds, extra conservation, actions and responses to
advice are not inferred from it.

At cutoff `2026-10-31T20:37:52.439750+00:00`, 94 indexed origins yielded 92 rows;
one had no retained sample and one had insufficient coverage. Across four
held-out days, 57 targets had matched candidate/baseline inputs. Nine held-out
rows lacked the required current-AC feature, giving 86.36% matched coverage.
Six selected load-model identities are retained per origin; there is one AC
stream cohort and no duplicated observed target window.

| Metric on matched targets | Selected baseline | Candidate | Global residual ablation |
|---|---:|---:|---:|
| Mean absolute error, kWh | 0.02826465 | 0.03792665 | 0.02841170 |
| Maximum overprediction, kWh | 0.07193505 | 0.11319526 | See retained report |

The candidate is worse. Retain the operational baseline. No fixed promotion
policy exists, and these reconstructed diagnostic features are not claimed to
be retained serving vectors. Predictive accuracy does not qualify causal action
benefit. Nighttime/cloud-conditioned variants, feasible conservation assumptions,
rebound accounting and full common-feature/serving integration remain S12 work.

The private output directory is
`reports/shared-state-learning/demand-frozen/` in the implementation worktree:

- Dataset: `4f38c51a83dffd6387ac6904b24bb93d635820ab5b0a98824f060ccf8bb0d9e5`
- Experiment: `3210368398c9820a145246ed54b6c851b7a6474bf7e5f6150d8eb875999acf6d`
- Original index bytes: `89bbf7d532d70791116b99db2e7038b3d07e0802014028bc8e4539405b06be76`

The CLI `scripts/run-household-demand-experiment.py` writes immutable private
index/dataset/experiment artifacts. Supply `--state`, `--output`, `--cutoff` and
optionally `--index-snapshot` for replay. Use the existing resource-admission
launcher and supported interpreter, with `PYTHONPATH=openhab/scripts` plus the
Solar_PV analytics source directory. The actual run and replay used 256–768 MiB,
24 tasks and 90 seconds; each completed in approximately six seconds and yielded
identical IDs. No sensor query, database write, service restart, model selection
or equipment action was performed.

### Matching published weather to measured demand

Run `scripts/run-household-demand-weather-evaluation.py` with a frozen shared
energy index, its SHA-256, the corresponding outcomes and shared-state stores,
a cutoff, and a whole-hour UTC issue window. Each row refers to the original
confirmed forecast, score receipt, lead, target interval and AC meter coverage.
The weather point lies in the interval after its start through its end. Cloud
percentage and the native daylight flag describe that point. The summary keeps
the meter epochs, forecast cohorts, leads and publication timing separate.

For the six Denver issue dates November 14–19, 139 of 144 hourly slots had a
confirmed scored origin. All 556 lead windows matched one original weather
point. Of these, 520 had a measured AC score, eight had insufficient meter
coverage and 28 had yet to mature in their indexed assessment. All 137 scored
one-hour forecasts were confirmed after their target window started. All 383
scored six-, twelve- and twenty-four-hour forecasts were confirmed by window
start. Household behavior remains unknown. These are repeated observations from
six issue days. The comparison measures the incumbent's errors and does not
evaluate the benefit of changing household behavior.

The optional `--weather-candidate` comparison fits a multiplier for the selected
load profile from the median observed-to-predicted AC energy ratio. Each cloud
and daylight bin needs positive-baseline observations on both training days.
The comparison uses the same covered intervals for the selected prediction, a
single unconditioned multiplier, and the weather-conditioned multiplier. A full
day of embargo separates training evidence from the test issue day. Late and
immature labels cannot enter training. Test bins with insufficient support have
no candidate prediction.

| Lead | Matched / held out | Matched issue days | Selected MAE (kWh) | Unconditioned MAE (kWh) | Weather-conditioned MAE (kWh) |
|---|---:|---:|---:|---:|---:|
| 6 h | 11 / 41 | 2 | 0.020839 | 0.022201 | 0.022917 |
| 12 h | 26 / 35 | 2 | 0.032325 | 0.035589 | 0.041042 |
| 24 h | 13 / 25 | 1 | 0.027791 | 0.027821 | 0.027828 |

Only one of three forecast cohorts had sufficient issue-day history for a test
fold. The weather candidate had higher mean absolute error than both references
at every evaluated lead. The small held-out sample and incomplete bin coverage
limit generalization. Retain the selected model.

### Original load and PV context

Add `--energy-context` to retrieve the original inverter AC reading and the
selected PV forecast for each target hour. The inverter reading retains its
source identity, meter epoch, evidence digest, observation time, availability
time and expiry. It must agree with the selected preparation and original score.
When the original owner withheld a reading, its reason survives in the report.

PV is the forecast of potential array DC energy in kWh. The target window
uses the same within-step energy allocation as the calendar projection. A
complete forecast of zero is distinguishable from an unavailable or partially
covered hour. Only the measured AC outcome enters the demand score.

Full preparation verification reads retained numerical inputs. For long
windows, run one complete local date per invocation, using the same fixed
index and cutoff throughout. If a date reaches the elapsed-time bound, split
it into contiguous whole-hour windows. Resolve the UTC boundaries separately for each
Denver date, including daylight-saving changes. Preserve every partition's
missing slots, original issue times and report digest. Chronological evaluation
across dates must use the combined original rows so the training and held-out
days can span partitions.

The November 14–19 audit covered all 139 confirmed origins across seven
partitions. All 556 target hours had complete potential PV coverage. Of these,
302 contained supported zero potential. Original inverter readings were usable
at 130 origins. The owner withheld the other nine because the source clocks
were too far apart. The 488 measured targets with a usable issue-time reading
all matched its AC meter epoch. Of those, 359 had confirmation by target-window
start. Independent checks against the exact preparation bytes and PV interval
totals reproduced these counts. The earlier weather candidate scores also
reproduced exactly.

All 139 shared snapshots carried the same nine energy, temperature and
equipment-phase fields. Their operating context contained the bank configuration
and original snapshot identifier. These snapshots supply no resident behavior
label. The full-window audit and the November 17 daily attempt reached the
240-second limit. Two half-day runs completed November 17. The independently
verified partition manifest is `275356f92beeacf9dac16403f2d1b5d73c929c61e694af9baacf6c0ca170c2bc`
in `r75/demand-weather-eval/energy-final-audit.json`.

### Daily demand accuracy and coverage

The November 14–19 Denver days had no complete pre-day forecast in the frozen
hourly shared-state index. Even the furthest-reaching eligible operational
demand product for each date ended 3,585 seconds before the day ended. No
full-day error can be assigned to that indexed operational population.

A separate comparison used the latest originally available candidate before
each local midnight in the frozen 216-entry multiday scorer index. Each of the
six candidate profiles spanned its target day. Each was replayed with its own
retained runtime, model and source clocks. These were prospective candidates.
Selection was restricted to that fixed index and required original availability
while fresh. This measures the candidate as it was recorded, including forecasts
whose serving freshness deadline passed before midnight.

The AC meter missed between 5.798 and 56.009 seconds on each of the six days.
The scorer clipped each original hourly rate to the measured subintervals.
Across the six daily comparisons, the mean absolute error on measured portions
was **0.353512 kWh**, with signed bias **+0.053461 kWh** (prediction minus
measurement). Each day used a different originally selected load model. An
independent calculation split the measured meter intervals at original forecast
boundaries and reproduced each result. Full-day MAE remains unavailable.

Use `scripts/score-household-demand-day.py` with the retained owner path,
marker path and file SHA-256, local-day AC source path and file SHA-256, and
analysis cutoff. The supported interpreter must match the original candidate
runtime. Results retain the original marker and model identities, replay proof,
missing seconds and measured-portion error. The complete day error is emitted
only for full forecast and meter coverage with a matching AC meter epoch.
The frozen population, selection script, daily receipts and independent check
are in `artifacts/shared-state-handoff-20261120.local/r75/demand-day-eval/`.
