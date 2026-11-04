# Shared historical time-weighted features

S10 now has an explicit v3 `held_time_mean/v3` transform in the same
`build_features` entry point used by serving and dataset reconstruction.
It weights each sample by its supported elapsed time, rather than by the
frequency of sampling. A 60-degree reading held for 45 minutes followed by
80 degrees for 15 minutes yields 65 degrees; the sample mean would be 70.

The hold ends at the next observation, the original expiry, or the explicit
maximum hold bound, whichever is first. Missing observations interrupt the
previous hold. A bounded predecessor query covers the beginning of the window;
no value is extrapolated backwards. Windows are half-open and UTC elapsed
time is counted in integer microseconds, including across civil-time changes.
Incomplete coverage, competing originals at one clock, insufficient support
or mixed/unknown epochs leave the feature unavailable. Duplicate deliveries
and visible corrections retain their existing ledger semantics. Unknown
values are never replaced with zero.

The transform verifies original ledger identities and native units, preserves
event/availability/expiry clocks and knowledge cutoffs, and explicitly labels
its support as a source-validity-bounded hold. It is an estimated time mean,
not a measured interval mean. Source-estimate provenance is separate. V1 and
v2 transformation bodies and schemas remain unchanged; mixing registry
versions is refused. Exact serving-vector comparison uses the same v3 output.

Thirteen new behavior tests first failed for the absent transform. The initial
implementation exposed one test expecting a censored unit mismatch where the
existing original-fact reader correctly refuses unit rebinding; that test now
asserts refusal. The final suite passed 67 tests and 19 subtests, including
the new 15 weighted-feature cases plus affected features, episodes, learning,
demand and charge comparisons, under the existing 256/512 MiB, 24-task and
90-second resource profile. Evidence is retained in
`artifacts/shared-weighted-features-20261104.local/RED.xml`,
`GREEN_INITIAL.xml` and `GREEN.xml`.

This is source qualification, not a claim that a deployed model used v3
features or improved. Production remains on the verified 8cf4fde source with
its existing model, policy and schedules. Actual serving-vector integration,
remaining episode builders, experiments and full shared-state acceptance stay
open. A read-only retained-history reconstruction is the next qualification.


## Read-only original-history qualification

`HistoryStore(..., read_only=True)` now opens only an existing private ledger,
uses its existing shared lock and a SQLite `mode=ro` connection, and verifies
the same original/index binding. It creates no directories, tables or lock,
and refuses missing/corrupt indexes, incomplete schema and interrupted writes
without quarantine/rebuild. Append and rebuild are refused before mutation.
The default writer/recovery behavior remains unchanged. Eight new tests first
failed for the absent mode; 65 affected tests then passed. The final expanded
history/ingestion/feature/episode suite passed **77 tests and 11 subtests** in
1.40 seconds, under the same resource profile. This includes signed-power zero
and original-inventory bounds. Evidence: `READ_ONLY_RED.xml`,
`READ_ONLY_GREEN.xml` and `FINAL.xml`.

The strictly read-only live check used the confirmed 11:10:15 UTC issue and
its original snapshot. The ledger currently has seven energy fields and no
thermal fact fields; this is a binding/coverage gap, not evidence that the
existing thermal predictions or original temperature histories are absent.
The one-hour battery-terminal-power feature found **10 original facts**, with
**1,182.335 seconds supported and 2,417.665 seconds missing**. It correctly
returned null with `window_coverage_gap`. Reversing and replaying the exact
retained facts produced identical complete feature bytes and identity.
The report retains every original, query, registry and source-module pin.

`RETAINED_HISTORY_RECONSTRUCTION.json` is an as-known reconstruction, not an
as-served model vector or a new forecast. No model was fitted/executed, no
source clock renewed and no production history was repaired or written.
The selected native source remained 8cf4fde. Snapshot-cadence history alone
does not establish complete continuous thermal/electrical feature support;
remaining acquisition-owner binding, episode/serving integration and original
retention gates remain required.
