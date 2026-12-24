# Autumn wet-day and battery replay

Of 33 retained UTC days from September 20 through October 22, 14 passed
the original openHAB counter checks. Five had positive rain with zero
reported counter uncertainty. Only October 12–14 had qualified dry days
on both sides. These are runs of wet UTC days. They do not establish
meteorological storm boundaries or the absence of household interventions.

| October dates (UTC) | Rain (mm) | Controller output (kWh) | Inverter output (kWh) | Opening / minimum / closing battery (%) | Unknown boundaries |
| --- | ---: | ---: | ---: | --- | --- |
| 1 | 1.778 | 6.391 | 5.429 | 84 / 65 / 88 | Both |
| 12–14 | 17.780 | 16.580 | 15.965 | 98 / 78 / 90 | Neither |
| 21 | 0.508 | 6.563 | 6.018 | 99 / 84 / 96 | End |

All 120 hours of the five wet days reproduced their 1,440 five-minute
summaries from original power, AC and battery packets. The minima from
qualified battery intervals agreed with the sampled minima. October 1,
12–14 and 21 respectively lacked 33.49, 33.13 and 10.64 seconds of
battery coverage. The corresponding gaps were 3.96, 22.93 and 7.87
seconds for controller output and 60.20, 18.16 and 6.39 seconds for
inverter output. Totals cover measured intervals only. Inverter output
and controller DC are different physical boundaries. No capacity,
charge efficiency or intervention effect is inferred.

The single WeatherNext run initialized October 11 at 12:00 UTC yielded
7.683 mm for October 12–14, compared with 17.780 mm measured. This run
was ingested on October 19. The comparison is retrospective under the
historical nine-hour availability assumption. For October 21, the run
initialized October 20 at 16:00 UTC was archived by 22:42 UTC that day.
Its mean total precipitation for the next UTC day was 0.408 mm against
0.508 mm measured. Recorded ingestion alone cannot establish which
forecast was displayed. Neither observation changes live scoring.

The retained rain Item contained no rows on September 20–28. September
29 had a source fault or replay and September 30 had an invalid or
unavailable observation. Keep these days unknown. Earlier or alternative
station records require separate provenance checks.

## Repeat the comparison

1. Use historical_wind_rain_train.measurements on the retained weather
   inventory. Verify the energy index, compressed file digests and summary
   identities. Match all 24 hours per UTC date by start time and source
   digest. Rebuild selected bins with weather_learning.energy_history.summarize_hour.
2. Keep backfilled and recorded runs separate. Select the latest available
   within 24 hours before the day starts, using initialization plus nine
   hours for backfills and actual ingestion for recorded runs. Use
   Archive.open_readonly, verify_history and daily_rain_depth for the mean
   total_precipitation_1hr product. Preserve the same run across the
   three-day comparison.
3. Pass consecutive day records to scripts/wet_day_replay.py function
   episodes. Supply day as an ISO date, rain as the qualified measurement
   or None, bins as the chronological summaries and predictions keyed by
   recorded or backfill with mm, pin, init, ready and ingested fields.
   Keep original source digests private. Check minima separately with
   build_soc_intervals using the retained bank start and source row order.

## Older counter and charger histories

The September 1 through October 22 UTC openHAB JDBC query returned
423 legacy RainFallTotal changes starting on September 14. The counter
increased on September 24, 25, 28, 29 and 30 within the energy archive.
Those dates provide leads for replay. The scalar history lacks the
native rain-counter health and continuity evidence required for scoring.
No scalar maximum or difference was substituted for qualified rain.

The five dates reproduced all 1,440 five-minute summaries from the
original 120 energy hours. Minimum observed battery percentages were
83, 77, 80, 70 and 81 respectively. September 24 crossed two BMS
streams with 87.04 seconds uncovered. Each other day had one stream
and between 6.61 and 8.35 seconds uncovered. Earlier September dates
fall outside this retained energy series.

Both MPPT60_Native_ChargerStatusCode and ChargerStatus supplied 1,767
transitions. All paired in order, with at most 242 ms between mapped
and native timestamps. There were 44 recorded Bulk → Absorption → Float
sequences on distinct UTC dates, including 26 in the energy archive.
Nine included code 786, Absorption Exit Pending, for 5.106–5.248 seconds.
The offline sequence check keeps this interval separate and preserves
the frozen phase mapper. These change histories establish neither
uninterrupted device health nor complete physical discharge cycles.

Of 9,504 energy bins, 9,292 had qualified SoC and at least 285 seconds
of battery DC coverage. For intervals with three reported 100% samples,
all 88 Bulk and 82 Absorption bins showed positive net battery energy.
Their sums were +10.368 and +7.860 kWh. The 392 Float bins summed to
−0.908 kWh. Requiring the full interval to fit both mapped and native
transition boundaries reproduced these counts and net totals.

