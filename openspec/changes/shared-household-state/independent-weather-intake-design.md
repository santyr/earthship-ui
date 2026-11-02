# Independent weather preparation with frozen inputs

Revision-4 S06–S08 and Q06/Q07/Q12/Q28 require weather to remain independently
available when thermal preparation cannot run. The installed source-only route
advances facts and preserves a still-valid preceding forecast; it does not yet
make a new numerical release. The retained 07:50 UTC geometry-deferred event
proves that route only. It does not prove sensor failure or independent fresh
weather publication.

The new source interface separates the existing `CycleWeather` preparation from
its completed thermal-plan adapter. `capture_inputs` accepts the already-selected
native weather capsule and already-acquired origin temperature context, selected
snapshot and source-receipt references. It freezes the original near/extended
provider, the at-most-two source originals, exact selected model/admission and
configuration/gate/runtime references. Capture and validation must finish before
the issue. No fitted model or physical collector runs during capture. The
capsule retains the original acquisition cutoff; a later clock cannot establish
an earlier capture.

`prepare_inputs` accepts only this frozen capsule during the existing 85-second
publication opportunity. It independently rederives the provider from the frozen
originals and passes a fixed source reader into the existing registered-model
owner. It performs no archive selection, archive read, sensor acquisition,
fitting or thermal preparation. Registered model/admission checks remain active.
Missing temperature context produces the existing explicit raw temperature
fallback while independently supported wind predictions remain available.
Changing authority is a refusal, not permission to substitute newer models.

One `CycleWeather` instance has one capture and one preparation. Repeated calls
return detached copies with their original numerical preparation and clocks.
This local reuse does not by itself prove persistent cross-process numerical
deduplication; the existing writer's retained selection/publication keys must
provide that gate when integrated. The private capsule uses the existing 16-MiB
weather-original byte bound; the 1-MiB native source-handoff limit is unchanged.
The larger capsule must not simply be embedded into that handoff.

The existing `prepare(record)` method retains its operational behavior. These
new methods are not a service, provider, model promotion, publisher or API
inference path. `prepare_inputs` returns identified private preparation, never a
publication or physical-delivery receipt.

Remaining integration must retain the capsule under the existing owner and
quota before consuming it, bind its actual original input snapshot and source
receipt, add compatible weather-original custody/replay, publish one partial
bundle and confirm its actual readback. A source-only update must stay fast and
independent of numerical preparation. An expired or absent pre-issue capsule
cannot be reconstructed from later mutable pointers and called as-issued.
The existing writer/cadence/locks and all source, memory, deadline and equipment
boundaries remain in force. A geometry-unavailable domain does not automatically
establish that PV can run; each numerical product needs its actual dependencies.

Before deployment, cold-qualify the compatible publisher/configuration runtime
pins with the registered fitted artifacts unchanged, exercise retained original
replay and guard failure/recovery, prove ordinary partial-domain publication,
and complete the remaining full-plan acceptance. Do not close S08 or the full
plan from the new preparation API or synthetic tests.

## Retained input and original custody contracts

The next source implementation retains a frozen capsule as a generic immutable
weather blob in the existing shared store. It uses the publication lock, object
count and byte quota; it creates neither a forecast pointer nor another store.
Retention must finish before issue. Its versioned receipt records actual
readback time and file device/inode/size/mtime/ctime. File times must precede the
receipt and issue, and later reads must match the original file signature.
Publication refuses missing or changed retained inputs rather than creating
them after issue. A missed deadline may leave an uncommitted immutable original;
it never returns a successful receipt or authorizes collection of that original.

Private weather-original v2 replaces the thermal-plan reference with the source
receipt, exact typed input snapshot, frozen inputs and their retention receipt.
The typed snapshot is rederived from the original legacy interpretation with its
original known-at clock. Existing physical temperature fields keep their missing
physical event time. The local weather model can separately use the existing
receipt-based `OriginContext`, bound to the original native query, persistence
row, receiver metadata, hardware epoch and original acquisition completion.
Unused temperature context is not parsed to decide independent wind/weather
availability. Qualifying the actual original producer/decoder remains the
coordinator's gate, not a claim inferred from matching checksums.

Private storage capsule v3 permits the source-receipt, input-snapshot and whole
frozen-input blob references. The last reference reuses the pre-issue blob
literally. The old original v1 and storage v1/v2 paths remain supported. Archive
catalog/dependency resolution recognizes v3 and the same existing aggregate
bounds; numerical replay remains explicit and separate from custody validation.
The public state and forecast bundle schemas do not change.

Software checks publish a private geometry-unavailable weather-only bundle and
confirm its exact committed bytes through the existing publication mechanism.
That is not permission to mix old energy products into a new weather issue or
to declare independently capable PV unavailable. The actual coordinator must
compute every capable domain from the frozen dependency set, expose explicit
missing-dependency status, preserve the earlier archived issue, and continue
fast source-only updates independently of numerical work. Cold packaging,
compatible selected configuration, genuine-input qualification, recovery and
ordinary operation remain separate, unfinished gates.
