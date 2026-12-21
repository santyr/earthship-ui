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
nominal capacity and storage assumptions fixed. Require both scores under
the original meter coverage policy. Apply measured energy only for the
covered time. For any gap keep the original mean AC load and report its
duration and energy separately. Pass the combined hourly mean through
the same storage integrator. Never scale the measurement to fill a gap.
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

## Retained HOME reports

For a retained forecast whose runtime differs from the scorer, use
`diagnose_retained_load_error` with the original report, forecast receipt
and private scratch under the report's original dispatcher. This verifies
the archived forecast in its own runtime, reproduces the original score
and checks the receipt digest before reading PV or load. A direct replay
of a newer forecast with the older scoring code can correctly refuse it.

On December 21 the eight most recently modified reports in a frozen HOME
index provided 48 horizon rows. Eight first-hour AC scores were excluded
by availability and 22 rows were immature. Eighteen paired rows covered
14 distinct targets. Every paired hour had a 0.180–0.219 second gap.
Requiring exactly 3,600 seconds would have discarded every pair.

Mean absolute charge error was 1.14936 percentage points as issued and
1.14895 with measured final-hour load. These overlapping rows were selected
by report update time and inspected while developing the coverage rule.
They cannot demonstrate forecast improvement or a response to advice.
The index, selected keys, scripts and replay results remain private in
`artifacts/load-actual-20261221`. No archived scores were updated.
