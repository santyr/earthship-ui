# Selected-interval calendar PV projection

The source-only calendar_pv_projection reader derives local-day summaries from
the validated committed state's selected potential_pv intervals. It preserves
state/snapshot/bundle/scenario/product identities, original issue, original
selected horizon and the earlier original bundle/product expiry. It performs
no acquisition, source/model selection, PV inference, publication or actuation.

Only array DC potential in kWh with interval-total semantics may use the
explicit uniform-within-native-step distribution of the retained PV kernel.
Other physical scopes, units, entities or temporal semantics are refused. A
boundary slice retains its native interval's proportional constant-power energy;
calendar totals use elapsed UTC durations between Denver local midnights.
This is conservation of selected model output, not measured-energy accuracy.

The issued local day is labeled remaining when the issue follows midnight.
Every requested date requires complete selected coverage from its original
requested start through local midnight before potential_kwh is available.
Partial supported energy is separately named covered_kwh with its exact clipped
intervals; it is never presented as a complete day. Unsupported future dates
retain null energy and explicit incomplete-coverage reasons. A future ten-day
calendar request does not create ten-day forecast support. Expiry or product
withdrawal removes all numeric coverage and totals while retaining original
identities/clocks. No reread rebases the issue onto the current time.

Thirty-one affected calendar/graph/projection/contract checks passed, followed
by four additional physical-scope/unit/entity/temporal refusal cases; the final
eleven-case calendar suite passed. Cases include 23-/25-hour DST days, actual
zero versus unavailable, cross-midnight conservation, incomplete future
coverage, held-state exact-boundary expiry, immutable input and corrupt-root
refusal. Existing numerical products and their contract versions are unchanged.

The actual 06:45:15 UTC committed state was checked read-only at 06:47:59 UTC.
All 3.328031657725502 kWh of selected potential equals covered calendar energy.
Denver's November 1 day lasts 90,000 seconds. The original 24-hour horizon ends
before that day's midnight, so no complete daily total is available. Missing
nighttime coverage is not guessed as zero, even when that seems plausible.
The original state remained byte-identical; original expiry is 07:00:15 UTC.
Evidence is artifacts/shared-calendar-pv-20261101.local/: ORIGINAL_STATE.json,
CALENDAR_PROJECTION.json and LIVE_READ_VERIFICATION.json. This is original
selected-output readback, not a newly published forecast or a physical test.

Operational reader integration, explicit extended coverage, original daily
publication/scoring handoff and geometry ownership remain required before daily
producer retirement. This source step does not close S18/S19/S21 or the full plan.
