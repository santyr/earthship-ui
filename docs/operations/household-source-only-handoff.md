# Source-only physical-state handoff

This implements the source-level S02/S05/S08 handoff exposed by the real
2026-11-02 02:04:45 UTC mass-temperature gap. It does not close the full shared
state plan or claim production activation.

The existing native cycle still owns acquisition. With `--source-handoff-store`
explicitly configured, its existing `CycleSourceCollector` can collect once in
the original pre-issue opportunity even if the thermal parent fails. The
original exception/withdrawal remains authoritative. A missing geometry
preparation or an earlier admission failure can use the same frozen opportunity;
no second attempt or fresh deadline is granted. With the option absent, original
collection and publication behavior remains unchanged.

Acquired v8 source originals are retained in a separate private store with a
versioned source-only envelope and atomic disposable pointer. The legacy
`observation.json` cache and its completed-forecast contract are unchanged.
The store requires a resolved absolute path and has a 16 MiB default admission budget, a 10,000-entry bound, original
and pointer readback, disk reserve and private serialized updates. Original,
control, interrupted and unknown bytes are counted and retained. There is no
collection authority; a refusal preserves the old pointer and existing bytes.

The existing component worker, under its original worker lock, consumes this
store only when the same option and shared-state publication are selected. It
checks the externally selected native stage, deployment marker, exact physical
execution/decoder closure and immutable receipt replay before producing a typed
snapshot. Declared missing temperature bindings are explicit nulls with reasons
and unknown native clocks; actual DC bus/PV controller/inverter points retain
their separate physical scopes. Original source timestamps and expiry are never
renewed. Expiry is evaluated at the current physical snapshot's assessment time.

A scoped shared intake lease prevents a cooperating producer from replacing the
input pointer through source decoding, history indexing and the state commit.
The existing shared-state predecessor check refuses a racing older writer. The
lease is released before observational HTTP projection. These tests qualify this
intake's lease only, not all owners or global retention/reader-lifecycle gates.

A still-valid preceding forecast is copied exactly, including bundle/product IDs,
input snapshot, origin and expiry. An expired forecast is omitted from the new
state but remains in its immutable previous state. No model, provider acquisition,
advice evaluator or component fit runs on this path. It creates no new calibrated
forecast receipt or multiday candidate and grants no equipment authority. Its
private result reports `source_state_published` and a source-only shared-state
publication. Missing physical evidence cannot become zero or a confirmed action.

## Verification and limits

Evidence is retained at
`artifacts/shared-source-handoff-20261102.local/qualification-20261102T030547Z`.
The exact previous cycle source reproduces two opted-in acquisition regressions.
The final 254 tests passed in 22.88 seconds under the existing 256–768 MiB,
24-task, 90-second backend runner. Coverage includes the synthetic complete
failure-to-original-retention-to-same-writer flow, actual decoder byte checks,
unknown mass versus retained power, unchanged forecast identity/expiry, expired
field/forecast behavior, original retention, late quota refusal, damaged/racing
pointers, changed source marker, predecessor race, intake lease and its release
before projection, plus existing cycle/native serving/deployment/resource paths.

The full-flow fixture uses actual physical decoder source hashes and replay but
synthetic measurements/configuration and a stubbed external native model-stage
admission boundary. Geometry admission tests are routing fixtures. Neither is a
real installed thermal failure, physical sensor qualification or new model fit.
Initial fixture constructor/input-envelope errors were corrected without
weakening production validation; pre-change regression reproduction and multiple
final checks are retained separately.

A read-only check of the latest genuine retained native sources at 03:22:02 UTC
verified the current selected stage and found seven differences across the
71-file physical decoder closure: ownership metadata, battery/energy outcomes,
model snapshot, resources, typed fields and the snapshot entrypoint. The candidate
refuses that mismatch. Both production services were confirmed to have the new
option absent. No production source, model, configuration, device, cache or
service selection was changed by this work.

Before activation, qualify matching source execution or original-producer replay
using its pinned interpreter; do not relax the equality guard. Then cold-package
both sides, prove genuine-input private operation, preserve source retention and
recurring-family selection, prepare the additional trigger on the same writer,
and complete normal activation/recovery/consumer observations. The original
receipt guard remains mandatory. Independent model/product migrations and every
remaining S00–S22 requirement remain open.
