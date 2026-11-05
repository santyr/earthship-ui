# Forecast completion with newer observation facts

## Source behavior

A forecast whose original capture is complete can now finish when qualified
observations advance during its numerical computation, provided no advisory
candidate has yet become durable. The publisher verifies a complete immutable
observation-only chain from its initial physical predecessor to the latest
frame, then assembles against that frame and its history. It preserves the
already computed forecast, original model inputs, origin, availability and
expiry. Advice uses the latest facts and retained original forecast input;
there is no second acquisition, model fit or numerical projection.

Each step must have increasing snapshot time, consecutive state generation,
unchanged preceding forecast and exact original observation capsule custody,
including its producer and expected predecessor. Original state bytes and
custody are rechecked. The chain is bounded to 32 advances, within the original
85-second source opportunity and existing caller/resource guards. A final
publication race still fails the original CAS. No retry loop was added.

An already durable candidate retains its exact state, advice and predecessor.
It is not rebuilt after a later observation. Unknown preparing outcomes remain
non-recomputable; competing forecasts, same-frame continuations, missing
originals and changed source/policy/deadline guards refuse publication.

## Explicit checkpoint and archive contract

Ordinary captured/preparing/prepared checkpoints retain v1 semantics and bytes.
A prepared checkpoint whose physical predecessor advanced uses
`earthship-forecast-opportunity/v2` and declares
`observation_predecessor_ids`, the complete ordered original-to-current chain
of 2–33 state identities. The preparing checkpoint retains the initial physical
predecessor. The publisher verifies the chain again under its existing lock
before retaining the prepared checkpoint and exposing the state pointer.

Recovery verifies the exact same chain and restores the original durable
candidate without running models. A resealed v1 checkpoint cannot claim this
changed-predecessor contract. The checkpoint size, archive byte/object quotas,
disk reserve and source deadline remain unchanged.

Catalog rows register every declared chain state as a hard dependency and use
the existing flat/paged transport. Each state's observation marker/capsule dependency remains
hard. Actual catalog reads verify the declared chain against retained originals;
removing an intermediate state refuses the catalog rather than losing recovery
custody. This adds no lifetime policy or collection authority.

## Qualification

**135 distinct final checks pass**: 18 in-flight cases, 105 existing/new
opportunity/storage/catalog/custody cases and 12 original process-restart cases.
The cases cover successful publication after numerical preparation sees a newer
frame, exact durable-candidate recovery, no recentering or repeated PV/load
projection, fresh critical-SoC advice, multiple observation advances, complete
intermediate dependencies, missing originals, competing forecasts, the chain
bound, v2 size boundaries, invalid v1 relabeling and refusal after a candidate
already became durable.

The in-flight cases include normal entry from an initially unmarked physical
state, with its first observation update arriving during PV computation.

The same required in-flight publication test fails on the actual immutable
`1c318c6` parent package: its old CAS path discards that completed opportunity.
That negative audit loads production modules only from the parent stage, has
no checkout production import leaks and rechecks all 616 parent source hashes.
It is one expected failure, not an additional passing implementation case.

The 17-case instrumented in-flight scope peaks at 127,873,024 bytes with zero
memory/task limit events. The main audit requests remain 512-MiB minimum/1-GiB
preferred, 24 tasks and 90 seconds. A supplemental full-suite request was
deferred before startup under host pressure. Only the additional normal-entry
case then ran with the supported 256-MiB minimum/512-MiB preferred request,
using the measured full-suite peak for a twofold minimum-memory margin. Its
recorded peak was 108,023,808 bytes with zero memory/task limit events. Host
reserve, pool ceiling, swap-zero child, task and time guards remain unchanged.
Earlier intermediate runs are retained separately and are not added to the
final count. One intermediate competing-forecast fixture initially used a
publication clock earlier than its forecast availability; that synthetic
chronology was corrected without weakening the admission check.

Private evidence is under `artifacts/shared-observation-inflight-20261105.local`.
`QUALIFICATION_FINAL.private.json` binds the exact source/test hashes and final logs,
XML, resource counters and negative parent audit. Its SHA-256 is
`2535485616c6d26d59610b148cfc82e98cf576b00939654e0b7b3cc10965fdc2`.

## Operational limits

This is source and disposable-fixture qualification. It does not change the
installed worker exclusion, cadence, selector, units, model or production state.
The earlier immutable packages are unchanged and do not contain this v2
contract. New immutable packaging and compatible readers/rollback must qualify
before any v2 writer selection. Existing source compatibility checks must not
be bypassed to select an older writer.

Weather runtime review remains pending. Actual worker exclusion/cadence,
observation expiry/latency, final-publication races under natural operation,
paired activation and all full-plan scientific/consumer/monitoring/retirement
requirements remain open. Passing these fixtures does not establish natural
coupled operation or complete S22 acceptance.
