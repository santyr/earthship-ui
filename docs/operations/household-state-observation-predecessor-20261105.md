# Delayed observation delivery across forecast updates

## Source contract

A captured observation can be delivered after a forecast-only publication when
the selected physical snapshot still equals its original predecessor exactly.
Capture retains a bounded, canonical copy of that predecessor in an identified
`earthship-observation-predecessor-context/v1` blob. It binds the original
observation capsule and original root identity. It grants no model or writer
authority and does not replay the copied forecast numerics.

Observation request v2 adds this exact context retention reference. Original
request v1 remains supported. Delivery verifies original capsule/context bytes,
source bindings, selection, native ordering and the original opportunity. A
different current root must have the identical physical snapshot, a later
generation and a nondecreasing publication clock. The candidate uses the actual
current root for compare-and-swap, retains its forecast unchanged and refreshes
advice from the original retained forecast inputs and new physical facts.

Only a rebased observation uses snapshot-original marker v2, which retains the
same context reference. Ordinary publications keep marker v1. A v1 marker already
durable before pointer publication is never rewritten to authorize a changed
predecessor. An existing v2 marker can recover through another same-frame
continuation using its exact original context. Subsequent forecast publications
retain that marker and its custody.

The context is bounded by the existing 512-KiB state limit plus 8 KiB, and uses
the existing private blob storage, publication lock, object/archive limits and
32-MiB disk reserve. Context and observation capsule are hard catalog dependencies.
The old root is a historical link: its full dependency graph is not required to
interpret the retained physical predecessor. Flat and paged catalog readers must
validate the context and actual capsule custody. Removing the context refuses
catalog capture and delivery.

No acquisition, model execution, expiry renewal, equipment action or quota
increase is introduced. The original 80-second request and worker guards apply.

## Qualification and operational boundaries

Final test results and exact source/evidence identities are recorded in
`artifacts/shared-observation-predecessor-20261105.local`. **173 distinct cases
have final passing outcomes**, including 31 affected forecast/restart cases,
11 predecessor cases, six actual request-delivery cases, runtime dependency
pinning and existing request/publication/catalog regressions. The final report
retains each case's latest result and superseded failures separately.
`QUALIFICATION_FINAL.private.json` SHA-256 is
`2c78c9b13b13c089860c75092591519ab897829a7f859a800290628354847af0`.
Main and original implementation checkout status/index hashes remain unchanged.
Initial failed
assertions and the 90-second combined-run timeout remain distinct from terminal
qualification results. Tests use disposable stores and selected fixture models;
they do not establish installed or naturally scheduled operation.

The catalog fixture initially removed a root still required by its independent
confirmed-emission record. It now preserves that dependency while checking the
context's historical-root edge separately. Missing context still refuses catalog
capture. No production archive guard was relaxed. Both oversized test batches
reached their existing 90-second limits and were split; memory/task/time limits
and the admission controller were unchanged.

This source is newer than the retained 616-source packages. A fresh coherent
package, compatible rollback/readers, combined descriptor qualification, pending
weather review, paired scheduling, actual latency/expiry and natural coupled
operation remain required. No production selector, service, model, archive or
device was changed. All S00–S22/Q01–Q34 and scientific, consumer, monitoring and
retirement requirements remain in scope.
