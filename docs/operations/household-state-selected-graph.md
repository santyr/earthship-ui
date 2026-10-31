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
