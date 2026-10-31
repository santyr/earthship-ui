# Selected component numerical graph

The actual `household_component_energy.project` path now invokes the common
forecast graph for its existing selected native-component PV and nominal storage
kernels. Six nodes retain the selected component window, raw/calibrated steps,
constant-load storage, profiled storage and raw comparison. Receipt fields,
physics, nominal capacities and qualification flags remain unchanged.

One verified `ComponentOwner` owns one bounded numerical cache. Runtime/profile,
configuration/model and publication-deadline checks continue before/after graph
evaluation and on cache hits. Graph and adapter source files join the exact
reviewed runtime manifest. A load or bank change invalidates storage dependents;
it does not recalculate identical PV. Metadata-only storage evidence changes do
not rerun the numerical kernels. Independent replay uses a fresh owner/cache.

Thirty-eight affected graph, owner, worker and receipt checks passed. A private
rehearsal reconstructed the retained 2026-10-31T20:40:15Z inputs through their
original producer. Native forcing and the entire component output matched
exactly; both old/new output hashes were
`35eb33e6859eaa4ea1e5af94f28f38a82deb7b0f2935a9a36096283a54e64cee`.
Repeated evaluation left all six cache entries unchanged. The rehearsal changed
only a private profile clone's runtime pin and published nothing.

The first attempt to restore the old retained context through the changed
adapter refused its fingerprint mismatch. Original custody was preserved. The
successful comparison prepared a new context through the original pinned
producer, verified that its complete numerical inputs matched the old context,
then compared new numerical output against the original published receipt.
This is source parity, not prospective model skill or action-effect evidence.

This is an actual selected-kernel consolidation slice. Independent native
weather/thermal, load-profile and daily-PV computation still require migration.
No producer retirement or full S07 acceptance follows from this change.

## Immutable deployment and natural verification

Source `4f6595e0fed3bd4dda5ae57fbc9d6decf5342448` is installed at
`artifacts/shared-selected-graph-20261031.local/release-4f6595e0fed3`.
The existing calibrated-energy worker selects that source, keeping its model,
physical configuration, schedule, 256–768 MiB admission, 24-task/90-second job
budget and watcher. The UI remains on `release-1ab31ce577ed` without restart.
The reviewed profile changes only `runtime_sha256`; the complete runtime delta
is the graph/adapter, component energy module and component runtime owner.

The retained-producer registry now contains 24 entries, with the current source
first and every prior entry retained in its previous relative order. Source and
interpreter pins remain explicit. The guarded `rollback.sh` restores the prior
c2be1dc worker selection and preserves emitted originals, history and replay
registrations. An actual previous-selection/restoration rehearsal passed with
identical shared-state bytes. Original dirty checkout HEAD, status bytes and
index were verified unchanged.

The naturally scheduled 20:50:15 UTC issue published nine products successfully.
Shared SoC matches the confirmed component receipt exactly; summed PV matches
within 1e-9 kWh. History retained 20 events and the HTTP 200 response matched the
committed state identity. The normal downstream score job completed successfully
at 20:51:12 UTC with a fresh 20:51:11 report, without changing scorer source,
schedule or limits. This proves natural publication and downstream operation,
not new prospective accuracy or sustained resource qualification.

Private source manifests, runtime/profile comparison, exact unit definitions,
registry originals, parity results, rollback rehearsal and natural readback are
retained in `artifacts/shared-selected-graph-20261031.local/`. The first live
verifier looked for PV status at the state rather than forecast-bundle level;
the corrected read-only verifier checked the already-completed publication.
The worker was not restarted to repair that verifier.

## Native energy and learned-load source integration

The next source revision routes the actual native cycle's raw PV/current-flow/
constant-storage receipt and its admitted hourly-load/profiled-storage receipt
through `forecast_compute`. It moves the existing load calculation where it is
already performed; the selected component worker still consumes that frozen
load product. It does not add another load forecast calculation there.

The raw graph keys flow and storage nodes on consumed energy fields and policy,
and PV on numerical weather/geometry inputs. Current snapshot/weather lineage is
rebound after cache lookup and rehashed, so cached numbers do not retain an old
wrapper identity. Eligibility clocks are still checked before cache access.
An unrelated thermal-room view change reuses PV, flow and storage kernels; a
bank change reuses the learned load and changes dependent storage. Cold replay
uses an independent cache, and native coordinator resource guards are forwarded
to the graph. The exact profile runtime includes both shared graph modules.

Source verification passed 33 native graph/cycle/energy/load/replay checks. A
bounded read-only rehearsal of the 20:55:15 UTC retained production issue matched
all five original outputs exactly: raw PV, current flows, constant storage,
learned load and profiled storage. `scripts/rehearse-household-native-graph.py`
reproduces this comparison and retains tested runtime manifests with immutable
private evidence. This integration is not yet selected in the native producer;
the installed component graph remains source `4f6595e`. Weather/thermal,
extended daily PV, cross-receipt production cache ownership, consumer migrations
and retirement remain separate full-plan work.

Final source verification also passed 22 downstream profiled-reader, scorer,
outcome and component-file tests, for 55 affected checks across the two bounded
runs. The reusable parity CLI repeated the five exact comparisons against the
21:00:15 UTC issue in 0.624 seconds. Its immutable private evidence ID is
`e2749f82d22a1834fc971d4fc821db9fd307ebfbdeb79d05c0135676f4213382`,
retained at `reports/shared-state-learning/native-graph-final-parity.json`.
No native producer activation is claimed by these checks.
