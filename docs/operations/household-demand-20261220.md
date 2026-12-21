# Household demand review, December 20, 2026

Keep the original daily profile. The cloud and daylight adjustment produced
mixed errors and **no matched cloudy daytime targets** in the later test
period. H01 remains unqualified. Neither energy savings nor a safe incremental
nighttime conservation budget can be inferred from weather. No recommendation,
actuation, model selection or serving change follows from this review.

## Held-out hourly AC energy

We froze the original index at 04:31:23 UTC December 21. The fixed 168 issue
hours started December 14 at 03:00 UTC. The oldest two had expired, 51 matched
the earlier review by origin and cohort, and two newer issues fell outside
the frame. All 166 retained in-frame originals had successful service timing
evidence. Three lacked sufficient meter coverage at each lead. Another 4, 10
and 22 targets at 6, 12 and 24 hours respectively had yet to mature.
The other 163 first-hour confirmations came after the start of the target.

The offline evaluator in `openhab/scripts/household/demand_weather_candidate.py`
takes verified original reports. Use the successful scoring service completion
as the conservative label availability time in the assessment field. Separate
each forecast cohort, meter epoch and lead. Fit on two Denver issue dates
with a 24-hour embargo. Compare the issued profile, a single median ratio
adjustment and a ratio by native daylight and forecast cloud band. A band
needs observations on both training days. Unknown or unsupported bands
remain in the denominator. Cloud boundaries are 25% and 75%.

Results below cover Denver target dates December 16–19. Each cell gives
mean absolute error / cumulative underprediction, in kWh on the same
measured intervals. Underprediction adds deficits without offsetting them
against excesses. Each lead predicts one hourly interval. Leads overlap.

| Original cohort comparison | Matched / tested | Issued | Single ratio | Weather |
|---|---:|---:|---:|---:|
| 6 h, all matches at night | 9 / 19 | .0260 / .090 | .0266 / .075 | .0273 / .096 |
| 12 h | 11 / 13 | .0808 / .744 | .0814 / .679 | .0796 / .638 |
| 12 h, night subset | 8 matches | .0257 / .061 | .0287 / .031 | .0289 / .030 |
| 24 h | 0 / 1 | — | — | — |

Matched meter coverage exceeded 99.99% at both supported leads. Only three
12-hour matches were daytime. As a sensitivity check, combining profile
versions sharing a policy increased support but changed the mix of dates
and models. These figures cannot qualify an individual model.

| Common policy | Matched / tested | Issued | Single ratio | Weather |
|---|---:|---:|---:|---:|
| 6 h | 31 / 65 | .0745 / 1.878 | .0754 / 1.783 | .0746 / 1.643 |
| 12 h | 36 / 59 | .0534 / 1.527 | .0520 / 1.300 | .0520 / 1.209 |
| 24 h | 25 / 47 | .0643 / 1.219 | .0660 / 1.071 | .0619 / 1.026 |

## First hour after publication

A separate retrospective check used 96 issues from December 16 08:00 UTC
through December 20 08:00 UTC exclusive. We required confirmation by minute
five and replayed original inverter intervals for the remaining 55 minutes.
Three issues lacked instantaneous load and two were unscored. The 91 pairs
shared one meter and epoch. Measured exposure covered 300,283.135 seconds
and 22.330 kWh. Missing exposure totalled 16.865 seconds. Using the meter
bounds of 0–20 kW for gaps puts full-window mean absolute energy error
between .0527 and .0538 kWh for the issued forecast and .0866 and .0877 kWh
for holding the original instantaneous load constant.

| Issue grouping | Pairs | Absolute error in W, issued / constant | Cumulative underprediction in kWh, issued / constant |
|---|---:|---:|---:|
| All | 91 | 57.9 / 95.0 | 3.957 / 3.185 |
| Denver 00–06 | 20 | 27.4 / 41.2 | .186 / .356 |
| Denver 06–12 | 24 | 74.6 / 129.9 | 1.397 / 1.362 |
| Denver 12–18 | 23 | 102.0 / 103.7 | 1.992 / .836 |
| Denver 18–24 | 24 | 24.6 / 96.4 | .382 / .632 |
| Day | 35 | 108.9 / 138.5 | 3.306 / 2.005 |
| Night | 52 | 26.7 / 68.9 | .622 / 1.128 |
| Unknown daylight | 4 | 17.9 / 53.5 | .029 / .053 |
| Cloud below 25% | 67 | 49.2 / 101.9 | 2.369 / 2.404 |
| Cloud 25% to below 75% | 24 | 82.2 / 75.6 | 1.588 / .781 |

Power error divides the sum of absolute interval energy errors by measured
hours. The issued profile was closer in 67 pairs. Its greater afternoon
underprediction merits further observation. Time, daylight and cloud groupings
overlap. Each weather marker describes an original forecast point within
the target window. No observation establishes household intent.

## Reproduction and compute

The private HOME packet `artifacts/demand-later-20261220` retains the scope,
frozen index, verified pages, method hashes, interval replay, independent
accounting checks and results. Keep meter evidence private. The Python
profile of the two comparisons including audit calculations took 0.185 s
on HOME after collection. Timestamp parsing and grouping accounted for
much of that work. Retain CPU execution under the existing launcher.
This measurement excludes receipt collection, model serving and thermal
training. No GPU benchmark was run.
