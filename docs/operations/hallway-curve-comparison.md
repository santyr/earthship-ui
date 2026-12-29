# Comparing observed hallway curves

This offline experiment uses hourly response equations for room air and the north wall mass proxy. It has no action inputs and cannot compare equipment scenarios. It is separate from deployment, advice and control gates.

Use an admitted fitting process with a deadline, the existing fitting opt-in and a resource guard. Supply five-minute UTC buckets with original observations from a consistent hardware epoch. The table values are hallway °F, mass °F, outdoor °F, horizontal radiation W/m² and native daylight flag. Reject invalid buckets upstream. The response requires observed initial and target temperatures and at least ten outdoor and radiation values per hour. Five-minute daylight fractions integrate the duration of daylight over the path. Steps are elapsed hours across daylight saving changes.

For the angle comparison, run the same fit and forecast with the same input clocks and replace the radiation predictor in both paths with window_weighted_irradiance. Use the retained front glass orientation and native azimuth and elevation at each step. Compare with a separate elevation-only fit that fixes the relative azimuth to zero. Refit coefficients for each transform. The weighted feature assumes no front overhang and measures alignment. Diffuse sunlight, penetration depth and transmitted heat remain unmeasured.

Compare chronologically later observations twice. Measured future weather isolates response error. Only forecasts available at the original issue can test end-to-end forecast error. Report the count of independent days separately because hourly origins and forecast windows overlap. Hold parameter estimation and station corrections to prior data. Require a new model identifier, authentic inputs and replay checks before any production use. Keep shade recommendations independent of this observational fit.

## Native profile

The six-hour learner recognizes EARTHSHIP_NATIVE_THERMAL_PROFILE=observed-hallway-v1. The default remains irradiance-v4 for compatibility. Source installation and selection must use the paired controller and writer deployment. A fit or an isolated verification receipt alone does not select a release.

The candidate uses horizontal radiation after the December angle comparison. Its hourly trajectory is the same numerical function used for fitting. Partial-hour trace values integrate the contribution of available five-minute inputs against that hour's starting state. The native geometry packet masks nighttime radiation. The weather and model must share the original five-minute issue grid.

Each fit walks back from the latest validated native snapshot toward eight weeks of contiguous compatible data. It accepts at least six weeks and 28 distinct measured dates, bounded to ten source windows and 70 days. Overlapping buckets use the earlier capture. Retain the original training snapshots and their geometry for complete replay. The manifest also stores the bounded normalized grid so serving can verify the dataset bytes without parsing every earlier archive on each issue.

The thermal producer retains the original operator journal for provenance. Its passive heat and cooldown checks still apply. The hourly model receives only weather and native daylight after initializing room and mass temperatures. Position comparisons must remain unavailable for this model. Earlier source revisions retain their original serving and score paths.

Keep the previous model, source pair, private configuration, receipts and release references available through activation. Rollback needs the previous paired selection and its original admission evidence. Recheck active service paths, current source clocks, both thermal product identities and the openHAB projection after any change.

## December 20 operational check

Compare only mature targets with a common recorded outcome. Use the
original thermal outcome index and the selected scorer’s verified score
reader. Pair the issued conditional hallway forecast with persistence and
the stored recent-cycle estimate at that same issue. The latter adds the
median of seven qualified earlier changes at the same local clocks to the
current temperature, looking back up to 31 days.

At 02:02 UTC on December 21 the rolling index contained 167 hourly issues
across 30 cohorts and 27 fitted artifacts. All 625 mature targets had
complete comparisons. The other 43 targets had yet to mature. Errors below
are mean absolute errors in °F. Each horizon has its own denominator.

| Horizon | Pairs | Issued | Persistence | Recent cycles |
| --- | ---: | ---: | ---: | ---: |
| 1 h | 166 | 0.473 | 1.851 | 0.221 |
| 6 h | 161 | 0.996 | 8.950 | 0.617 |
| 12 h | 155 | 0.911 | 11.906 | 0.842 |
| 24 h | 143 | 1.106 | 1.016 | 1.064 |

