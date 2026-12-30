# Comparing net charging at reported 100%

Use `scripts/charge_phase_review.py` and its offline function
`matched_full_charge(hours, through=assessment_iso)`. The assessment time
bounds completed hours. The comparison is retrospective. Later observations
can establish charger stage for this analysis only.

Before calling, validate each retained score with `verify_retained_score`
and match the original power source digest. Supply ordered completed UTC
hours with start, score digest, meter cohort digest, policy digest, model
digest and twelve ordered five-minute bins. Report missing hours separately.
Keep one measurement cohort, scoring policy and model per call. Each bin needs

* `start` with UTC offset and `soc` with three reported percentages or null
* `covered` in seconds for controller input and `battery_w` as positive
  minus negative terminal energy in kWh times 3,600,000 divided by covered
  battery seconds, null below 285 seconds
* `solar` in W/m² from the qualified OpenHAB station proxy at the bin
  midpoint, null when absent
* `phase` from the persisted native charger code bracket. Use unknown
  without a bracket and transition if the right event precedes bin end.

For the December review, use 07:00–14:00 Denver time. The exploratory
comparison requires three readings of 100%, at least 285 seconds of input
coverage, qualified battery power and a station proxy of at least 100 W/m².
Within a local date match Absorption to later Float within 25 W/m²,
preferring smaller light differences, shorter gaps and earlier starts.
Never reuse an interval. Both output arrays follow Absorption, Float order.
The battery array is mean terminal watts and light is mean station W/m².
Give each supported date equal weight. Preserve dates without pairs as
missing estimates. These thresholds describe comparison support only.

The December 13–24, 2026 replay included 83 of 84 hours. December 15 at
18:00 UTC was absent. Eight pairs on seven dates reproduced the original
pairing. Day-weighted net power was +792 W during Absorption and −120 W
during Float. Station proxies averaged 232 and 246 W/m². Loads, time of
day and geometry can differ. The comparison supports reporting charging
at full indicated SoC. It cannot identify unrestricted array potential,
extra capacity, causal effects or a forecast correction. Existing scores,
admission and control policies stay unchanged.

Run the offline checks with the selected repository Python and
`PYTHONPATH=scripts:openhab/scripts` using
`python3 -m pytest scripts/test_charge_phase_review.py openhab/scripts/test_household_state_charge_model.py`.

## H04 decision and following discharge, December 25

Keep charger stage as context. The retained evidence supports showing
positive terminal charging at an indicated 100%. It does not identify a
taper curve, extra usable capacity or a completion time. Keep the nominal
forecast conditional and completion time unknown. The earlier
[phase correction](household-state-charge-experiment.md) worsened
three of four endpoint horizons. No new model was selected.

The three charge samples in each original five-minute window missed
reported values of 99% in three Float windows. Across persisted
intervals these dips occupied 148.52 seconds on December 14, 61.27
on December 17 and 20.73 on December 20. Recheck each original pair
without rematching. Require at least 285 covered seconds per member
and 100% on every covered segment for the second row below. Missing
seconds remain unknown. Give each date equal weight.

| Sample | Pairs | Dates | Absorption / Float W | Station W/m² in the same order | Morning error (points) | 24 h low error (points) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 8 | 7 | +792 / −120 | 232 / 246 | +1.88 | +4.15 |
| Full on all covered segments | 5 | 5 | +711 / −172 | 231 / 246 | +1.64 | +4.77 |

Each evening's 18:00:15 Denver nominal forecast exceeded both the
reported charge 12 hours later and the measured 24-hour minimum.
The largest low error came after December 21. The forecast minimum
was 81.55%, while charge reached 67%. Omitting that date for sensitivity
reduces the two mean low errors to +2.42 and +2.33 points. Each window
had 11–36 seconds of total gaps. A lower unobserved minimum would only
increase these errors. The seven forecasts had distinct cohort IDs
and one battery stream and bank epoch. The dates were selected for
observed phase pairs. They cannot establish prospective skill or
qualify a low-reserve correction.

### Reproduce the join

Run `scripts/charge_followup.followup(issue, day, hours)` once for
each nonempty day returned by `matched_full_charge`. Use the corresponding
verified original nominal multiday issue with scored 12 and 24 hour
endpoints. Supply consecutive UTC hours in the openHAB interval format
used by `dense_minima.summarize`, starting with the first paired hour
and including the 24-hour endpoint hour. Keep the original meter and
battery provenance alongside the results. Exclude failed joins explicitly.
For power and light, use the returned start times to look up the original
bins. Average within date before averaging dates. For forecast errors
count each participating date once, irrespective of the number of pairs.
The comparison runs offline and has no promotion or equipment authority.

### Restart boundaries in terminal receipt replay

When a replay window includes a lead-in, the preceding power stream
can have a nominal expiry inside the window even after a restart.
Use the stream at the start of each qualified held interval. The
Solar_PV builder ends the prior interval at the replacement recording
and starts new support no earlier than persistence. Preserve the gap.
If any supported interval belongs to another stream, withhold energy
for the whole window. An invalidation or a superseded reading with
no support in the window cannot by itself disqualify the new stream.

The December 27 replay checked six openHAB windows beginning at
absorption entry or exit on December 12, 19 and 20. Each lasted five
minutes or until the first observed drop below 100%, whichever came
first. The December 19 exit window ended after 287.115 seconds. Across
these windows the original and updated accounting agreed on 1,786.997
supported seconds, 0.52235 kWh entering and 0.07920 kWh leaving the
battery terminals. These are partial observations of held power. The
unsupported time stays missing and recoverable capacity remains unknown.
The restart cases use controlled fixtures. No physical restart was
required.

## December 30 check at the same reported 100%

The extended December 13–29 review covered 117 hourly records on 17 dates.
The same matcher reproduced all 15 pairs on ten dates. Seven dates had no
supported comparison. Each date with a pair contributed equally.

| Quantity | Absorption | Later Float |
|---|---:|---:|
| Mean net terminal power | +785.8 W | −80.4 W |
| Mean station light proxy | 236.3 W/m² | 248.1 W/m² |

Terminal power was higher in Absorption on all ten supported dates. Keep
the signed flow and charger stage even when the gauge reads 100%. During
Float, net power can be negative while sunlight is still available.
Similar station light does not establish equal demand, module temperature,
incidence angle or battery limits. This result cannot establish a constant
charging curve, extra usable capacity or a correction to the forecast.
The earlier December 13–24 dates are part of this comparison.
