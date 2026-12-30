# Which measurements can support the winter forecasts?

HOME, December 30, 2026. The live registry listed 517 Items at 09:55 MST. We queried the existing JDBC history for 31 inputs. We used the interval from 08:45 to 09:15 MST for scalars, and 09:05 to 09:15 for the six evidence streams. Both intervals exclude their right endpoint. The table reports **stored rows, median seconds between rows and the longest gap in seconds**, including time before the first and after the last row. A dash means fewer than two stored values. Intervals are rounded. Counts come from the queried windows alone.

Most Items use `everyChange` and `restoreOnStartup`. Unchanged measurements can produce silence. Restore preserves a value without renewing its measurement time. Power, inverter AC and auxiliary BMS evidence have explicit writers, with only restore in the JDBC strategy. Evidence objects can change as their clocks advance even when a physical value stays the same. Use the original receiver, update, quality and expiration fields to establish valid seconds. A database write alone cannot supply them.

## Indoor conditions and sunlight

In this table `AW_` expands to `AmbientWeatherWS2902A_`. The station [decoder](../../openhab/scripts/weather_station_ingestion.py) identifies the streams. Receiver roles, clocks and calibration determine whether they can be combined.

| Item | Quantity | Rows | Median s | Longest s | Admissible use |
|---|---|---:|---:|---:|---|
| `AW_IndoorSensor_Temperature` | °F | 8 | 240 | 360 | Hallway, indoor transmitter 235 |
| `AW_WH31E_193_Temperature` | °F | 2 | 1,350 | 1,350 | North wall, local mass proxy |
| `AW_WeatherDataWs2902a_Temperature` | °F | 38 | 30 | 150 | Outside station 206 |
| `AW_IndoorSensor_RelativeHumidity` | % | 1 | — | 1,734 | Indoor context |
| `AW_WH31E_193_RelativeHumidity` | % | 1 | — | 1,794 | Wall context |
| `AW_WeatherDataWs2902a_RelativeHumidity` | % | 49 | 30 | 90 | Outdoor context |
| `AW_SolarRadiation` | W/m² proxy | 55 | 30 | 90 | Local light timing |
| `AW_WindSpeed` | mph | 32 | 30 | 240 | Outdoor wind with coverage checks |
| `AW_WindGust` | mph | 22 | 30 | 240 | Gusts only |
| `AW_WindDirection` | legacy scalar | 50 | 30 | 90 | No angle inferred. Producer has a distinct `WindDirectionDegrees` field |
| `Shelly_HT1_Indoor_Temperature` | temperature | 4 | 348 | 495 | Separate location and epoch. Keep out of the hallway series |
| `TEcho_1_Temperature` | °C native | 0 | — | 1,800 | Front-of-house context. The [numbered device](techo-numbered.md) expires 45 minutes from sample time. Require field availability too |
| `Sun_Azimuth` | degrees | 112 | 16 | 16 | As-of geometry cross-check |
| `Sun_Position_Elevation` | degrees | 112 | 16 | 16 | As-of geometry cross-check |
| `Weather_Temperature_Evidence_JSON` | temperature receipts | 61 | 10 | 22 | Multiple roles. Recheck each identity independently |
| `Weather_Radiation_Evidence_JSON` | light receipts | 20 | 30 | 30 | Qualified decode time, calibration unknown |

The thermal reader checks the individual air, wall and outdoor roles against **120 seconds** of age and skew. There was one recorded receiver epoch per role across the seven retained learner blocks. At 19:05 the [separate wall investigation](home-solar-evidence.md) shows why a combined record or interpolated graph cannot establish a valid starting condition. A small gap in a line chart may be visually bridged without admitting a training observation.

The November 4 06:00 to December 30 13:00 UTC reconstruction covered 15,973 of 16,212 joint five-minute positions. The longest run of missing joint positions was 138. Daytime light was usable at 6,435 of 6,473 eligible positions. The longest run of missing eligible light positions was 13. These are grid positions under the dataset rule. They do not measure continuous radio uptime. Preserve original exclusions at the boundaries of any new evaluation.

Station 206's [legacy light conversion](2026-10-02-forecast-recovery-and-radiation-activation.md) rounds lux divided by 126.7 to two decimals after limiting the result to 1,200 W/m². The separate V2 proxy declaration permits 1,600 W/m². Do not divide a converted value again, combine epochs or use either field to certify absolute glazing energy. A forecast uses the original weather run and interval, total and direct support and original geometry. Later observations belong to the outcome or to an explicitly conditional [substitution study](winter-issue-comparison.md). A local light change cannot prove ventilation, cloud fraction or a shade movement.

## Power and behavior

| Item | Quantity | Rows | Median s | Longest s | Admissible use |
|---|---|---:|---:|---:|---|
| `MPPT60_PV_Power` | W | 346 | 5.12 | 15.37 | Controller input, subject to clipping |
| `MPPT60_DC_OutputPower` | W | 346 | 5.12 | 14.23 | Controller output, separate meter |
| `MPPT60_DC_OutputVoltage` | V | 233 | 5.12 | 40.96 | Voltage, insufficient alone for charging power |
| `MPPT60_Native_ChargerStatusCode` | native code | 0 | — | 1,800 | Require timed status before assigning a phase |
| `BMS_SOC` | % | 4 | 429.56 | 795.73 | Gauge, including values at 100% |
| `BMS_Comms_Status` | status | 0 | — | 1,800 | A restored string cannot establish connection health |
| `BMS_SOC_Evidence_JSON` | gauge receipts | 11 | 61.29 | 61.45 | Original measured endpoint |
| `BMS_Aux_Evidence_JSON` | auxiliary receipts | 11 | 60.20 | 61.34 | Independent communications and battery context |
| `Inverter_AC_Evidence_JSON` | metered AC | 117 | 5.12 | 5.19 | Observed demand, includes loads outside the thermal envelope |
| `Power_Evidence_JSON` | electrical receipts | 351 | 0.80 | 4.16 | Align by scope, source and apparatus epoch |
| `OverrideSwitch` | switch | 2 | 0.05 | 902.05 | Recorded control state only |
| `Shade_{Kitchen,LivingRoom,Bathroom,Bedroom}_RecommendationAutomation` | four switches | 1 each | — | 902.05–902.06 | Permission only |

The [battery reader](../../openhab/scripts/household_battery_source.py) searches the preceding 120 seconds through the target. It retains qualified endpoints under the original eligibility rule. The [AC reader](../../openhab/scripts/household_ac_load_window.py) uses one hour, up to 120 seconds of context and a five-minute maturity delay. Storage, power and voltage require independent validity at the matching clock. Use [jointly covered meter seconds](charge-phase-pairs.md) for a flow comparison and keep charging direction separate from the gauge, charger phase, completion and discharge capacity. No threshold at 90% or 100% establishes physical completion.

The registry exposed zero `Rollershutter` Items. The [action evidence review](thermal-action-evidence-20261220.md) and this inventory supply no verified per-window movement, occupancy, ventilation rate or fan heat effect. Keep those inputs unknown. The owner's approximate 75% daylight opening is a scenario assumption. A future stopped-position reading needs its own mapping, polarity, acquisition clock, validity and obstruction evidence. No switches were operated for this check.
