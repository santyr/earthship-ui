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

## Follow-up on the 52% endpoint

The 24-hour candidate started at 80%. By 17:00:15 MST December 22 the
battery was at 69% while the forecast had risen to 82.60%. The gap was
already 13.60 percentage points out of the eventual 16.84. The remaining
15 hours include the next morning. They added 3.23 points of error.

The table compares **only the final 24 hours** of each retained prediction,
from 08:00:15 MST December 22 to the same time December 23. The longer
forecasts already had a different predicted starting state for this window.
All energy values are kWh.

| Source | Controller DC or modeled captured PV | Inverter AC output or modeled demand |
| --- | ---: | ---: |
| Measured | 0.383 | 4.891 |
| 24-hour candidate | 3.831 | 5.598 |
| 48-hour candidate | 3.777 | 5.599 |
| 72-hour candidate | 4.107 | 5.586 |

The largest measured discrepancy was solar capture. In the first nine
hours alone the 24-hour candidate modeled 3.601 kWh against 0.270 kWh
of recorded controller output. It also modeled 2.846 kWh of AC demand
against 2.062 kWh at the inverter. Excess inverter output does not explain
the missed daylight recharge.

The review aligned 24 hourly intervals across frozen original trajectories
and scored OpenHAB measurements. Overlapping observations agreed within
the same charge, AC and bank epochs. The separate read-only OpenHAB
Power_Evidence_JSON reconstruction used the existing controller-output
policy with one observed stream epoch. Missing coverage totaled 6.222
seconds for DC and 4.958 seconds for AC. The modeled AC comparison uses
covered seconds. Modeled PV spans the full window. Missing measurements
were left unknown.

Controller output cannot establish available sunlight, and inverter AC
output omits DC loads. These measurements do not isolate weather error,
panel conditions, controller limits, conversion losses or charge estimation.
Check original irradiance inputs and station observations before adjusting
calibration. This single case does not change forecast selection.

## December 22 daylight check

All three retained WeatherNext profiles forecast extensive cloud cover.
Their hourly radiation means exceeded the station light proxy during the
same daylight hours. The forecast had already identified the overcast sky.
Cloud fraction alone does not describe how much light passes through.

The comparison covers 08:00–17:00 MST, with nine hourly periods ending at
09:00 through 17:00. These boundaries precede the battery intervals by
15 seconds. Each archived provider radiation value matched the corresponding
weather detail value. The table identifies each issue by its lead to the
December 23 battery endpoint. The weighted column weights each hourly
mean by the observed duration within that hour.

| Lead | Mean cloud cover | Mean radiation W/m² | Weighted W/m² |
| --- | ---: | ---: | ---: |
| 24 h | 99.65% | 114.19 | 116.84 |
| 48 h | 99.71% | 104.06 | 106.46 |
| 72 h | 99.67% | 111.57 | 114.52 |

OpenHAB JDBC history for WeatherStation_SolarProxyV2 gave a time-weighted
estimate of **21.33 W/m²** over 87.81% of those nine hours. The station
uses lux divided by 126.7. Integrate linearly between adjacent readings
at most 60 seconds apart, clipping at hour boundaries. A 45-second limit
gave 21.63 W/m² over 74.31% coverage. A 90-second limit gave 21.07 W/m²
over 95.69%. Gaps remain unknown. The next hour lacked samples.

The low station estimate agrees directionally with low controller output.
This comparison cannot distinguish grid-to-site weather differences from
station exposure, sensor obstruction or panel conditions. It checks the
archived weather inputs and does not isolate the PV conversion model.
Keep the existing forecast selection. Compare additional independent
overcast days and reserve a chronological evaluation period before
considering a correction. Avoid applying a fixed scale from this event.

## Earlier morning forecasts

The discrepancy also appeared on days with little predicted cloud.
**All 40 earlier morning forecasts exceeded the local light proxy** over
the observed intervals. The median daily difference was +122.83 W/m².
A cloud-only correction would leave most of the discrepancy unexplained.

The frozen schedule contained 40 forecasts issued at 08:00:15 MST from
November 2 through December 21. Exclude December 22 because it prompted
the comparison. Use the hourly weather detail from each retained receipt,
with the same 08:00–17:00 station intervals and duration weights as above.
Require at least 80% coverage of the nine hours. All 40 passed at each
gap limit. A separate implementation reproduced the 60-second integrals.

| Forecast mean cloud | Days | Median forecast minus proxy at 45 s | At 60 s | At 90 s |
| --- | ---: | ---: | ---: | ---: |
| At least 90% | 3 | 110.24 | 108.14 | 107.31 |
| Below 90% | 37 | 131.16 | 130.22 | 129.23 |

Differences are W/m². At 60 seconds the three high-cloud differences
were +18.29 on November 2, +108.14 on December 2 and +111.41 on December 6.
For the other days the median increased from +113.38 in November (22 days)
to +146.00 in December (15 days). This is a descriptive seasonal sample.
Hours within a day share weather and adjacent days may share conditions.

