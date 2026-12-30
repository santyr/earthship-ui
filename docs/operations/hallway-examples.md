# Hallway examples from original forecasts

The deployed hallway fit uses a measured wall temperature at the start of a training window and weather at the start of each five-minute interval. The forecast uses a reconstructed wall temperature and end-of-interval weather. The [origin comparison](hallway-origin-comparison.md) measures these differences separately.

Use `scripts/hallway_issue_examples.py` to build one set of training examples with the same inputs as an issued forecast. This is a separate offline evaluation path. It does not change the running learner, coefficients, schedule, stored originals or permissions.

## Caller responsibilities

1. Open a confirmed original through the existing state and forecast readers. Verify the release, model, input and geometry identities. Carry the state, bundle, model and acquisition references into the dataset manifest. Read the exact origin, confirmation and validity clocks from those records. Use elapsed time for the leads.
2. Supply the original weather-only `NativeHallway`, temperature proof, sensor epochs, initial air and mass pair, conditioned 288-step weather tuple and all 24 published hourly pairs. Keep the original geometry. Substituting later observed weather would turn this into a retrospective physical analysis.
3. Read the target receipts independently through the native temperature receiver and retain the evidence. Key the target dictionary by aware endpoint datetimes at 1, 3, 6, 9, 12, 18 and 24 elapsed hours. Use separate `air` and `mass` records. A missing role has value `None`. Omit a completely absent pair. Pass the cutoff at which this particular dataset is allowed to see outcomes. Retrospectively collected originals and training runs need separate availability records.

## Checks and interpretation

The helper reopens the receiver grid with the same observer as serving. It rejects a direct wall substitution, a mismatched forcing sequence or a published trajectory that fails exact replay. It uses the native hourly transform and checks all end-of-hour responses without rounding the issue to a clock boundary. No measured target contributes to those features.

The return value includes a feature identity, the eligible native example tuples and explicit exclusions. Joining later, valid temperature labels leaves the original feature identity unchanged. A supported example contains the origin time, initial air and reconstructed mass temperatures, the original hourly forcing prefix and a pair of measured endpoint temperatures. The wall reading remains a proxy. An invalid receipt or a changed stream or sensor epoch invalidates the comparison. Missing data withholds that lead. A forecast endpoint cannot replace a measurement.

Keep all leads from one issue together. Hold out whole subsequent episodes, exclude overlapping labels and check sensor epochs before comparing models. Reproducing a forecast establishes input alignment. A new fit still needs support, prospective comparisons and a separate release decision.

For a disposable checkout with the existing interpreter, run

```sh
PYTHONPATH=openhab/scripts:scripts python3 -B -m pytest -p no:cacheprovider -q \
  scripts/test_hallway_issue_examples.py scripts/test_hallway_alignment.py \
  scripts/test_hallway_weather_replay.py openhab/scripts/test_native_hallway.py \
  openhab/scripts/test_hallway_curves.py
```