At six hours the largest overprediction rose from 3.41 °F to 3.60 °F
with recent cycles. At 24 hours persistence had the lowest mean error.
Overlapping winter observations give limited independent evidence. The
newly selected evening fit had no outcomes in this sample. The learning
evaluator reproduced the paired scores and retained the issued baseline
at all horizons. No prospective selection policy was registered for this
comparison.

A separate check of the December 20 morning issue found the forecast
peak 1.83 °F high. Five of the previous six morning issues had undershot
the measured hourly peak. Across 109 matched daytime endpoints on
December 20 the selected thermal forcing averaged 129 W/m² above the
station radiation proxy and 2.61 °F below outdoor observations. Compare
the radiation scales and preceding exposure on multiple independent
dates before attributing the indoor error. Do not use later observations
as forecast inputs or apply a fixed peak correction from this sample.

These checks changed no model, thresholds or deployment. The aggregate
results cover the issuing service across fits. Keep per-model displays
tied to the selected artifact and its own score receipt.

## December 20–23 morning highs

The 06:00:15 MST hallway forecasts overestimated all three comparable
daytime highs. The original forecast and measured temperature have
different time grids. Each forecast peak uses nine hourly endpoints
from 08:00:15 through 16:00:15. Each measured peak uses all 109
five-minute openHAB readings from 08:00 through 17:00 inclusive.
These are differences between peaks, not errors at identical timestamps.

| December | Forecast high °F | Measured high °F | Difference °F |
| --- | ---: | ---: | ---: |
| 20 | 85.31 | 83.48 | +1.83 |
| 21 | 84.35 | Excluded | Stream changed |
| 22 | 70.31 | 62.24 | +8.07 |
| 23 | 79.88 | 74.48 | +5.40 |

Each original issue was confirmed before expiry. Readings came from
the immutable input snapshot of the December 23 evening fit. The hallway
sensor identity stayed constant. On December 21 the receiver stream
changed between the 11:25 and 11:30 readings. The other days matched
their respective issue's hardware and stream throughout the grid.

December 22 reached its measured window high at 08:00, whereas the
forecast peaked at 15:00:15. December 23 peaked at 12:05, almost two
hours before the forecast peak. Review solar and outdoor forcing before
changing the response model. Earlier December highs often had errors
in the opposite direction. Avoid a fixed offset based on these days.
The model selected on December 23 at 18:56 MST had no role in these
morning issues and remains provisional.

### December 20, 22 and 23 weather substitutions

Each confirmed morning forecast reproduced all ten original hourly
air and mass values exactly through 16:00:15 MST. The table uses the
same high windows as above. Each substitution keeps the issued model,
initial state, solar geometry and other inputs fixed. All highs are °F.

| December | Issued | Observed outdoor only | Station sunlight only | Both | Measured |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20 | 85.31 | 85.40 | 78.42 | 78.51 | 83.48 |
| 22 | 70.31 | 70.24 | 64.75 | 64.69 | 62.24 |
| 23 | 79.88 | 80.01 | 64.07 | 64.23 | 74.48 |

For each issue, pair the 120 forecast steps ending at 06:05:15 through
16:00:15 with the corresponding five-minute grid labels 15 seconds
earlier. Outdoor readings matched the issued hardware and stream.
Every daylight input matched the median of readings in its openHAB
AmbientWeatherWS2902A_SolarRadiation bucket (W/m²). The model sets
nighttime radiation to zero. Bucket labels mark the start of a five-minute
interval, so these retrospective inputs include later observations.

Outdoor temperature alone changed each peak by less than 0.14°F.
Both substitutions reduced the December 22 overestimate from 8.07°F
to 2.45°F. On December 23 they turned a 5.40°F overestimate into a
10.25°F underestimate. Check station exposure, timing and how outdoor
irradiance relates to indoor heating before adjusting solar gain.
These three days cannot establish a general correction or isolate
sensor bias. No training, model selection or policy changed.

