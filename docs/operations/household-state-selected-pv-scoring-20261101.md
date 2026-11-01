# Selected PV scoring handoff inputs

The subsequent scheduled source selection and UI/timer rollout are recorded in
`household-state-shared-daily-scorer-20261101.md`. The source-only observations
below retain their original scope; they are not natural operational scores.

The daily scorer currently evaluates confirmed independent daily publications.
Those historical populations and their original emissions cannot be replaced by
the newest shared-state pointer. The source-only adapter in
`household/state_pv_scoring.py` prepares a distinct selected-interval population
for the existing scorer's migration, without acquiring power, running a model,
publishing predictions or modifying historical scores.

`selected_pv_scoring_inputs` validates an original state at its own publication
time, requires publication before the outcome hour, and requires that its PV
product was applicable and unexpired then. Expiry at later scoring time does not
erase a legitimately issued forecast. State, current and forecast-input snapshot,
bundle, scenario, product, model, calendar projection and original clock identities
remain explicit. Callers still must obtain that original from the committed
archive and qualify its actual publication; a dictionary alone proves neither.

The adapter extracts array DC potential only. It integrates exact declared
constant-power native steps, each no longer than five minutes, into the existing
scorer's UTC five-minute outcome bins. Each clipped contribution retains its
original native interval. This matters because actual issues occur at second 15,
whereas observation windows begin on whole hours. Missing support, coarse steps,
withdrawn/expired-at-publication products, corrupt roots and different physical
domains refuse admission. Neither missing energy nor unavailable raw-model
ablations become zero or a fabricated baseline.

Twenty-one new handoff and existing calendar checks passed in 0.62 seconds under
the unchanged managed 256–768 MiB/24-task/90-second backend admission. Cases cover
both November repeated UTC hours, original expiry, future-publication exclusion,
real second-15 clipping, energy conservation, domain errors and incomplete
horizons. The first test launch could not access the user bus in the filesystem
sandbox; it refused admission before testing. The same managed command with bus
access passed. No resource bound or guard was changed.

The retained actual 07:40:15 shared state was independently projected for
08:00, 16:00 and 19:00 UTC outcome hours. Each has twelve bins and twenty-four
clipped native contributions. Exact integrated energies are respectively 0,
0.34245712838149783 and 0.6340702058055322 kWh. Original bytes stayed unchanged.
These are original forecast inputs, not measured outcomes or accuracy results;
the hours had not matured at the check time. Evidence and the three exact input
objects are retained in `artifacts/shared-selected-pv-scoring-20261101.local/`.

The subsequent `read_confirmed_pv_scoring_inputs` reader binds an exact retained
state object to the existing full-root weather readback emission. That marker
pins all original state bytes, including PV; its weather scoring targets are
not reinterpreted as PV targets. Fixed original digest paths, private file and
directory metadata, root/bundle/clock/expiry bindings and final unchanged-source
checks are required. Missing confirmation, confirmation after the outcome or PV
expiry, unissued markers and input changes refuse admission. No new publication
or confirmation is manufactured. States without this existing readback evidence
remain outside this scoped adapter.

All 28 handoff/calendar checks passed in 0.75 seconds, including seven custody
admission/refusal checks. The actual retained root's original confirmation at
07:41:10.036810 UTC was read and validated for the 08:00 UTC hour, with twelve
bins. `CONFIRMED_ORIGINAL_INPUTS.json` and `ACTUAL_CUSTODY_VERIFICATION.json`
retain that qualification. The outcome hour was still in the future: this is
not an actual accuracy score, operational handoff or forecast reissuance.

Operational handoff remains open: bind as-issued sampling in the existing scorer,
retain the separate population in its
performance reader, qualify eligible controller-input proxy observations and
replay, package/select through the existing lifecycle, and observe normal scoring.
The independent daily producer also still owns required geometry and extended
daily outputs. It has not been disabled. Full-plan retirement and scientific
acceptance remain open.
