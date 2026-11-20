# Conditional multiday energy graph, 2026-11-01

The shared state already selects PV beyond 24 hours, but its operational learned
load, captured-PV and nominal-storage trajectories end at 24 hours. This source
step adds the explicit 72-hour qualification path required by S18 through the
existing numerical DAG. It is not selected for production or exposed through an
HTTP request. Current 24-hour numerical owners, readers and model selection stay
in place. Thermal dynamics are not extended.

## Model and source contracts

`household_ac_load_model.project_load` defaults to its unchanged 24-hour v1 output.
An explicit 72-hour call produces v2 with the original model/training/expiry
clocks and `conditional_unvalidated_multiday_profile` qualification. It uses the
same observed daily-hour profile and elapsed-hour integration, including DST; no
new profile is fitted or selected. Unsupported horizons, including optional
120 hours, are refused. Model admission freshness is not a measured 72-hour skill
guarantee.

The existing profiled-storage integrator accepts either the complete original
24-hour load or the explicit 72-hour v2 load. It calls the existing one-hour
nominal kernel, carrying SoC and cumulative PV/capture/unaccepted/unserved energy
across every hour. The old v1 result is unchanged. The same 576-step bound remains.
No absorption/taper kernel, completion event or extra nominal capacity is added.

`household.multiday_energy.evaluate_multiday_energy` accepts one committed shared
state plus its original load profile/forecast and declared bank/topology context.
It validates the original profile, matches its model ID and first 24 hours to the
selected demand, SoC and captured-PV curves, and checks capacity, bank epoch, raw
source identity/availability and configuration windows across the whole horizon.
Configuration may legitimately have been collected before the issue; a false
clock-equality assumption was caught by real original-input qualification and
replaced with the required causal ordering, retaining every original timestamp.

The adapter reads only the selected PV intervals. It splits at elapsed load-hour
boundaries with explicit uniform-within-native-interval accounting, preserves
literal unsplit energy and refuses gaps, more-than-hourly aggregation and absent
future coverage. It neither repeats tomorrow's PV nor turns missing forecasts
into zero. Both numerical nodes use the existing DAG/cache. Original state,
snapshot, bundle, product, configuration and source identities remain attached.

Independent 24/48/72-hour summaries include the initial state, minimum/time, final
SoC and cumulative energy/unserved demand. An explicitly supplied cutoff is a
comparison threshold, not an approved live reserve policy or outlook color. Later
sun cannot erase an earlier crossing or unserved demand. The initial charger
context retains its original evidence and clocks; future phase is unknown.
Predictive, physical and action-effect qualification remain false/unestablished,
and promotion and automatic actuation remain disabled. Original expiry is never
renewed and is capped by the original profile deadline.

## Snapshot source-manifest correction

Broader verification reproduced an independent source-collection bug: the old
package-wide collector yields 131 entries on this tree, exceeding the existing
128-entry receipt bound. The collector now traverses literal household-package
imports from named snapshot/planning/validator roots without executing inspected
code. It retains transitive/relative/function-local imports, parent initializers,
cycles and the explicitly supported optional sensor-observation extension. Fixed
external/native validators remain separate and unchanged. Unrelated archive and
scenario tools no longer invalidate the foundation snapshot.

The corrected measured-pipeline manifest fits the original bound. Tests retain
source-hash checks and the 129-entry refusal, and cover missing consumed files,
symlinks, bounds and non-execution. The optional sensor source remains an explicit
root after an existing regression correctly required it. This is a scoped literal
package-import closure, not proof of every dynamic import, external consumer, OS
file or full producer-retirement gate. Historical source packages are untouched.

## Qualification and custody

The final relevant candidate/receipt/worker/projection suite passes 161 tests; the
foundation capture/power/weather/replay suite separately passes 104. Both run
under the original 256–768 MiB, 24-task/90-second managed profile. Earlier failures
are retained: the 131-entry manifest and the omitted optional sensor source were
corrected without increasing limits or weakening digest validation. No frontend
code changed and no UI build/deployment is claimed.

