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

Remaining work includes live binding of these private outputs to the common
public snapshot and partial bundle, pre-issue capture/retention of all selected source
and geometry authority, source-decoder qualification, the existing sole-writer
and cadence integration, compatible cold packages/configurations, actual
fault/recovery and ordinary operation. The existing component receipt path
still aborts its emission on a numerical kernel refusal; source/deadline guard
refusals must never be converted to domain unavailability while implementing
coordinator fault isolation. No deployment or full S00–S22/Q01–Q34/G0–G7
acceptance is established by these software tests.

## Common bundle composition

`bundle_from_independent_energy` now composes identified independent energy
results into the existing public bundle contract. It rederives the public typed
snapshot from the same original power receipt, preserves its source time and
knowledge cutoff, and binds the private bank/topology interpretation through
feature and configuration identities. A completed thermal plan is unnecessary.
The composer neither runs numerical models nor validates a producer by hash
alone; those remain responsibilities of the selected coordinator and retained
original replay. Public bundle/state schemas and the 512-KiB limit are unchanged.

Available PV, remaining-day PV, demand, nominal SoC and captured-PV products
retain the established targets, physical scopes, units and interval semantics.
Only the selected profiled-storage hypothesis supplies SoC and captured PV.
Weather joins the same input snapshot and issue only when its original native
forecast parent matches. Missing thermal preparation is explicit; no old-issue
energy product is mixed into a fresh weather bundle.

The energy adapter retains first numerical completion clocks in the existing
owner's bounded lifetime, independently of a later composition clock. Reused
numerics keep those clocks while new product lineage can identify a new wrapper.
PV expiry is capped by the selected fitted artifact when calibration is applied;
demand and storage retain the original demand-model expiry. A product that
expires before publication is withheld independently, without erasing valid
weather or renewing the original issue/deadline.

Source checks passed in three batches: 25 independent adapter/bundle cases in
15.79 seconds, eight legacy cycle cases in 13.51 seconds, and 28 existing selected
weather/component cases plus 14 subtests in 11.58 seconds. Literal generated
Python states were also accepted by selected UI revision
`de742965229b57022afcf29a0f9fa210173bdb4e`: a five-product energy state (75,907
bytes) and a two-product PV state with ten weather dates (108,964 bytes). Both
honored product expiry and preserved their original bytes. This directly checks
the selected parser/selectors at the synthetic original clocks; it is not a
browser, genuine source, private numerical-original custody, installed package,
live publication or physical qualification claim.

Evidence is `COMMON_BUNDLE_FINAL_2.log`, `COMMON_BUNDLE_LEGACY_CYCLE.log`,
`COMMON_BUNDLE_LEGACY_WEATHER_COMPONENT.log`, `COMMON_UI_FIXTURES.log` and
`COMMON_UI_VERIFICATION.json` under the same private artifact directory.
Pre-issue energy/geometry custody, actual decoder qualification, complete
numerical-original replay, live numerical domain failure isolation, sole-owner/cadence
wiring, cold compatibility and genuine fault/recovery/ordinary-operation gates
remain open. No production selector, service, model or equipment state was
changed by this source qualification.

## Independent numerical fault isolation

The independent energy adapter now consumes the per-node results of the same
selected component graph. A PV kernel failure withholds PV and storage while
retaining supported demand. A demand failure withholds demand and selected
storage while retaining PV. A profiled-storage failure leaves PV and demand
available; it never promotes the constant-load diagnostic. Constant-load or
uncalibrated-storage diagnostic failures preserve valid selected storage. The
existing complete component receipt API still refuses any numerical failure.
Both APIs use the same graph, model selections, kernels and bounded numerical
cache; the partial adapter adds no inference service or alternate model.

ComponentOwner now retains the first verification refusal for its publication
opportunity. This matters when verification happens inside a numerical callback:
a one-shot guard failure must not become ordinary model unavailability when a
later guard call happens to succeed. The original exception instance and class
are preserved, no failed result enters the numerical cache, and the refused
owner cannot resume publication. A newly constructed, independently verified
owner can recover after the original configuration is restored. Source/profile,
deadline and resource checks remain active for partial and cached results.

The isolated regression with this latch deliberately disabled reproduced two
incorrect partial results: neither the injected ValueError nor ArithmeticError
escaped. The corrected adapter rejects both with their original exception
identity. This is a synthetic regression of the new partial path, not evidence
of a previously deployed partial-publication failure.

Final checks passed: 34 independent energy/bundle cases in 23.16 seconds,
24 existing complete component/owner/cycle cases in 20.91 seconds, and 18
graph/native/thermal cases plus two subtests in 3.18 seconds. Evidence is
`DOMAIN_ISOLATION_FINAL.log`, `DOMAIN_ISOLATION_LEGACY.log`,
`DOMAIN_ISOLATION_GRAPH.log` and `DOMAIN_GUARD_WITHOUT_LATCH.log` under the
private artifact directory. Limits remain 256–768 MiB, 24 tasks and 90 seconds.
These checks establish source-level Q11 behavior for this adapter; actual
coordinator source closure, retained numerical replay, compatible packaging,
deployment and live fault/recovery gates remain open.

## Shared publication opportunity in the existing writer

The existing component writer now owns a `ForecastOpportunity` independently of
the PV fit. It supplies the source/resource guard, binds one original issue,
retains the first verification refusal and owns the bounded numerical cache.
Selected component owners use that same cache and guard. The existing
80-second caller budget and 85-second issue limit remain active. This is an
in-process coordinator context, with no acquisition, model-selection,
publication or equipment authority of its own.

The independent energy adapter can use this common opportunity when the PV
specialist is explicitly unavailable. A valid admitted AC demand profile still
produces the same demand product; PV/storage are explicitly unavailable rather
than selecting an unapproved raw fallback. With a selected PV owner, demand and
PV share the same cache, and the common guard remains active inside the PV
owner's numerical callbacks. An existing nonempty private cache cannot silently
be discarded when binding the common owner.

In the writer, a refusal during optional weather preparation now survives the
optional adapter's exception handling and is rechecked before any subsequent
state assembly or numerical work. Ordinary local weather preparation failures
still preserve the established publication behavior. Original source-only
handoffs retain their no-inference behavior and existing leases/expiry rules.

Source verification passed 41 common-opportunity/independent energy/bundle
cases in 29.11 seconds, all 35 writer publication/retention cases in 0.87 seconds,
and 32 source-handoff/graph cases plus two subtests in 2.63 seconds. An initial
writer regression exposed state assembly occurring before the refused
opportunity was rechecked; the explicit recheck corrects that ordering. The
original failure is retained in `COMMON_OPPORTUNITY_WORKER.log`; final evidence
is `COMMON_OPPORTUNITY_FINAL.log`, `COMMON_OPPORTUNITY_WORKER_FINAL.log` and
`COMMON_OPPORTUNITY_HANDOFF_GRAPH.log` under the private artifact directory.
All runs retain the existing 256–768 MiB, 24-task, 90-second admission.

This wires the common guard/cache into the source of the existing writer; it
does not yet wire independent numerical publication from source-only intake.
That path still needs pre-issue weather/geometry/model authority capture,
qualified original decoder replay, numerical custody, the partial publication
transaction, compatible cold packages and genuine runtime/recovery evidence.
The selected production releases remain unchanged, and the full plan remains
incomplete.

The next source checkpoint adds the existing writer's pre-issue capture phase
without enabling numerical publication. See
[Pre-issue forecast intake capture](household-preissue-intake-capture.md) for the
original-byte/clock contract, tests and remaining integration gates.
