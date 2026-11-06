# Observation custody and publication source review

Review covers nine new `household/observation_*.py` modules and four shared
publication changes: `state_publication.py`, `state_contracts.py`,
`state_storage.py` and `state_fields.py`. All thirteen current source files
match the exact staged forward, fallback and recovery bytes. The original nine
modules are absent, and original bytes for the four modifications are rechecked.
The review records behavior and test evidence without approving a deployment.

## Contracts reviewed

Capture binds the selected deployment, cycle, private configuration, registries
and original decoder. Immutable preparation retains original source clocks,
expiry, unavailable fields and declared bank configuration. A new snapshot
assembly clock does not make its physical observations fresh. Retained requests
keep their original bounded opportunity and cannot acquire replacement inputs
when resumed.

Predecessor context deliberately binds the physical frame. An intervening
publication with the identical physical snapshot may advance the forecast and
generation before the retained observation is consumed. A different current
physical snapshot refuses that consumption. The final owner CAS and original
source/resource guards remain necessary; this context grants no writer or
forecast authority.

Capsules, predecessor context and publication markers use existing aggregate
quota/object admission and disk reserve. Markers are retained before pointer
exposure and their actual bytes/capsule are checked again at that boundary.
Unchanged-snapshot continuation preserves its custody dependency. Historical
forecast continuation is bounded and preserves the original forecast bytes.

Readiness is operational metadata. Claim precedes one admission attempt;
expired work does not spawn, newer hints survive old acknowledgement, and
malformed signals remain retained off the watched path. Already-published
recovery verifies exact current snapshot/custody before reporting durable truth;
it cannot renew an expired unpublished request. History retention, state
publication and readback confirmation remain distinct outcomes.

The field normalization change rejects explicitly mismatched receipt unit,
entity or physical scope while retaining existing behavior when those optional
receipt semantics are absent. No numerical model or equipment authority changes.

## Regression correction and execution evidence

The old component integration test expected any intervening root to refuse,
but its fixture reused the exact original physical snapshot. The isolated test
fails with `DID NOT RAISE`, consistent with the already implemented and separately
tested physical-predecessor contract. Replace that expectation with two cases:
identical physics continues through the winning root with exact original
predecessor custody; a changed physical snapshot preserves the winning root and
refuses before history ingestion. Both check actual disposable-store behavior.
AST comparison proves the shared fixture and every other test in that module
are unchanged. Runtime source is unchanged.

All **260 distinct cases in fifteen modules pass**, with no failures or skips:

| Batch | Passing cases |
| --- | ---: |
| Update, storage, request, predecessor and publication custody | 115 |
| Consumption, dispatch and forecast continuation | 69 |
| Component observation integration | 20 |
| Component dispatch and shared state contracts/publication | 37 |
| Retained-request recovery | 13 |
| Forecast delivery, two disjoint batches | 6 |

Three earlier combined runs reached their 90-second scope runtime limits and
did not produce terminal JUnit reports. Their partial logs and actual manager
timeout records are retained; none is counted as passing. Smaller batches retain
the same 256/512-MiB admission request, 24-task cap and 90-second runtime bound.
The existing shared pool and host-reserve checks remain in force. Direct pytest
logs do not include cgroup peak/event samples, so no new peak or event count is
claimed. One delivery-b launch was not started because automatic permission
review timed out; its single permitted retry completed successfully.

## Remaining review and deployment

The retained 65-path ledger has thirteen scoped observation/publication reviews,
three previously retained standalone weather reviews, six partial lifecycle
reviews and 43 paths still awaiting full source review. Existing lifecycle and
admission findings keep the overall decision **SOURCE_CORRECTION_REQUIRED**.
These categories describe review coverage, not acceptance of corrected releases.

Complete the remaining source review before repackaging all required corrections
into a coherent forward/fallback/recovery chain. Full runtime approval, coupled
descriptors, source rollback, effective installation, natural cadence and the
wider plan acceptance requirements remain open. No package, installed actor,
selection, Item, model or equipment state changed during this review. Main and
original dirty checkout status/index fingerprints are preserved.

Evidence: `artifacts/shared-observation-source-review-20261105.local/`.
`QUALIFICATION.private.json` SHA-256:
`d017d297dd3f7f22d7362588a62d134fbe4f6983dd3cfe1246505b9499619f67`.
It binds exact sources for all three roles, per-file review notes, the complete
review ledger, terminal test reports, the isolated failure, partial attempts and
preservation checks. The frozen diffs of all 65 paths are retained for the next
review batch; their presence alone is not review completion.
