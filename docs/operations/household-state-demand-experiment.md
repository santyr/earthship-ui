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
