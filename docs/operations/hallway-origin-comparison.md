# Comparing the hallway model with its original inputs

The serving code starts with the current hallway temperature and a wall-temperature estimate reconstructed from recent receiver evidence. The native training windows start with the direct wall measurement. The training code samples the weather at the beginning of each five-minute interval. The serving rollout uses the end of the interval. Changing both at once makes it difficult to determine which difference affected the result.

Use the offline helpers in `scripts/hallway_alignment.py` to measure the differences separately. They have no deployment entry point and perform no data acquisition.

1. Open one confirmed forecast with its original capture. Verify the original deployment, issue, sensor identities, geometry and model before comparison. Load the capture's original temperature proof, assessment time and fitted sensor epochs. Pass them to `observer(proof, assessed_at=..., sensor_epochs=...)`. The native validator reconstructs each stream. The wall history and current reading feed the same latent temperature function as serving. Reject a mismatched proof. A later observation from the same sensor cannot repair the original proof.
2. For a timing comparison, reuse the existing five-minute UTC table of hallway temperature, measured wall temperature, outdoor temperature, irradiance and sun-above-horizon indicator. Compare the native `hallway_curves.windows(table)` with `end_windows(table, guard=guard)`. The latter uses the twelve forcing steps ending at each hourly endpoint. Both use measured temperatures as labels. A missing forcing step prevents a window from crossing the gap.
3. Restrict paired errors to identical origins, horizons, epochs and qualified outcomes. Report exclusions as well as errors. Use the original forecast weather and solar geometry to reproduce a forecast. A replay using later weather observations measures physical response with hindsight. Keep that exercise separate from forecast scoring. A direct wall sensor is a proxy for stored building heat.
4. To compare alternatives, freeze the parameters, origin list, inclusion rules and analysis before joining future targets. Keep related hours together when estimating uncertainty and separate training from later episodes with overlapping targets. A reconstruction made after observations arrived must be identified as retrospective.

Run the focused tests from the repository root with the existing project interpreter in a disposable validation scope.

```sh
PYTHONPATH=scripts:openhab/scripts python3 -B -m pytest -p no:cacheprovider -q scripts/test_hallway_alignment.py scripts/test_hallway_weather_replay.py
```

The helper cannot select a model, infer a shade position, schedule an action or change a forecast. A better fit to historical observations by itself gives no evidence about future performance.

## Separating weather error from the building response

Use `compare_weather` in `scripts/hallway_weather_replay.py` with the original native model and its original solar geometry. Require one to 24 contiguous, fully measured hours. Independently verify that every measurement was available at the assessment clock. Preserve the original sensor and stream epochs and the exact bucket-to-forecast time offset in the evidence. Reject an incomplete window. Keep the evaluation horizon fixed for every path.

First reproduce the issued hourly air and wall trajectory to exact equality. Hold initial conditions and model coefficients fixed. Compare the issued path with three retrospective replays using observed outdoor temperature, the observed local light series, and both inputs together. Report paired error and hourly peak on the same measured targets. Residuals can also include measurement error, model error and unobserved disturbances. This exercise cannot isolate a physical cause, grant action authority or supply training labels for an intervention.

## What the light series measures

Record the light sensor, conversion, range and calibration status with the results. The `irradiance` comparison key names the model input. On HOME the OpenHAB Item `AmbientWeatherWS2902A_SolarRadiation` contains a station light proxy. The station ingestion code checks the supplied value against lux divided by 126.7, capped at 1,200 W/m² and rounded to two decimals. The console calibration is unknown. Keep these results separate from a calibrated irradiance measurement or any differently capped proxy. Differences between forecast light and this series can come from either source.
