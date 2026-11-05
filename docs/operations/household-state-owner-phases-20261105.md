# Observation access during forecast computation

## Source ownership protocol

The existing component `worker.lock` still excludes every other
non-observation job throughout forecast computation. The source now also uses
`state-owner.lock` for observation acquisition/consumption and component
publication. Ordinary/private and preissue common-capture invocations keep
both exclusions for their existing whole invocation.

Only explicit common retained-forecast preparation temporarily releases the
short state-owner exclusion. Its original capture and preparing claim must
already be durable. The global worker lock and existing source/native leases,
model bindings, resource guards and original deadlines remain live. Observations
can then acquire the short owner exclusion, retain their original inputs,
publish through the same sole publisher and deliver projections while the
original forecast computes from its frozen inputs.

Before candidate assembly, the forecast reacquires the same short lock under
its existing guards. Numerical source checks permit the computation phase;
publication and projection separately require exclusive owner possession.
Completed in-memory numerics cannot publish before reacquisition. Failure or
expiry while reacquiring is terminal and poisons that preparation; it does not
grant another numerical attempt. Scope closure cannot unlock another owner's
descriptor. A changed lock identity refuses resumption.

Default preparation retains full exclusion unless an explicit numerical scope
and separate publication guard are provided. The original 80-second worker and
85-second source opportunities, kernel/resource limits, archive quota and native
observation expiry remain unchanged. The new private lock is coordination
metadata, not another publication owner, service or current artifact.

## Qualification

**141 distinct final cases pass**: 111 worker/owner/observation cases and 30
in-flight/forecast-restart cases. Tests include actual separate-process lock
probes, preservation of global exclusion while the short lock is released,
interleaved real disposable observation publication during original numerical
preparation, one PV/load projection each, explicit publication refusal while
unheld, sticky reacquisition failure, scope/body exceptions and worker wiring
for publication/projection and late acknowledgement.

The original numerical body is extracted without AST changes: all 30 statements
match parent `042b577` exactly. Normalized AST SHA-256 is
`fda794c6dcb6c4af5cbcc606be8bd270e834d78dcc4b0de363ae16ed3651bbc8`.
No model, numerical algorithm, acquisition or prediction-clock change is
inferred from this scope refactoring.

The observation-during-global-lock test fails on the actual immutable
`1c318c6` package specifically with `BlockingIOError` at the old global lock.
Its negative audit has no production imports from the test checkout and
rechecks all 616 parent sources. This expected failure is separate from the
141 passing implementation cases.

Initial combined tests exposed an import-order fixture bug: an observation
custodian could retain a synthetic forecast timestamp function imported during
another fixture. The real-filesystem observation fixture now explicitly binds
that alias to its current filesystem signature implementation. The production
custody check was preserved. Initial failures and intermediate runs remain
separate from final evidence.

Final worker and forecast scope memory peaks were 120,233,984 and 224,116,736
bytes, respectively, with zero memory/task limit events. These audits requested
256-MiB minimum/512-MiB preferred, 24 tasks and 90 seconds. Normal admission
deferrals, the 3-GiB host reserve, 6-GiB pool ceiling and swap-zero child remain.

Private evidence is under
`artifacts/shared-observation-owner-phases-20261105.local`.
`QUALIFICATION_FINAL.private.json` binds exact source/test/evidence hashes,
resources, numerical AST comparison and parent counterfactual. Its SHA-256 is
`a900fd40e54aa0bd6a4307ede9b01ffdca75ffbaddbfdcebdb7cdfd8aa3248b7`.

## Remaining integration and operational gates

These are source, actual-lock and disposable-fixture checks. They do not prove
installed or natural coupled operation. No production selector, unit, model,
archive or device was changed. Older immutable packages remain unchanged and
do not implement this owner protocol; all selected routes need coherent new
source and compatible rollback before activation.

Preissue raw capture can still hold the short exclusion for its existing
invocation. Delayed observation requests can also be overtaken by a forecast-only
same-frame continuation: current source deliberately refuses their changed
expected predecessor. Qualify that coupled case while preserving the exact
request/capsule, native clocks and physical/source-change refusals; do not infer
permission to rewrite a retained request.

Fresh packaging, compatible readers/rollback, pending weather runtime review,
paired activation, actual latency/expiry and natural cadence remain open.
All original S00–S22/Q01–Q34 and scientific/consumer/monitoring/retirement gates
remain in scope.
