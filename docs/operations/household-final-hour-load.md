# How measured load changes the final hour of a storage replay

Use `household.load_conditioned_outcomes.diagnose_load_error` offline with an
original multiday outcome and the same candidate, state, load source, forecast
runtime ID, outcome runtime manifest and optional frozen forecast snapshot as
`replay_multiday_outcomes`. The caller must retain the original source and
runtime bindings. The function replays the entire receipt before computing
the diagnostic. Each row preserves the original pair, including unscored
observations. The score and candidate IDs identify the source of the result.

The AC measurement at six hours covers only hour six. Start that hour at
the original five-hour modeled charge. Keep the selected PV intervals,
nominal capacity and storage assumptions fixed. Substitute the measured
hourly mean AC load using the same storage integrator. Require both scores
and 3,600 seconds of AC coverage. Do not extrapolate from a partial hour.
The result is retrospective and unavailable at forecast issue time.

A positive load error means the household drew less than expected. A
negative charge error means reported charge ended higher than expected.
Both errors use prediction minus observation. Charge error is in percentage
points. The conditioned error cannot replace an issued error or identify a
change in battery capacity. It can reflect timing within the hour, errors
in PV or earlier load, and other unmodeled behavior.

## Advice response fixture

Run `pytest openhab/scripts/test_household_load_conditioned_outcomes.py`
in the supported backend environment. The synthetic resident reports
deferring a discretionary load. The inverter records 0.1 kWh against the
original 0.4 kWh assumption. The operator record links to the fixture
recommendation and stays invisible until captured. An undo preserves the
earlier entry. Neither record establishes a physical action, the reason
for the measured change or what would have happened without the advice.

No operator records are required to replay the meter data. Keep journal
correlation separate and require matching recommendation identity before
describing a response. This offline check adds no writer, schedule, live
journal import, promotion decision or equipment authority.