## Comparing similar light at reported 100%

All 3,744 five-minute midpoints on October 10–22 had a station radiation
reading under the original v2 receipt and freshness checks. The table
shows median net battery watts and interval counts for each 100 W/m²
band with at least three intervals in every phase. Bands include the
lower edge and exclude the upper edge.

| Station proxy W/m² | Bulk W (n) | Absorption W (n) | Float W (n) |
| --- | ---: | ---: | ---: |
| 200–300 | 862 (13) | 966 (4) | 3 (27) |
| 300–400 | 1,424 (7) | 1,209 (10) | 4 (25) |
| 400–500 | 2,365 (4) | 904 (14) | 5 (23) |

A reported 100% does not imply zero acceptance. Preserve the phase and
measured battery DC in charge evaluation. Station light at a midpoint
cannot establish unrestricted PV potential, a full interval of exposure,
or a causal phase effect. The replay changes no live thresholds, equipment
settings or model qualification.

For reproduction use scripts/charge_phase_review.py functions stage_returns
and review. Pair ordered native and mapped events at their recorded clocks.
Apply review per UTC day with battery.dc_power_w positive and negative
energies, covered seconds and the three original SoC samples. Use
weather_radiation_reader.select_radiation_grid with retained day sources
and policy, original acquisition time and October 9 13:10 UTC cutover.
Keep bins crossing stage boundaries separate.

## Following Float into the next morning

For each of the 26 observed Float transitions inside the energy archive,
follow qualified BMS readings from the native transition through 08:00
the next America/Denver calendar day. The windows did not overlap.
Independent clipping of 51,931 qualified segments across 792 retained
hours reproduced the endpoints, minima, missing time and stream changes.

Four windows crossed BMS stream boundaries and were excluded. Of the
22 remaining windows, 20 reported 100% at Float, one reported 99%
on October 4 and one had no covering opening sample on September 26.
The following morning readings ranged from 80% to 86%, with a median
of 84%. Each matched the lowest observed value in its window. The lowest
case began at 100% on September 27 and reached 80% on September 28.

Every retained window had some missing time, from 4.84 to 13.35 seconds.
No unobserved reading was filled. This is a retrospective observation
of reported charge. The 08:00 endpoint is a common comparison clock,
not a guaranteed dawn minimum. Float does not establish a full battery,
a capacity reset or an independent discharge cycle. No forecast was
scored against an endpoint with a different target clock.

Use scripts/float_followup.py function follow with each recorded Float
timestamp and chronological hours from the existing build_soc_intervals
and battery_sampling input contract. Include the hour containing the
terminal point. Stream changes at the endpoint count. Ignore changes
strictly outside the window even within the same UTC hour.

## Original overnight predictions reviewed December 24

For September 29 through October 21 inclusive, the existing
qualify-pre-dusk-natural-issue.py completed-night scorer recovered 18
paired forecasts. October 10 and 19 had only the morning issue. October
2, 20 and 21 lacked both issues. All five excluded nights had more than
99.98% battery coverage. No forecast was reconstructed.

Use each prediction day's 20:00 through next-day 11:00 America/Denver
half-open interval. Independently intersect each retained SOC segment
with those bounds, sum covered durations and take the minimum over
positive intersections. All 18 recorded minima and durations matched
the scorer to microsecond precision. Coverage ranged from 97.84% to
99.99% rounded. Gaps could hide lower values.

| Selection | Nights | Morning MAE (pp) | Pre-dusk MAE (pp) | Lower pre-dusk error |
| --- | ---: | ---: | ---: | ---: |
| All pairs | 18 | 13.83 | 3.17 | 17 |
| Same source stream throughout observed intervals | 14 | 14.57 | 3.50 | 13 |
| Witnessed Float that local day by pre-dusk issue | 15 | 12.47 | 3.07 | 14 |
| Target overlaps a retained wet UTC day | 4 | 8.25 | 1.75 | 3 |

Each night has equal weight. Selections overlap. October 1, 6, 8 and 9
each crossed two stream epochs. The other 14 matched the issue's source
epoch across all observed segments. Wet-day overlaps were September 30
and October 11–13 local starts. Daily rain totals cannot establish rain
during the target hours. The October 20 start also overlapped a wet day
but had no pair. October 11 tied at one percentage point absolute error.

This checks the archived predictions against observed minima. Later
issues have a shorter lead time. These small overlapping samples cannot
establish a causal gain, browser selection or readiness to promote a
model. The prospective comparison and equipment policy remain unchanged.