The station conversion and local exposure could contribute a systematic
offset. These data alone cannot identify absolute forecast bias. Check
whether the station improves out-of-sample predictions of measured PV
output after accounting for solar geometry and charge acceptance. Never
use the future station observations from this comparison as issue-time
features. No calibration coefficient was selected.

## Does pre-issue station light improve the PV estimate?

A retrospective comparison favored scaling the original PV estimate alone.
**Keep the current model.** The scale depends heavily on three training
days, and no eligible interval started at or after 14:00 MST.

This separate comparison uses the previously verified 121 native five-minute
intervals starting at or after 09:00 MST in the daily PV archive. It uses
each original forecast issued before its target hour. The target is observed
input power in intervals that passed the existing eligibility rules.
These intervals exclude much of the charging day. They cannot establish
whole-day energy, controller output during curtailment or battery accuracy.

Fit through the origin on 12 intervals across November 17, 19 and 20.
Evaluate on 109 intervals across December 2, 3, 4, 6 and 12. Both fitted
models use ordinary least squares with equal interval weights and a zero
floor on predictions. The second adds the last recorded station light
proxy strictly before issue within 60 seconds. All issues had a reading.
The persistence timestamp does not verify availability in the issuing
process. No future station measurements entered the predictors.

| Mean absolute error in watts | Native | Scaled native | Native plus light |
| --- | ---: | ---: | ---: |
| Equal interval weights | 733.8 | 279.1 | 685.6 |
| Equal date weights | 766.3 | 278.7 | 845.7 |

Scaling alone had the lowest error on every evaluation date. Its fitted
factor was 0.551. Dropping one training date at a time gave factors
from 0.503 to 0.701 and pooled errors from 263.0 to 378.3 W. The
two-predictor fit assigned a negative coefficient to native power.
With only three training issues, the relationship is too unstable for
operational use. Earlier reviews had already examined these dates.
Independent future evidence across more hours and charge states is needed.

## Follow-up on excluded PV measurements

Replay of the December 22 and 23 original daily PV score receipts covered
all 120 five-minute intervals from 09:00 to 14:00 MST on the two dates.
The meter, model and scoring policy matched the earlier sample. Each
forecast was published before or at the start of its target hour. The
measurements are controller **input** power, distinct from the earlier
controller output comparison.

On December 22 the forecast potential averaged 511 W and input averaged
53 W, weighted by coverage. All 60 intervals lacked net battery charging.
Of those, 54 also fell below 100 W input. Dropping the input threshold
alone would recover zero training labels. The forecast discrepancy is
still visible in the full measurement window.

On December 23 the respective means were 3,379 W and 2,319 W. Nine intervals
qualified, 23 failed only the output limit, 15 failed only the charge
percentage check and 13 failed multiple checks. The nine eligible intervals
share one 08:55:15 issue. With equal interval weighting their native MAE
was 1,317 W and the unchanged November scale gave 196 W. This adds one
issue, with no evidence for the unobserved generation potential of the
excluded intervals. No fitting or runtime policy changed.

### Reproducing the exclusion counts

Run the offline reducer on verified private audit rows for each date.

    python3 -IB scripts/review_pv_exclusions.py < date.jsonl

Supply complete UTC hours with one JSON object per five-minute interval.
Use original start and issue timestamps in `start` and `issue`, covered
input seconds in `seconds`, potential watts in `forecast` and observed
positive input watts in `input_w`. Supply the independently evaluated
boolean flags `high_soc`, `low_input`, `output_limit` and `no_net_charge`
inside `gates`. A true value identifies a failed check. Verify original
receipts, alignment, SoC and power coverage and agreement with scorer
eligibility before reducing. The reducer counts overlapping flags supplied
by that audit. It cannot independently establish charging phase or qualify
training labels. Keep raw records private.

## Comparing identical target times

The lower overall 72-hour error in the first table reverses when all
three leads are evaluated against identical measurements. Keep the
operational horizon unchanged.

The 1,942 scored charge pairs cover 981 unique UTC target times. For
each scored endpoint, add the elapsed lead to the original UTC issue
time. Reject duplicate lead and target keys or disagreement in measured
charge. Keep targets with all three leads. This leaves 301 targets
across 30 Denver dates. Each row below uses the same 301 observations.
Hold uses the initial charge from each respective forecast.

| Lead | Candidate MAE | Hold MAE | Bias | Lower error than hold | Tied with hold |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 h | 2.0564 | 1.6744 | +2.0474 | 49 | 27 |
| 48 h | 2.3463 | 2.8106 | +2.3400 | 66 | 23 |
| 72 h | 2.3976 | 2.2625 | +2.3780 | 48 | 29 |

Only 26 of the 301 targets had lower absolute error at 72 hours than
at 24 hours. For the 18 common targets in the recent window defined
above, MAE rose from 9.27 to 11.15 to 11.82 points. Hold exceeded 15
points at each lead in that subset. The forecasts helped during those
recent changes while still overstating available charge.