The accepted genuine original issue is 2026-11-01T20:55:15 UTC, published at
20:56:11.844768 UTC. At 20:59:20 UTC the candidate consumed that exact immutable
state and its selected component/load/configuration originals, preserving all
seven source files. Its first 24 hours agree with the selected operational
forecast; it emits 72 load/storage points using two numerical cache entries.
The 0.44-second qualification retains 166 project/companion/interpreter/timezone
pins and literal copies of the project/companion sources.

An independent cold replay at 21:00:20 UTC imports only those retained project and
companion sources, uses a new numerical cache and reproduces the complete
canonical candidate bytes and original clocks exactly. Interpreter and Denver
timezone files are pinned at their original retained-environment paths; this is
not a complete OS/distribution replay claim. No provider collection, database
write, live fit, model selection or equipment action occurred.

Private evidence: `artifacts/shared-multiday-energy-20261101.local/LATEST.json`
points to the accepted original qualification. That directory contains
`STATE.json`, `LOAD_SOURCE.json`, `CANDIDATE.json`, `RUNTIME.json`, `runtime-source/`,
`VERIFICATION.json`, the qualifier, `COLD_REPLAY.json` and its independent tool.
The same parent retains both final test logs and the refused/earlier qualifications
without substituting later weather into their frozen inputs.

## Remaining S18 and release work

The path remains an unselected numerical candidate. Versioned consumer support,
cycle/receipt/source-registry integration, matured horizon-specific outcome/error
reporting, chronological storm/charge comparisons and the promotion/rollback gates
remain. Seventy-two-hour energy must never imply 72-hour thermal or action-effect
support. There is no qualified taper/completion model to carry forward; the
software fixtures demonstrate nominal state continuity and explicit absence of
that effect, not physical taper accuracy. These checks do not finish the full
shared-state plan or establish winter autonomy.

## November 20 dated outcome evaluation

The 06:32 UTC index held 216 prospective candidate forecasts from 17 Denver
issue dates and 20 cohorts. All 216 cold candidate replays matched the dated
originals. Reassessing their original observations with the corrected meter
lookup recovered eligible AC load scores while preserving every battery score.
Independent verification recalculated covered-hour load errors from native
packets and checked the trajectory summaries. The index, per-cohort results,
status transitions and excluded observations are in
`artifacts/multiday-meter-scoring-20261120.local/verified-complete.json`.

| Lead | Scored load hours | Load MAE, kWh | Scored SoC endpoints | SoC MAE, percentage points | Hold-initial-SoC MAE, points |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 h | 0 | — | 215 | 0.480 | 1.377 |
| 6 h | 207 | 0.0425 | 211 | 0.959 | 7.237 |
| 12 h | 204 | 0.0457 | 207 | 1.134 | 10.232 |
| 24 h | 199 | 0.0529 | 202 | 1.487 | 1.188 |
| 48 h | 174 | 0.0564 | 176 | 1.674 | 1.568 |
| 72 h | 153 | 0.0605 | 155 | 1.620 | 1.555 |

Load measures the covered part of the hour ending at each lead. The first
hour began before candidate availability. Origins overlap, and summary means
describe this index. Holding initial SoC had lower mean absolute error at
24, 48 and 72 hours. No modeled trajectory fell to 10%, and every scored
24/48/72-hour measured endpoint was above 10%. The observations cannot
establish missed-crossing or false-warning rates between those endpoints.
Long-horizon SoC promotion remains unsupported.

All original receipts left their cutoff argument unspecified. New receipt
preparation now records the owner-reported 10% inverter cutoff as the
comparison threshold. The original cutoff argument remains authoritative
during replay. The change leaves the storage integrator's nominal-energy
and unmet-demand assumptions intact. It has been verified in source only.
