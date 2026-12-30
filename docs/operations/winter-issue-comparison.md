# When did the house first receive too little sunlight?

## December 30, 2026 · review of two earlier winter days

On December 22 the house received very little solar electricity. The hallway also warmed less than expected. The controller and hallway discrepancies were already visible by **09:00 Denver time**, before the large overnight battery miss. The home used *less* AC electricity than expected. Extra household use cannot explain that miss. Weather timing, local light, conversion, controller state, heat loss and unobserved ventilation still need to be separated.

The [baseline](home-solar-evidence.md) identifies the actual readers and the [qualification protocol](../plans/earthship-solar/evaluation-record.md) excludes both selected design cases from independent qualification. The table uses hourly endpoints with a 15-second offset. Each row represents a separate elapsed day. Signs are forecast less observation. For controller and AC comparisons the reference is energy on known seconds only. Modeled capture and DC output are distinct boundaries.

| Start in December, MST | Original | First indicative differences | 24 h gauge error, points | Modeled capture less DC output, kWh | AC less known AC, kWh | Hourly hallway high error, °F |
|---|---|---|---:|---:|---:|---:|
| 16 at 06:00 | Confirmed household | Air and controller by 08:00 | +2.93 | −0.66 | −0.73 | −0.30 |
| 16 at 08:00 | Unselected multiday candidate | Controller by 09:00, gauge by 01:00 next day | +3.59 | −0.50 | −0.75 | — |
| 22 at 06:00 | Confirmed household | Air and controller by 09:00, light and gauge by 10:00 | +16.04 | +3.38 | +0.75 | +7.89 |
| 22 at 08:00 | Unselected multiday candidate | Controller by 09:00, gauge by 10:00, AC by 11:00 | +16.84 | +3.45 | +0.71 | — |

### What the originals show

* The 06:00:15 roots start with `0eae309585bb` and `74f05c937651`. Both have original weather, thermal and electrical products. Their 24 exact-time air comparisons give mean absolute errors of 1.18°F and 3.75°F, respectively. A sampled high can miss a peak between hours. Neither issue predicted a quantity of heat transmitted through the windows.
* The two 08:00:15 candidate IDs start with `55e928b6a476` and `1b0eac0b4051`. Both first-day grids have all 24 measured charge endpoints. The 1, 6, 12 and 24 hour gauge checks and 6, 12 and 24 hour AC checks agree with the retained scores within numerical precision. Both first-hour AC scores are excluded because the candidate became available after the hour began. Original timestamps follow the actual publication and confirmation receipts.
* The descriptive flags use a 1°F air difference, two charge points, 0.10 kWh in a meter hour with over 99% support or 0.05 kWh/m² with all twelve local light samples. They are diagnostic markers, never alert thresholds. Each day has 288 station proxy samples. The station is light-derived and cannot validate absolute irradiance by itself.
* Each 24-hour controller comparison misses just over six seconds and each AC comparison misses just under five seconds. The intersection of controller, battery and AC measurements misses about 17 seconds. Sum measured portions without scaling. Keep terminal charge, discharge and the remaining DC balance separate. Inverter losses, auxiliary loads, timing, unrecorded sources and conversion uncertainty all remain possible contributors.
* The December 16 gauge reached full charge. Its large difference between modeled potential and measured delivery is consistent with limited acceptance. Metered delivery cannot identify potential under curtailment. The December 22 candidate had no projected spill. That assumption does not prove actual maximum-power tracking or establish why little sunlight was converted.

Neither 08:00 comparison shows a 40% crossing on those sampled first days. A resident would have had much less headroom than predicted on the 22nd. The discrepancy supports earlier review of the weak production and indoor conditions. It cannot establish a benefit from operating a fan, admitting heat or shifting a load. No equipment action follows.

### Reproduction on HOME

The [meter reducer](../../scripts/review_household_meters.py) verifies the PV scorer's original compressed receipts. Fifty-four UTC hours support the two shifted 26-hour unions. It clips the existing Solar_PV intervals at 15 seconds, intersects independent meter support and refuses epoch changes. [Alignment](../../scripts/review_solar_case.py) retains separate issue and candidate columns, including their nonoverlapping ends. A reconstruction must pass both matching PV replays before it can fill a separate glass column.

From the HOME project root use the private recovery folder. Verification checks hashes and the retained original-only hourly table. Replay regenerates both grids and the table from the verified reductions under the existing offline admission gate. It does not request a forecast or reacquire observations.

```sh
bash artifacts/earthship-solar-20261230/winter-review/compare.sh verify
bash artifacts/earthship-solar-20261230/winter-review/compare.sh replay
```

Three meter tests and an 80-test group including the alignment and issue readers passed, with 27 subtests. Source and local review only. No installation or change of selection. Removing the offline tools from a future source release leaves the original readers, data and equipment owners in place. Next compare the separate substitutions and common-light reconstruction on the same clocks.

### Which change accounts for the overnight battery miss?

The [conditional DC balance](../../openhab/scripts/household/dc_balance.py) first reproduced both 08:00:15 candidates across **all 72 hours**. The [diagnostic](../../scripts/review_storage_sensitivity.py) checks potential, capture, unused potential and AC within 1e-9 kWh per hour, and charge within 1e-8 percentage points. It then varies only one assumption at a time. Each table entry is the nominal percentage at the next 08:00:15 except for the measured gauge column.

| December start | Original | Measured gauge | Substitute AC | Substitute known controller DC | Change auxiliary draw only |
|---|---:|---:|---:|---:|---:|
| 16 | 86.59 | 83 | 85.65–85.76 | 86.05 | 84.80 |
| 22 | 68.84 | 52 | 72.16–72.30 | 51.68 | 66.26 |

Lower measured household use on December 22 made the projected error **larger**. Using known DC delivery instead explained most of the gap on this boundary. On the 16th that change accounted for only about half a percentage point. An implied improvement on one day says little about a separate weather episode.

* Both original starting gauges agreed with later inspection. The measured AC substitution uses flat hourly energy and bounds the few unobserved seconds by 0 and 20 kW, the input parser limits. These are sensitivity endpoints. They describe neither equipment ratings nor a confidence interval. The strict comparison stops on the first incomplete hour.
* In the DC substitution, known controller export replaces the modeled supply at the bus. Leave unobserved seconds without assigned energy. The remaining unmatched supply was 0.611 kWh on the 16th and zero on the 22nd. A flat hourly profile misses intrahour cycling, and outward current cannot reveal power the array might have made. Charging at an indicated 100% is allowed as a separate finishing flow when explicitly supported. It cannot increase available energy past nominal capacity in this study.
* The last column uses the pre-existing 21.383275373198686 W assumption alone. Both dates precede the [fixed prospective study](multiday-outcomes-20261223.md#fixed-forward-check-for-the-dc-adjustment). No target, exclusion, threshold or model choice changed. The original 24-hour minimum on each day remained above the owner’s 40% review boundary. Later overnight forecasts still require their own checks.

The joint engineering test group passed 34 cases, including synthetic absorption, clipping, depletion, recharge and missing evidence. The two-day diagnostic ran in 0.24 seconds with a 23,868 KiB maximum resident set, excluding acquisition and gating. On HOME the following commands verify the immutable inputs and repeat the one-change comparisons.

```sh
bash artifacts/earthship-solar-20261230/storage-review/check.sh verify
bash artifacts/earthship-solar-20261230/storage-review/check.sh replay
```

No runtime uses this diagnostic. Rollback consists of omitting these study files. Existing settings, the independent measured alarm and the selected forecast stay in place. The next test separates upstream radiation, conversion and controller behavior on the same hours.