The comparison uses the December 23 snapshot above. A separate SQLite
grouping using the recorded signed errors reproduced counts, MAE, bias,
hold errors, wins and ties computed from the original charge values.
Overlapping targets and incomplete coverage limit generalization.
No matched target had one identical outcome cohort ID across all three
leads. Cohort IDs include forecast runtime, load model, bank and source
epochs, scenario and model rule. These results describe the forecasts
as issued. They cannot isolate the effect of lead time for a fixed
model or validate advice at low reserves.

## Could earlier errors have informed these forecasts?

For each lead, the offline review now counts scored issues by whether an
earlier endpoint from the same recorded outcome cohort had matured and
been assessed strictly before the issue. Same-time assessments do not
count. The check uses the retained assessment timestamp. It cannot prove
when an earlier version was available to a live learner.

| Lead | First scored issue per cohort | Earlier issue, target still pending | Earlier target, assessment pending | Prior assessment |
| --- | ---: | ---: | ---: | ---: |
| 24 h | 81 | 660 | 0 | 0 |
| 48 h | 69 | 575 | 0 | 0 |
| 72 h | 59 | 498 | 0 | 0 |

A separate timestamp check included unscored origins with known cohort
IDs. For each scored issue, the earliest recorded origin in that cohort
was at most 22 hours earlier. Two origins lacked cohort IDs. Even instant
assessment at maturity would leave no previous full day of errors within
the known cohorts. Faster scoring alone cannot address this limitation.

An experiment using older model versions would need to justify transfer
across versions and preserve measurement and bank epochs. Keep the
current calibration unchanged. This finding applies to the multiday
outcome panel only. It does not rule out training on openHAB history.

To reproduce the timing counts from the retained verified December 23
batch, set AUDIT to its directory. The exporter requested rows 0 through
4095 and returned all 857 scheduled origins. The explicit slice option
permits a requested stop beyond the population while still requiring
every row. The default continues to require exact partition bounds.

    python3 -IB scripts/review_multiday_scores.py --requested-slice \
      --at 2026-12-23T22:07:03.064591+00:00 \
      --schedule-sha256 a2f332d7404c25dbdc0e87e020a81cc8c1b0b05dc7586db94e4d7b66a11b5e38 \
      --part "$AUDIT/sample.json" d9cd6d445af800c71e6e393301c8c1c54682e6ac45c37169ecea42bbb5c2ec8f

## Transferring errors across versions

**Keep the issued forecasts unchanged.** A retrospective adjustment
reduced average error on some longer forecasts but introduced large
24-hour errors. This experiment adjusted endpoint values only. It did
not simulate battery flow or establish a forecast that conserves energy.

The review verified 90 cohort records against retained report digests.
It kept the bank epoch, nominal capacity, charge and AC measurement
epochs, population, scenario, model rule and cutoff fixed. Missing cutoff
values excluded 347, 294 and 229 scored endpoints at 24, 48 and 72 hours
respectively. Of those, 206, 177 and 146 also lacked AC source epochs.
Ignoring forecast runtime alone yielded no eligible pairs.
Ignoring load model alone yielded 11 per lead.

Allowing both versions to vary gave the following matched comparisons.
Each issue used only same-lead errors assessed strictly before its origin.
Group signed errors by target date in Denver, take the median per date,
then subtract the median of those medians from the issued endpoint and
limit the estimate to 0–100%. Each lead has a different eligible subset.

| Lead | Pairs | Target dates | Issued MAE | Adjusted MAE | Issued P90 | Adjusted P90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 h | 306 | 18 | 2.71 | 3.53 | 4.42 | 14.98 |
| 48 h | 284 | 17 | 3.20 | 2.43 | 4.86 | 3.06 |
| 72 h | 262 | 16 | 2.27 | 1.58 | 3.31 | 2.01 |

The adjusted 24-hour estimate undershot by more than ten points on
19 issues. All were issued December 4–5 Denver time with just one or two
prior target dates. At 13:00:15 MST on December 5 an accurate forecast
became an underestimate by 19.98 points. At 48 and 72 hours, the largest
adjusted overestimates still exceeded 26 points. These overlapping,
retrospectively selected observations cannot qualify a live correction.
Check independent weather periods and sparse-history behavior before
considering a new forecast model.

## Replaying the December 23 morning miss

At 08:00:15 MST the battery reported 52% charge. The previous morning's
forecast started at 80% and predicted 68.84%. The largest input discrepancy
was solar. The forecast modeled 3.831 kWh of captured PV over the day.
The controller recorded 0.383 kWh of output during covered time.

The replay used the original nominal storage kernel, 20.48 kWh bank
and initial charge. It used one interval per elapsed hour and the
modeled captured PV as the baseline solar input. No interval reached
the upper or lower storage bound. The baseline reproduced the issued
trajectory within 0.05 charge points at every hourly endpoint.

