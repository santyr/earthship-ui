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
