# Baseline computation fallback source qualification

The separate `feature/shared-state-baseline-fallback-20261105` branch retains
the current storage, capture, monitoring and worker adapters while restoring
the baseline preparation and physical-predecessor behavior from
`4c16de3428ba3aad2975d5abd0979379cb34def1`. This is a source candidate for the
S21 rollback work. Fallback source commit: `c3299fb`. It has not been installed
or operationally qualified.

## Implementation boundary

Of the 619 runtime sources in the immutable `0eadae2` forward package, only
`household/source_handoff_worker.py` changes. Relative to that forward source,
the only changed function ASTs are `ForecastIntakePreparation.prepare`,
`ForecastIntakePreparation.publish` and `_consume_locked`. The preparation and
consumer bodies match the retained baseline exactly. The constructor retains
the current validated callable interface; publication explicitly checks its
current exclusion guard before reading retained forecast inputs and during
subsequent checks.

The fallback holds both worker exclusions throughout numerical preparation.
It does not use the supplied scope to release the short owner exclusion, or
rebase a forecast onto a newer physical predecessor. A newer frame refuses
continuation; an injected publication race preserves the newer facts and does
not restart models. The forward branch continues to provide its separately
qualified concurrency behavior.

Current observation-original custody, archive quota accounting, checkpoint
readers, Astro capture and execution-health reporting remain present. The other
618 runtime sources match the immutable forward package byte for byte. No
selected model, receipt, configuration, archive limit or equipment authority
was changed by this work. This is not a literal downgrade of the entire source
tree to the old writer, whose observation-storage incompatibility remains
documented in `household-state-observation-storage-rollback-20261105.md`.

## Tests and actual source execution

There are **296 distinct passing cases**, with 311 passing executions across 22
retained reports. These cover producer ownership and handoff, checkpoint and
observation custody, held exclusions, publication races, original deadline and
model-change refusals, actual process restart, weather/thermal preparation and
recovery, and optional Astro capture. The weather restart fixture now supplies
explicit private connection fields and an unavailable Astro source; recovery
forbids another Astro request. That fixture correction is commit `0b7c26d`.

An independent subprocess probe executes the literal forward, fallback and
recovered forward publication namespaces against one disposable synthetic
observation store. Every continuation preserves the exact snapshot and forecast,
declares its original observation custody, counts the marker against quota,
preserves its mtime and leaves preceding immutable bytes unchanged. Both source
namespaces and all 619 original package hashes are rechecked. This checks
publication compatibility; it does not establish installed owner exclusion,
live source selection, historical forecast replay or natural operation.

The source probe completed in 1.625 seconds and peaked at 70,578,176 bytes with
zero memory/task limit events. Tests used the existing admission launcher with
256-MiB minimum, 512-MiB preferred, 24 tasks and 90-second scopes. Grouped kernel
runs that exceeded the deadline are retained; smaller and individual runs pass.
An oversized parameter identifier exceeded the command-size guard, so the Astro
tests were run by filename. The guard and memory limits were unchanged. Initial
mode/fixture/expectation diagnostics are retained separately from passing results.

The fixture correction was independently carried to the forward branch as
`fb2d8e8`; its weather restart case passes there in 9.76 seconds. The baseline
implementation was not merged into that branch. This additional forward result
is retained as `FORWARD_WEATHER_RESTART.xml` and is separate from the 22 fallback
qualification reports.

Evidence is under `artifacts/shared-baseline-fallback-20261105.local`.
`QUALIFICATION.private.json` binds source/test bytes, passing reports, the source
probe and preserved checkout fingerprints. Its SHA-256 is
`4c68908eb4b8e951e18b51465f6a2016e53083adc3ecb50fd2d2347ec513e3cc`.
The main and original dirty worktree status/index fingerprints are unchanged.
Only the newly created fallback checkout had its tracked source permissions
normalized; all file bytes were preserved during that normalization.

## Remaining release work

Keep the baseline implementation on its separate branch. Do not merge it into
the forward computation implementation merely to publish this evidence.
An immutable fallback stage, its exact runtime profiles and pending reviewed
descriptors must still be prepared and independently qualified. Existing
shared-storage/source-closure, model/receipt, historical-dispatch, reservation,
drain, writer and restoration guards remain mandatory. This source probe grants
no runtime review approval and does not weaken the exact source-closure gate.

The paired lifecycle must establish which schedules are removed or restored,
effective installed exclusions and single ownership, preserved original expiry,
forward recovery and actual natural cadence before operational acceptance.
Weather runtime review remains external and pending. No production store,
selector, service, timer, Item or equipment command was changed. The complete
revision-4 plan remains open.

Subsequent same-model immutable forward/fallback/recovery packaging and
independent cold/read-only qualification are recorded in
`household-state-baseline-fallback-package-20261105.md`. Approved descriptors and
actual installed-operation gates remain open.