| Hourly replay inputs | Ending charge | Error in points |
| --- | ---: | ---: |
| Original modeled capture and AC demand | 68.88% | +16.88 |
| Observed controller output and modeled demand | 51.68% | −0.32 |
| Modeled capture and observed AC demand | 72.35% | +20.35 |
| Observed controller output and AC demand | 55.50% | +3.50 |

Lower observed demand partly offset the solar miss. The close result
when only solar changed reflects that offset. The substitutions use
future observations and cannot serve as operational predictions.

### Independent battery power check

The existing openHAB power reader supplied controller and battery
evidence for the same 24 elapsed hours. Reacquired hourly controller
totals matched the first extraction within numerical tolerance.
Each hour had over 99% coverage. The day lacked 4.96 seconds of AC,
6.22 seconds of controller and 5.86 seconds of battery data. The replay
scaled each metered total by 3600 divided by covered seconds, assuming
the same mean power over the missing seconds.

The battery supplied 5.231 kWh net DC. At the model's assumed 95%
inverter efficiency and zero DC overhead, 4.892 kWh AC less the
contribution from 0.383 kWh controller DC implies 4.766 kWh net DC
draw. Measured draw exceeded that estimate in every hour. The difference
was 0.465 kWh, averaging 19.36 W with an hourly median of 20.32 W.

This compares power at the battery terminals. It does not identify
usable capacity, charging losses inside the battery, inverter idle
consumption or a fixed correction to reported charge. Check additional
days across load levels and operating modes before changing assumptions.

### Four-day meter comparison

From December 19 through December 23 at 08:00:15 MST, 319 archived
AC score records yielded 94 distinct matched hours. Repeated records
agreed on the energy and coverage. Two of the 96 hours had no scored
AC outcome. The matched records shared the same power, AC, charge
and bank epochs and bank capacity. Each meter covered over 99% of
each included hour. The final day repeats the period examined above.

The difference below is net DC battery discharge plus controller output
minus AC output divided by 0.95. Positive values mean the measured
battery supplied more power or received less charge than implied.
Normalize each energy total by its own covered seconds.

| Conditions | Hours | Positive difference | Mean W | Median W |
| --- | ---: | ---: | ---: | ---: |
| All matched hours | 94 | 92 | 22.04 | 21.38 |
| Zero controller output | 53 | 53 | 23.45 | 23.02 |
| Net charging | 15 | 15 | 35.49 | 20.00 |
| Net discharging | 79 | 77 | 19.48 | 21.39 |

These groups overlap. Each of the four daily medians fell between
20.31 and 21.99 W. The lowest quarter by AC load averaged 147 W of
load and had a median difference of 26.29 W. The highest quarter
averaged 407 W with a median difference of 14.11 W.

A retrospective check used the median difference from all earlier
days to estimate the next day's difference. On 71 hours across days
two through four, mean absolute power error fell from 22.07 to 6.98 W.
Repeating the procedure using only zero-output hours for estimation
and evaluation reduced that error from 23.09 to 2.84 W on 40 hours.

The test was designed after inspecting the four days. It uses meter
event order and does not reconstruct when the records were available.
The estimates concern terminal power balance only. Applying a fixed
offset to charge forecasts could double count losses in the storage
model. Test independent dates, load dependence and end-to-end charge
errors before selecting an adjustment.

### Earlier forecast replay with a measured DC adjustment

The four-day hourly median was 21.383275373198686 W. Test this as a
constant extra DC demand in every modeled hour, including daytime.
Use the original storage kernel and pass the additional DC watts times
the original inverter efficiency as an equivalent input to that kernel.
Keep the original AC forecast, PV intervals, bank, initial charge and
efficiencies intact. This differs from the December 20 overnight-only
experiment.

All 316 earlier candidate storage trajectories reproduced exactly before
the substitution. They share the AC, charge and bank epochs and capacity
of the meter comparison. Only targets strictly before December 19 at
15:00:15 UTC enter the table. The estimate comes from later dates, so
this is a retrospective sensitivity test. It cannot establish performance
on future issues.

| Lead | Pairs | Issued MAE | Adjusted MAE | Issued P90 | Adjusted P90 | Better / tied / worse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 h | 316 | 0.624 | 0.606 | 1.094 | 1.000 | 158 / 63 / 95 |
| 6 h | 316 | 1.566 | 1.301 | 2.433 | 2.033 | 200 / 66 / 50 |
| 12 h | 313 | 2.256 | 1.635 | 3.480 | 2.534 | 243 / 61 / 9 |
| 24 h | 302 | 3.038 | 2.298 | 4.513 | 3.431 | 230 / 65 / 7 |
| 48 h | 279 | 2.036 | 1.343 | 3.484 | 1.981 | 212 / 63 / 4 |
| 72 h | 257 | 1.824 | 1.174 | 3.458 | 2.051 | 192 / 60 / 5 |

