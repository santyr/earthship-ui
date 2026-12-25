# Checking modeled solar capture against controller output

The selected PV score uses a qualified controller input proxy for array
potential. It can exclude low generation and periods when the battery
limits production. The separate retrospective review below compares the
selected baseline capture forecast with delivered controller DC energy.
This comparison cannot tell how much extra power the array could supply.

## Offline evidence contract

Call `scripts/review_pv_delivery.py` function `review(hours, captures)`
with two ordered lists of the same scheduled UTC hours, at most 31 days.
Keep the missing hour marker with start and status `no_selected_score`
in both lists. Verify source custody before calling.

1. Use the selected score digest and original meter recording. Verify
   the retained score, measurement cohort and original file hash. Each
   hour needs start, score, meter, policy and model digests and 12 bins.
   Supply each start, station proxy solar in W/m² at its midpoint (null
   if unavailable) and scope. Use reference only for intervals originally
   eligible for the controller input proxy.
2. Reproduce the original scoring inputs with the confirmation reader for
   that publication type. Require equality with the retained inputs. From
   that same confirmed state select the baseline captured_pv product at
   publication. Require matching origin and availability before the hour,
   validity at its start and interval totals in kWh for modeled_capture.
3. For the matching capture row supply start, score, product digest, model,
   origin, the first two hourly intervals and 12 outputs. Each output is a
   pair of positive kWh and covered seconds from the same five-minute
   pv.output_power_w recording. Use the original native clock.
4. The review allocates forecast energy uniformly within each native step
   and weights each bin by actual coverage. Any bin below 285 seconds
   excludes the hour. Mean absolute power error uses the absolute net
   energy difference per hour. Report missing hours separately.
   The station proxy groups are exploratory. They use all 12 observations
   or mark light unknown. Never feed retrospective groups into a forecast.

## HOME December 13–24, 2026

Seven hours per date from 07:00 to 14:00 Denver. Of 84 scheduled hours,
83 were verified, including 79 weather emission records and four direct
state confirmations. December 15 at 11:00 MST lacked a selected score.
An independent decimal integration reproduced all 83 covered energy pairs.

| Mean station proxy | Hours | Dates | Modeled kWh | Delivered kWh | Bias W | Hourly MAE W |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Below 100 W/m² | 36 | 12 | 41.50 | 32.02 | +263 | 339 |
| At least 100 W/m² | 47 | 11 | 43.15 | 42.46 | +15 | 216 |

All 24 hours starting at 07:00 or 08:00 fell in the first group.
Twenty-three overpredicted. Mean bias was +301 W at 07:00 and +272 W
at 08:00. Among lower-light hours starting at 09:00 or later, removing
December 22 leaves seven hours on only two dates. Bias falls to +39 W
but MAE remains 429 W. Light, time of day, charge stage and weather vary
together. All 179 originally eligible potential proxy bins were in the
lower-light group. Neither group supports a general correction factor.
Check morning timing and horizon alignment on later dates before deciding
on a forecast change. No changes to scores, training, selection or controls.
