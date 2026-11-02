# Independent energy input qualification

The independent coordinator must compute capable energy products when thermal
preparation fails. A weather-only release cannot establish that requirement when
the original power observations, demand profile and PV geometry remain usable.
This source change supplies the energy interpretation and numerical adapter;
the running coordinator still uses its previously selected release.

`bind_independent_energy_snapshot` interprets the retained power receipt and
original bank/topology configuration without requiring a thermal prediction or
executing a decoder. The private v8 snapshot binds both original identities,
rechecks field availability at issue and preserves original observation,
assessment and expiry clocks. It uses the same bank/topology/load transform as
the existing thermal-bound path. Source producer and decoder qualification
remains an explicit coordinator prerequisite; receipt hashes alone do not grant
that authority. Public HouseholdState and ForecastBundle schemas are unchanged.

`project_independent_inputs` uses the selected ComponentOwner, existing native
component conversion, admitted AC demand profile, selected PV projection and
original nominal-storage integrators. It neither fits nor collects inputs. It
binds one original issue even when geometry is unavailable, checks the existing
85-second publication opportunity and verifies owner/source guards around
computation and cached results. Demand projections reuse the original assessed
clock when a new snapshot wrapper consumes the same numerical dependencies.
The composition clock is named `assembled_at`, not a renewed model clock.

Missing geometry leaves supported demand available. Missing, unsupported or
invalid demand leaves supported PV available. Storage selects the profiled-load
hypothesis; the constant-load diagnostic is not silently promoted. Original
model expiry still produces the selected kernel's explicit raw-component
fallback. No capacity, usable-energy, physical-calibration or action-effect
qualification is added.

Three bounded test batches passed: 44 independent/legacy energy source and
power-flow checks in 40.30 seconds, 27 independent/legacy selected-component
checks in 13.50 seconds, and 46 original configuration/load-store checks in
1.33 seconds. They use synthetic observations and actual artifact/admission,
model-owner and numerical code, including three fully supported historical
load days retained through the existing 14-day store. Selected PV output and
profiled storage trajectories/totals match independent calls to the existing
kernels exactly. Earlier failed runs are retained: the new adapter initially
looked up `profile` at the wrong admitted-source nesting level; an older
component test fixture omitted the required explicit 24-hour horizon. The
adapter and fixture were corrected without weakening production contracts.

Evidence is retained under
`artifacts/shared-independent-coordinator-20261102.local/` in
`ENERGY_SNAPSHOT_FINAL.log`, `COMPONENT_AND_EXISTING_FINAL_2.log` and
`CONFIG_LOAD_FINAL.log`, alongside original iteration logs. All runs used the
existing 256–768 MiB, 24-task, 90-second resource admission.

Remaining work includes binding these private outputs to the common public
snapshot and partial bundle, pre-issue capture/retention of all selected source
and geometry authority, source-decoder qualification, the existing sole-writer
and cadence integration, compatible cold packages/configurations, actual
fault/recovery and ordinary operation. The existing component receipt path
still aborts its emission on a numerical kernel refusal; source/deadline guard
refusals must never be converted to domain unavailability while implementing
coordinator fault isolation. No deployment or full S00–S22/Q01–Q34/G0–G7
acceptance is established by these software tests.