Errors are charge percentage points. Choosing each next start strictly
after the preceding target left 14 disjoint 24-hour windows. Ten improved
and four tied. Mean absolute error fell from 2.642 to 2.098. Only seven
disjoint 48-hour and five disjoint 72-hour windows remained. At 48 hours
the worst miss stayed at 31 points. Both runs predicted 100% against 69%
on December 3 at 11:00:15 MST. On the 242 issues whose retained assessment
also preceded the meter window, six-hour P90 worsened from 3.300 to 3.575.

Keep the adjustment offline. Measurement conditions and equipment
behavior can change. These results include no measured endpoint below
62%, and recharge to full can erase earlier differences. They cannot
qualify a reserve recommendation or the physical source of the loss.

## Fixed forward check for the DC adjustment

Freeze the comparison before the first eligible issue. Use only receipts
and outcomes already retained by the household multiday archive. This is
an offline secondary analysis. It changes no timer, deployed scorer,
morning comparison, household recommendation or equipment setting.

* Take the 30 exact Denver starts at 08:00:15 from December 24, 2026
  through January 22, 2027 inclusive. The issue clock is 15:00:15 UTC.
  The last 72-hour endpoint falls on January 25. Do not substitute
  adjacent issues, extend the sample or tune the estimate on this window.
* Use the original marker, archive page, report and receipt checks from
  the schedule reader. Require a fresh conditional candidate, original
  prospective availability before each target and a verified score
  against its source epoch. Keep the four-day measurement panel's bank,
  AC and charge source epochs and 20.48 kWh capacity. Account separately
  for missing starts, pending outcomes, unavailable measurements and
  changed epochs. Stop on conflicting originals or duplicate starts.
* Use the signed version of scripts/review_dc_forecast.py at introduction.
  Call select on the verified issue records to preserve missing slots.
  Call replay on the original receipt without passing measured outcomes.
  Require exact reproduction of the issued storage path. Add the fixed
  21.383275373198686 DC watts through the existing kernel for all 72
  elapsed hours. Keep the original thermal, PV and load inputs.
* Evaluate 24-hour absolute charge error first. Also report 1, 6, 12, 48
  and 72 hours separately. Pair only measured endpoints from the same
  issue. Compare issued, adjusted and initial-charge hold estimates with
  the existing sensitivity reducer. Report sample counts, signed bias,
  MAE, nearest-rank absolute P90, improvements, ties, regressions and
  largest overestimate. Keep per-issue records, including low-charge
  exclusions, and distinguish overlapping leads from independent evidence.
* A lower mean alone is insufficient. Flag any deterioration in primary
  MAE, P90 or maximum overprediction. Report secondary regressions even
  when the primary improves. No automatic promotion follows. Missing
  reserve observations leave reserve performance unknown.

This is a fixed method for later replay. It does not establish that an
adjusted forecast was computed or delivered at the time of issue.

### Scoring the fixed panel

The offline reducer in scripts/score_dc_forecast.py takes a stream of
records from the verified archive reader. For each exact start retain
the UTC origin string, original receipt and original score under
`origin`, `receipt` and `score`. Supply a null score for an enrolled issue
without a report. Check schedule and archive pins, marker freshness,
report custody and actual receipt selection before calling
`evaluate(records, at)` with an aware assessment time. The reducer does
not acquire or authenticate archive files. It verifies candidate and score
identity, reads the original battery packet and compares its measurement
with the retained outcome. The fixed epoch digest covers bank epoch,
nominal capacity, AC source epoch and charge source epoch in that order.

Keep the returned issue records private. Review absent starts and missing
endpoints alongside the per-lead metrics. With no measured pairs the
metrics remain unavailable. An empty list of regression flags cannot
establish qualification. The historical replay reproduced 1,783 earlier
endpoint pairs from 316 receipts. None count toward the forward panel.

### Reading active and archived schedule entries

Use scripts/dc_schedule.py in the read-only offline replay window with
the original schedule snapshot, manifest selection and owner store.
Keep the snapshot digest and assessment clock together. Supply the
verified absolute owner directory, original index bytes, their SHA-256,
the corresponding ReceiptSelection, the UTC assessment datetime and
the job deadline guard to `dc_schedule.review`. Preserve the returned
schedule digest with the private result. Discard incomplete runs.

The reader verifies the active index and archive pages, checks marker
digests and retention identities, and excludes markers retained before
the first eligible start. It uses the existing schedule reader for
original receipts and reports. A changed receipt selection or duplicate
schedule identity stops evaluation. A missing start means the exact
issue was absent from the pinned schedule. It does not establish that
the forecast producer failed.

The December 23 schedule contained 857 entries. The frozen calendar
returned 30 future starts. A separate historical exercise beginning
November 25 found 19 active and five archived starts, five missing starts
and one future start. The 101 matched historical charge endpoints agreed
with the earlier verified schedule review. The exercise did not change
the frozen calendar or contribute any outcome to the forward comparison.

## Evening follow-up at 21:12 MST

