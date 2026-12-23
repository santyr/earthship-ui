# HOME multiday battery assessment, December 23, 2026

**Retain the current operational horizon.** The December 23 08:00:15 MST
target measured 52% charge. Candidate forecasts made 24, 48 and 72 hours
earlier predicted 68.84%, 73.08% and 75.54%. Holding the original charge
constant predicted 80%, 83% and 84%. All three forecasts overestimated
available charge by more than 16 percentage points. This is one target
observed at three leads. The cause remains undetermined.

## Matched evidence

The 22:07:03 UTC schedule contained 409 active and 448 archived forecasts.
All 772 origins from the [earlier assessment](multiday-outcomes-20261220.md)
were retained. Previously scored charge measurements, predictions, load
errors and covered seconds agreed where present. The offline review checked
the original receipt selection, recomputed errors and parsed the endpoint
packets against their original source epochs. It excluded unmatched sources.

Errors are percentage points of charge. Positive bias means overprediction.
Hold uses the initial charge at the same issue. Samples overlap across dates,
leads and model versions.

| Lead | Scored | Candidate MAE | Hold MAE | Bias | Candidate P90 | Hold P90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 h | 741 | 2.6596 | 2.8826 | +2.3962 | 5.1357 | 12 |
| 48 h | 644 | 2.4840 | 2.7593 | +2.4510 | 4.2300 | 8 |
| 72 h | 557 | 2.0745 | 2.2118 | +2.0024 | 3.5885 | 4 |

The following subset uses target times after December 20 18:09:37.984392
UTC through the schedule snapshot. It includes forecasts issued before
the earlier assessment. Counts refer to targets with a retained forecast.

| Lead | Targets | Charge pairs | Candidate MAE | Hold MAE | Scored AC hours |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 h | 57 | 56 | 7.824 | 12.946 | 56 |
| 48 h | 45 | 44 | 11.210 | 16.591 | 44 |
| 72 h | 46 | 45 | 5.621 | 6.511 | 44 |

One target per lead lacked a mature score at the last assessment. One
additional 72-hour AC observation lacked coverage. Leave missing values
unscored. Across the full 72-hour sample, 233 mature targets were excluded
by charge source epoch and one remained unscored. Only 12 of 16 spaced
72-hour origins had eligible measurements. The candidate had higher
absolute error than hold on nine of those 12.

The 72-hour minimum measured endpoint was 52%. Neither owner reserve
threshold was reached in those endpoints. No candidate trajectory crossed
its recorded cutoff. The data cannot establish performance near reserve,
cutoff or unmet demand. Diagnose the December 23 miss against the original
solar, load and charge trajectories before selecting any correction.
No thermal horizon, equipment setting or operational forecast was changed.