### Independent PV input check

Compare station bucket medians with measured PV input power over
09:00–14:00 MST (end exclusive). The values below give equal weight
to each coverage-qualified five-minute interval. The phase labels
use retrospective openHAB controller event brackets. Intervals crossing
an event boundary are separated from single-phase measurements.

| December | Phase | Bins | Mean station W/m² | Mean PV input W | Pearson r |
| --- | --- | ---: | ---: | ---: | ---: |
| 22 | Unknown throughout | 60 | 28.00 | 52.65 | 0.316 |
| 23 | All | 60 | 96.39 | 2319.39 | 0.867 |
| 23 | Bulk | 40 | 108.05 | 2843.88 | 0.806 |
| 23 | Absorption | 13 | 83.44 | 1576.75 | 0.930 |

The December 23 total includes two transition and five unknown bins.
The station tracked variation in PV input even during absorption.
December 22 had minimal generation and no matching controller brackets
in this extract. Neither day establishes the station's absolute accuracy.
Array orientation, curtailment and indoor solar exposure can differ.
Avoid converting PV watts to station irradiance using these correlations.

To repeat, use the analytics environment with scripts, openhab/scripts
and Solar_PV/analytics/src on PYTHONPATH. Call
`review_station_pv.compare(lines, daylight, events, through)` separately
for each contiguous session. Supply verified PV exclusion audit JSON
lines, observed daylight medians indexed by aware UTC bucket start,
ordered (UTC datetime, native charger code) events and the ISO observation
cutoff. Verify source identity and coverage before calling. The comparison
includes excluded bins for diagnosis only and never selects training rows.

## December 24 partial coverage

The 06:00:15 MST forecast peaked at 79.63 °F. The highest retained
reading was 80.24 °F at 14:15. The forecast therefore fell at least
0.61 °F short of the daytime grid high. The 10:45 observation was
missing during a nine-minute gap between indoor receipts. With 108 of
109 points available, the exact peak error remains unknown. The three
complete days above still give a mean absolute error of 5.10 °F.

Use `scripts/review_hallway_high.compare(record)` offline after verifying
the confirmed original issue and the immutable hallway input snapshot.
Pass offset-aware ISO timestamps for `issue`, `confirmed`, hourly
`points` (end and value in °F) and five-minute `measurements`
(timestamp and °F pairs). Include readings only where receipt time is
at or before the grid time and validity extends beyond it. Set
`sensor_matches` and `epoch_matches` from the hardware and stream
identities of the issue and all readings. A mismatch excludes the day.

Only aggregate `error_f`. When coverage is partial, the retained maximum
is a lower bound on the complete grid maximum. Subtracting it from the
forecast gives `error_upper_bound_f`. A positive bound leaves the error
direction uncertain. No reading means no bound.

## Weather sample timing

The training window starts at the origin and includes minute 55.
The forecast consumes twelve five-minute steps ending at minutes 5
through 60. Both paths call the same hourly response function. They
sample different endpoints, which matters when sunlight changes quickly.

Use `scripts/hallway_forcing_alignment.py` offline on a verified UTC native
history grid. Supply fixed coefficients fitted before the evaluation
period. Compare the two windows on identical observed initial conditions
and the same measured hallway endpoint. Require weather at all thirteen
instants to keep coverage identical. Report missing support separately.

The shifted window deliberately uses a later measurement. It measures
sensitivity to sampling time and cannot be used as an as-issued input.
A change to production would require a separately identified fit and
comparison against subsequent forecasts with original weather and clocks.

In the December 20–28 UTC replay, the direct-wall coefficients frozen
on December 14 were used for both variants. All 216 hours had training
support. The stricter paired comparison retained 205 and excluded eleven
with incomplete forcing. The mean absolute change to the one-hour
hallway prediction was 0.0313°F and the maximum was 0.2805°F. Measured
one-hour MAE was 1.0151°F with start samples and 1.0047°F with end samples.
These results do not quantify accumulated error over a day.