The verified schedule grew from 857 to 863 origins since 15:07 MST.
All previous origins remained and their scored charge measurements,
predictions, load errors and coverage seconds agreed. Each lead gained
one score for an earlier pending target. These three scores are excluded
from the table, which covers target clocks after the afternoon check
through the evening check. MAE is in charge percentage points.

| Lead | New targets | Scored | Candidate MAE | Hold MAE | Lowest observed charge |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 h | 6 | 6 | 1.17 | 29.50 | 93% |
| 48 h | 5 | 5 | 1.11 | 1.20 | 93% |
| 72 h | 6 | 5 | 1.21 | 0.60 | 94% |

One 72-hour target still awaited a mature report for both charge and
AC load. The other 16 targets had both scores. Overlapping observations
near full charge offer little evidence about reserve behavior. Keep the
current selection and horizon.

For repeat comparisons pass both independently verified complete batches
through `review_multiday_scores.ordered`. Use `multiday_progress.compare`
with the earlier rows, earlier UTC cutoff, later rows and later UTC cutoff.
It requires continuity of previously scored results and reports missing
new charge outcomes separately. A score for an earlier target on a
previously present issue goes into `late`. If the issue itself was absent
from the previous schedule, its earlier targets go into `later_enrollment`.
This describes schedule visibility only. It cannot establish when the
original forecast was first available to a household member.

The December 20 to December 23 afternoon comparison found ten such
previously absent origins with older outcomes at each lead. Their
candidate MAEs were 1.52, 1.80 and 1.68 points at 24, 48 and 72 hours,
respectively. Hold scored 0.40, 0.70 and 0.60. Only one earlier pending
score on a previously present issue arrived in that comparison, at 48
hours. Neither group counts as newly elapsed target time.

## Hourly charge minima through the evening assessment

The 72-hour forecasts overestimated the lowest hourly charge by **4.29
percentage points on average** across complete windows. In 340 of 349
windows the final reading exceeded the minimum. A final reading alone
can obscure an earlier drop.

| Hours | Elapsed | Missing own score | Incomplete grid | Complete | Final above low | MAE | Bias | Hold MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 | 841 | 93 | 80 | 668 | 597 | 2.44 | +2.39 | 10.82 |
| 48 | 818 | 168 | 156 | 494 | 460 | 4.11 | +3.95 | 12.78 |
| 72 | 797 | 234 | 214 | 349 | 340 | 4.48 | +4.29 | 13.13 |

Errors are in charge percentage points. Hold assumes the initial reading
remains constant. These windows overlap and differ in coverage. The
lowest observed hourly charge was 52% at every horizon. Shorter dips
between readings remain unknown. Neither reserve threshold was tested
by an observed crossing. Keep the current advice and production settings.

For reproduction, use the same 863 verified schedule records. Validate
the original candidate trajectory and each scored openHAB battery packet
against its retained assessment clock and source epoch. Extend each
ordered review row with the following fields before calling
`scripts/multiday_minima.py` function `audit(rows, at)` at the UTC cutoff.

- `lows` maps the strings 24, 48 and 72 to the original nominal minima
  including initial charge. Verify each against its full trajectory.
- `epoch` is the canonical identity of the ordered bank epoch, nominal
  bank capacity and charge source epoch from the verified outcome cohort.
  Use null when unavailable. Such rows cannot supply scored observations.

The comparison requires the issue's own scored endpoint and a matching
measurement at every elapsed hour. Verified observations from overlapping
issues can supply intermediate readings. Duplicate observations at one
clock must agree within an epoch. An ambiguous epoch excludes the window.
No interpolation, current-state substitution or automatic promotion occurs.

## How much did hourly sampling miss?

The retained openHAB battery packets showed a lower charge between
hourly samples in 28 of 811 comparable intervals. The largest observed
drop below the lower of the two surrounding readings was one percentage
point. For the block starting November 26, the observed minimum was
76% while the hourly sample minimum was 77%.

The check covered seven consecutive seven-day blocks from November 5
03:00 UTC through December 24 03:00 UTC, end exclusive. The retained
PV monitor archive lacked 319 of 1,176 requested hours. Another three
hours lacked a single usable stream. The remaining 854 hours supplied
55,296 qualified battery intervals. Missing archive hours do not establish
that openHAB persistence itself was missing.

All 168 hours of the last block were present, with 112.441 seconds of
uncovered time. All 167 sample clocks shared with the earlier forecast
review agreed in charge value. Both sampling methods observed a low of
52%. This comparison cannot exclude dips during gaps or qualify reserve
advice. It does not add measurements to the original score records.

To repeat, validate each persisted energy hour using
`weather_learning.energy_history.validate_source`. Use the original
bank start and the persistence-ordered SoC rows, including carry-in, with
`earthship_energy.bms_evidence.build_soc_intervals`. Split at gaps, block
boundaries and changes of Item, bank start or stream. Exclude mixed hours.
Call `scripts/battery_sampling.py` function `audit` with the following
records in time order.

