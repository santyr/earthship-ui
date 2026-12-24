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
