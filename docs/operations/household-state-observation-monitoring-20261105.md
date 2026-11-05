# Observation clock and epoch monitoring

The existing state-health audit preserves each registered field's source,
producer, source/hardware/mapping epochs, original observed/received/available/
expiry clocks, native maximum age, evidence kind and unit. It reports original
unavailability reasons, original validity expiry and native-age exhaustion
separately. No value, timestamp or expiry is rewritten. The preexisting health
schema and fields remain, with additive diagnostic fields.

Optional predecessor comparison requires the current state's exact preceding
state ID and adjacent generation. It validates both complete original states and
reports field additions/removals and source/producer/epoch changes. Unknown epochs
remain unknown. Without a baseline it explicitly reports `baseline_not_supplied`,
not an assertion that no changes occurred. Results contain identities and health
metadata, without copying physical field values.

Registered-field availability counts describe only the fields present in that
committed snapshot. Empty inventories have a null fraction, not full coverage.
`qualified_prediction_coverage` remains null: this fraction is neither physical
sensor coverage nor scientific prediction coverage, and does not qualify a model.

## Existing read-only audit command

```sh
python openhab/scripts/household_state_audit.py \
  --state-health-store /home/sat/.local/state/household-intel/shared-state \
  --compare-preceding-state
```

Use the qualified interpreter, import environment and normal resource admission
launcher for operational inspection. The command reads the committed pointer and
the retained predecessor object, assesses at its actual current clock, then
rechecks the selected pointer before printing. Missing/corrupt originals or a
changed pointer refuse output. Without the comparison flag it does not acquire
the predecessor. Health, retention and shadow modes cannot be mixed. It creates
no archive files, acquires no inputs, runs no models and operates no services or
equipment. The optimistic pointer check is dated evidence, not a continuing lease.

## Source and real-input qualification

All 92 affected checks pass under existing measured 512–1024 MiB admission,
24 tasks and 90 seconds, preserving the 3-GiB host reserve, 6-GiB pool and no-swap
rule. Checks cover source expiry/max-age boundaries, missing clocks, all three
epoch dimensions, unknown epochs, adjacent-state refusal, additions/removals,
empty inventories, source immutability, CLI modes, corrupt/missing predecessors,
pointer changes and the existing archive/execution monitor paths.

A single read-only inspection completed at `2026-11-05T01:13:06.210991+00:00`:

- State: `c7d5d2b5a0e80397b31ab7b1bfa51dd296a4e57543a95f1b37fdf9cf8e737d6d`.
- Bundle: `a5831fbee7bc67cf5cdba427d0662b0e60dbefe03be73cf437c5c973091e7b89`.
- Exact predecessor: `968e149cd3ef7499209ac86dc7089a5a97060ca6f1d84670200b33c7aca39b0c`.
- Forecast original validity remained available; none of the nine registered
  snapshot fields remained available at that assessment clock.
- Six fields had expired original validity. Three thermal/weather temperature
  fields retained `native_observation_clock_unavailable`; their ages stayed null.
- The adjacent states showed no source/producer/epoch or field inventory changes.

This sample does not prove a live telemetry failure or missing newer Item state.
It establishes the age of fields in this particular committed snapshot. Fresh
physical read-model cadence and availability remain distinct from retained
forecast validity; extending observation expiry would conceal this distinction.
Further source/cadence investigation is required before full S02/S05 acceptance.

Private evidence is in `artifacts/shared-observation-monitoring-20261105.local/`:
`LIVE_HEALTH.json`, its diagnostic log, test logs and identified source/evidence
qualification. No production source selection, monitor timer or writer changed.
This source feature has not been installed into a periodic operational monitor.
Train/serve compatibility, model support, mature-outcome coverage/drift, API/queue/
deadline/resource integration, alarms and the remaining S20/full-plan gates stay
open. Monitoring cannot refit, promote, withdraw on an invented policy or grant
equipment authority.