- Supply `at` as the UTC hour, `item` as the persisted Item ID, `bank`
  as the bank start and `source` as the validated source digest.
- Supply `segments` as half-open start and end offsets in seconds,
  charge percent and a stable SHA-256 digest of the stream identity.
- For explicit gaps provide only `at` and `missing` set to true.

Sampling uses second 15 of each hour. Compare consecutive covered sample
clocks only. Keep uncovered time separate even when both clocks have
measurements. Do not bridge gaps by interpolation.

### Rechecking the 319 absent hours in openHAB persistence

All 319 hours missing from the PV monitor archive had persisted
`BMS_SOC_Evidence_JSON` readings. An independent read of the first
archived hour in each seven-day block reproduced all seven control
hours exactly, including qualified segment boundaries and stream IDs.
The database check used one read-only repeatable-read transaction, the
original Item mapping, 120 seconds of carry-in and the same interval
builder. The original archive and forecast scores remain unchanged.

Three recovered hours crossed stream identities. Excluding these and
the three previously excluded hours left 1,170 hours with 75,560
qualified segments. The included hours still contained 681.9 seconds
without coverage. Across 1,158 comparable pairs, 46 had a lower reading
between the sample clocks. The largest observed difference remained one
percentage point. A separate direct intersection of the time intervals
reproduced each weekly count and minimum.

The recovered, single-stream hours reached a low of 69%. The combined
minimum stayed at 52%. The missing archive hours therefore do not supply
observed reserve crossings. This finding is limited to the seven blocks,
the included source streams and the covered seconds.

## As-issued minima against within-hour openHAB readings

The offline join reproduced all 863 pinned forecast rows and added the
digest of each scored charge stream. It used the seven-week interval
set above, including the 319 hours recovered from openHAB. A window
needed a scored endpoint, a single matching stream, Item and battery
bank throughout, measured values at each hourly clock and agreement
with the original terminal measurement.

