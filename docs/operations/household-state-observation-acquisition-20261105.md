# Fresh observation mode in the existing component worker

## Implemented source route

The existing `component_household_worker.py` has an explicit
`--shared-observations` mode. It requires published common-state ownership and
an immutable source revision, and refuses mixed forecast capture/preparation or
extended-model invocations. Its default mode is unchanged. The existing profile
arguments remain part of the CLI; this mode performs no profile/model evaluation.

The route holds the same `state/worker.lock` as the other worker modes. It reads
the current native selection through the existing selection reader, verifies the
selected stage, and guards that selection through acquisition/publication and
optional projection delivery. The capture helper checks the selected deployment
digest and its exact cycle digest and pins deployment/cycle/settings bytes and
custody throughout the opportunity.

`CycleSourceCollector.collect_observations` reuses the existing original physical
collector with no forecast issue or artificial future clock. Native receipts,
charger context and read-only persistence queries retain their original parsers,
cutoffs, clocks, expiry, explicit epochs and missing-field behavior. Owner epoch
bindings are checked before/after collection. Private source configuration,
registries and decoder manifests retain their existing consistency checks.
Measured-weather collection, AC-load forecast reads and rule/control policy
context collection are omitted from this physical-only acquisition. Historical
forecast acquisition still uses the original issue-bound call and result schema.

Acquisition, including configuration reads, collector initialization and final
collection custody checks, shares the existing ten-second observation alarm and
monotonic deadline. Capsule preparation/retention, history/advice refresh and
common publication remain inside the existing 80-second worker opportunity and
ordinary resource/source guards. No resource limits or admission policy changed.

The route captures its publication predecessor before acquisition, prepares and
retains exact originals, and invokes the qualified observation-consumption step.
Publication remains a common-owner CAS. A competing predecessor refuses this
attempt; it cannot rebase original observations or discard a winning root.
Source/configuration/decoder refusals also prevent exposure. The route does not
read, consume or acknowledge common forecast dispatch or the legacy observation
cache. Optional OpenHAB projection uses the existing committed-state transport;
delivery failure is reported separately from a committed root.

## Software qualification

**174 distinct checks pass**: 118 original collector/worker and new-mode cases,
plus 56 retained-physical/common-capture/deadline regressions. The 23 new cases
cover mode boundaries, original acquisition, worker exclusion, native selection,
cycle/deployment binding, configuration/decoder changes, resource/deadline
refusals, changed predecessors and post-publication projection refusal. The
initial 36-pass/one-failure run exposed a duplicate guard keyword in the test
fixture; the fixture was corrected without weakening a production check.
Overlapping 114- and three-case runs are retained but not added to the total.

Tests use actual disposable archive/history/policy transactions and the original
collector, with fixture-bound database/HTTP responses, stage verification and
native selection. Acquisition fixture clocks are historical; publication uses
the actual filesystem clock, and all old physical fields remain unavailable.
They do not establish fresh live telemetry, executing production source,
operational dispatch, or natural cadence. Private logs/hashes are under
`artifacts/shared-observation-acquisition-20261105.local` in the main workspace.

## Remaining gates

The CLI route is source implemented, with no installed invocation or scheduler
change. Durable observation readiness/claiming/restart delivery and exact
post-failure original request selection remain open. A direct new invocation
acquires a new frame; it does not manufacture proof of an earlier invocation's
outcome. Existing retained-original recovery is a separate callable step.

Coupled observation/forecast scheduling must preserve the captured opportunity
and worker exclusion. Compatible forward/rollback source and archive closure,
cold packaging, actual-input qualification, explicit activation, reader/UI
continuity and natural bounded cadence remain open. The original full-plan
scientific, migration, lifecycle and operational acceptance gates remain open.
No live state/history, unit, timer, runtime selection, memory limit or equipment
was changed by this software qualification.
