# Compare a household PV forecast with the weather used to issue it

A sunny-looking icon is a poor test of a solar estimate. Check the weather and energy releases together, then compare each with observations on its own scale.

## Inputs and units

The component forecast uses the original weather radiation, outdoor temperature and wind. The native solar input contains global horizontal energy integrated over the hour **ending** at each valid time. Dividing joules per square metre by 3,600 gives that hour's mean watts per square metre. A full hour with a mean of 400 W/m² contributes 400 Wh/m². A half-hour of that mean contributes 200 Wh/m². These are estimates of incident energy per area. Array potential is in kWh of electricity.

The solar reconstruction uses direct and diffuse energy where consistent. Missing direct data, unusable geometry and direct energy exceeding total beyond rounding tolerance can cause a total-only fallback. A fallback can still carry useful weather information. Check the original support flags before treating it as component-resolved. Sun elevation and azimuth, the local horizon and array orientation affect the conversion to panel illumination. Temperature and wind feed a panel-temperature estimate. The daily sun path changes the count and strength of productive intervals. Diffuse light can matter while local terrain blocks the direct beam.

Forecast clouds influence the provider's solar fields. The component model does not apply an additional loss proportional to the displayed cloud percentage. A cloud fraction of 80 percent does not imply the array receives 20 percent of clear-sky energy. A daytime cloud average also omits the timing, thickness and type of cloud. Compare hourly radiation as well as daily totals.

The selected load model uses historical AC output medians by local clock hour. Its estimate has no direct per-forecast cloud adjustment. Storage uses the forecast PV and demand trajectories. A charge controller may accept less than the array could generate. Reported 100 percent can coexist with charging during absorption. Keep potential, controller input, controller output, modeled acceptance, battery terminal energy, gauge changes and household AC consumption distinct.

### Relevant owners

| Question | Source within the retained release |
|---|---|
| Which publication and intake did the user see? | `household/state_confirmation.py` and `household/forecast_originals.py` |
| Which weather runs and hourly values were selected? | `household/weather_view.py`, `household/weather_originals.py` and `weather_learning/native_solar_forecast.py` |
| How is solar power computed? | `weather_learning/solar_components.py`, `household_pv_components.py` and `weather_learning/production_pv_runtime.py` |
| What happens at the end of the first 24 hours? | `household/independent_extended_pv.py` and `household/extended_pv.py` |
| Where do demand and storage enter? | `household_ac_load_model.py`, `household/forecast_compute.py` and `household_component_energy.py` |

## Offline comparison

Use `scripts/review_forecast_weather.py` with the **verified reader and interpreter for that issue**. In a bounded read-only review, pass the shared archive directory, the confirmed state identifier and the existing guard function to `compare_issued_weather`. Keep its output private. It reads retained originals and makes no provider calls, fits, publication requests or device commands. Use an issued independent forecast with both near-term and extended PV. Degraded, legacy and short-horizon releases without these originals are outside this comparison. Keep their counts and reasons separate. Do not replace an unsupported issue with a newer forecast.

The view may use a different profile from the energy calculation during a transition. For an issue at 10:30, 24 elapsed hours end at 10:30 the following day in the absence of a clock change. Within the next day's 10:00–11:00 window, the first half can use near-term radiation and the second half extended radiation. The weather view shows one value at the hour end. The report checks that value against the run named in the view. It also weights each of the two irradiances by its duration **for the input comparison**. The energy side sums the actual published native steps, with no assumption of uniform within-hour panel output.

The report distinguishes matched, different and missing view fields. A missing midnight field leaves the corresponding PV intervals intact. A discrepancy is retained with both values. The daily grouping uses elapsed time and the local date at the start of each interval. A day can be partial or contain 23 or 25 hours. Retain the original run times and the confirmation clock. See `scripts/test_review_forecast_weather.py` for examples and failure cases.

## Later outcomes

Freeze the issue and exact windows before looking at later measurements. Record meter identity and units, valid coverage, curtailment, phase and missing observations. A station lux conversion is a light proxy with its own calibration. Compare it cautiously with horizontal radiation. Even an intact MPPT input series can be limited by storage or charge policy. Compare modeled capture and observed controller output separately with `scripts/review_pv_delivery.py`. An input match cannot establish forecast accuracy, physical calibration, energy availability or equipment authority.