| Lead | Matched windows | Minimum below hourly sample minimum | MAE (points) | Bias (points) | Hold MAE (points) | Largest uncovered total (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 h | 679 | 193 | 2.609 | +2.573 | 11.180 | 36.965 |
| 48 h | 583 | 98 | 3.670 | +3.643 | 12.441 | 52.504 |
| 72 h | 497 | 82 | 3.731 | +3.721 | 12.509 | 62.487 |

Uncovered totals are rounded up to milliseconds. Each lower observed
minimum was one point below the hourly minimum. All three groups reached
52%. Bias is forecast minimum minus observed minimum. Hold uses the
initial forecast charge as a constant prediction. The measured minimum
uses the persisted opening sample, independently of that prediction.
These overlapping windows count repeated exposure to the same events.

Every matched window contained some uncovered time. There are zero
fully covered windows. Missed dips could make the actual minima lower
and the positive bias larger. These comparisons do not establish
performance around either reserve threshold or authorize promotion.

For offline reproduction, use the existing validated interval inputs.
Index each hour by UTC start with `scripts/dense_minima.py` function
`summarize`. Add `stream` to the verified receipt row as the SHA-256 hex
digest of the original score cohort's UTF-8 soc_source_epoch. Call
`compare` with the row, index and elapsed lead in hours. Skip unsupported
pairs. The window begins 15 seconds into the issue hour and includes
the terminal reading. The review independently clipped intervals using
integer microseconds and reproduced every included minimum, hourly low,
coverage duration and error. The live scorer and original scores are unchanged.

## What the coverage gaps represent

A fresh read-only transaction against openHAB reproduced all 75,560
qualified intervals across the 1,170 included hours. All 74,390 gaps
were interior to those hours. The original interval builder ends the
previous reading at the earlier of its expiry or the next recording
boundary. A new qualified reading starts only once persisted.

Of 681.899440 uncovered seconds, 585.796440 fell between recording and
persistence. The median delay contribution was 5.954 milliseconds.
Seven intervals included 96.100 seconds after expiry and before the
next recording. Another 0.003 seconds remained unclassified. These
timestamps do not identify the underlying reason for a delayed reading.
Keep gaps in the score evidence even when the chart bridges them.

| Lead | Windows with only recording-to-persistence delays | Bias (points) | Windows with additional gaps | Bias (points) |
| --- | ---: | ---: | ---: | ---: |
| 24 h | 583 | +2.746 | 96 | +1.517 |
| 48 h | 449 | +3.647 | 134 | +3.632 |
| 72 h | 340 | +2.962 | 157 | +5.363 |

The 157 longer windows overlap just five expiry events. In particular,
34 spanning the December 21 04:01 MST expiry had a mean bias of +11.709
points and included the 52% minimum. Excluding those windows would also
exclude evidence about a difficult solar period. The grouping cannot
attribute forecast error to telemetry delay. Keep the full matched set
and the original scoring policy.

For reproduction, use `scripts/battery_gap_timing.py` with adjacent
qualified intervals in each verified single-stream hour. Store gap start
relative to the hour, duration and the three `classify` outputs in integer
microseconds. Use `window` on the same hours as the minimum review.
Require the components to sum to the independently calculated uncovered
time for every window. Clip at the actual issue and target clocks.
Grouping by whole hours would count expiries beyond the target.

## Minimum bias with non-overlapping windows

The scheduled endpoint review and minimum review now share the same
chronological selection. Select the first mature issue, then the first
issue strictly after each selected window ends. Select before checking
measurement coverage. Both endpoints are included, so two windows
sharing one timestamp would overlap.

| Lead | Selected | Matched | Overpredicted minimum | Mean bias (points) | Lowest observation |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 h | 43 | 35 | 34 | +2.460 | 54% |
| 48 h | 22 | 16 | 16 | +2.028 | 62% |
| 72 h | 16 | 10 | 9 | +1.498 | 62% |

That schedule missed the lowest observed charge. To check dependence
on starting time, anchor an hourly grid at the earliest pinned origin.
For each lead use a stride of lead plus one elapsed hour. Evaluate each
possible starting offset separately, retaining holes in the issue grid.

| Lead | Offsets | Matched windows per offset | Bias range (points) | Offsets including 52% |
| --- | ---: | ---: | ---: | ---: |
| 24 h | 25 | 21–30 | +2.008 to +3.050 | 12 |
| 48 h | 49 | 9–14 | +1.689 to +5.012 | 11 |
| 72 h | 73 | 4–10 | +1.117 to +9.205 | 12 |

All schedules overpredicted on average. The magnitude depends strongly
on the weather periods included. Different offsets reuse outcomes and
a storm can span multiple windows. These ranges describe sensitivity
to sampling, without establishing independent storms or confidence
intervals. A constant bias correction based on the first schedule would
have weak support. Preserve the current horizon and frozen comparison.

To reproduce, pass every pinned issue in order to
`scripts/minimum_spacing.py` function `review` with the elapsed lead and
schedule assessment time. Pair each UTC origin with its dense minimum
comparison or None. The prior endpoint report was byte-identical after
sharing the selection routine. A separate traversal of fixed elapsed
timestamps reproduced all 147 offset results.

## Reserve threshold support reviewed December 24

The first retained openHAB BMS_SOC_Evidence_JSON update in this bank
epoch was September 10 at 21:51:32 UTC. A read-only repeatable-read
transaction added 219 early hours and the 315 hours between October 23
00:00 UTC and November 5 03:00 UTC. Two additional hours at the archive
boundaries reproduced the retained intervals exactly and were counted
only once. The October to November interval had a measured low of 62%.

The combined timeline runs from September 10 at 21:00 UTC through
December 24 at 03:00 UTC exclusive. It contains 163,196 qualified
intervals across 2,502 hours and 15 stream changes. Coverage was 99.905%
with 8,553.20 seconds unobserved, including 3,103.67 seconds before
the first qualified interval. The lowest observed charge was 52%,
first recorded December 23 at 07:15:29 MST.

No observed interval reached the owner's Plan ahead boundary of 40% or
less or the Conserve boundary below 30%. These are advisory thresholds
for projected minima. This historical support check cannot score missed
warnings or establish performance near either boundary. It does not rule
out lower values during gaps. Keep the 12% measured alarm and 10% cutoff
independent. No policy, model or horizon change follows.

To reproduce, use scripts/reserve_support.py function support on consecutive
UTC hours derived with build_soc_intervals using the original bank epoch,
Item and stream identities. Retain empty hours explicitly and exclude
duplicate controls. Count only half-open measured durations. An independent
decimal summation matched coverage, minima, first minimum times, gaps and
threshold durations for the full range, the 315-hour interval and 105
successive blocks of up to 24 hours. The blocks are elapsed-time slices,
not independent weather events.

### Supplemental coverage check, December 24

Call `dc_support.describe(review)` with the verified output of
`dc_schedule.review`. Keep the original full-panel comparison and its
predeclared decision rules. This descriptive check was added after the
first one-hour and six-hour outcomes. It has no promotion role.

For 24, 48 and 72 hours, the check reproduces each original summary before
reporting three separate slices.

* `spaced` uses the first scheduled issue and then the first issue strictly
  after each selected target. A common endpoint counts as overlap. Select
  from the calendar before inspecting coverage. Allow the same five-minute
  maturity lag. At full maturity the 30 starts provide 15, 10 and 8 slots
  respectively. A missing start stays missing. See `missing_starts` for
  these gaps and `spaced.missing` for missing outcomes on present starts.
  Weather systems can still span adjacent windows.
* `reserve` includes all paired endpoints with measured charge at or below
  40 percent. `conserve` includes the subset strictly below 30 percent.
  Both use the full calendar and may overlap. Empty slices report null
  metrics. These are measured endpoint diagnostics. The household advice
  policy applies to projected minima, which these endpoints cannot verify.

Use the same private evidence and offline Python environment as the
schedule reader. Preserve the original report alongside this supplement.
