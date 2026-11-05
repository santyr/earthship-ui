# Complete observation release preparation

## Measured source closure and guard corrections

A bounded read-only census of source `24ade3e` against the actually selected
native stage found **616 staged sources**, a **13,946,880-byte** Git archive and
an **88,472-byte** largest production source. All protected fitted-model and
native runtime source hashes matched the selected stage. The selected stage had
588 production sources. These are measured source facts, not activation proof.

The packager's finite source-count bound is now **640**, allowing the complete
closure with modest count headroom. The 32-MiB archive bound, per-file byte
bounds, private configuration checks and protected/native model checks remain
unchanged. Tests accept complete 616- and 640-source packages and reject 641
before staging; the older 600-source package and byte-custody checks remain.
The old fixed 601-rejection case was updated to test one above the new bound.

The component runtime descriptor now explicitly binds all eight observation
modules, the original collector/deadline and configuration acquisition module.
Changing any of those eleven execution dependencies invalidates a selected
component profile while leaving its model/profile bytes untouched. Runtime
descriptor refresh is separate from numerical or scientific qualification.

The first manifest checks refused eight candidate-checkout observation files
whose group-write mode came from checkout creation. Only those candidate source
files were normalized to 0644. No immutable-source check was weakened and no
retained capsule, stage, private configuration or live checkout was chmodded.
**53 packager/runtime checks pass**, including 14 new cases, under unchanged
512-MiB minimum/1-GiB preferred audit admission, 24 tasks and 90 seconds. Initial
refusal/failure logs are retained separately from the final passing run.

Private census, source hashes and qualification logs are retained under
`artifacts/shared-observation-release-20261105.local` in the main workspace.

## Remaining package and operational requirements

Stage the exact committed source with the original model/configuration/receipt
and complete historical dispatch references, recheck protected/native equality,
and verify actual runtime descriptors from its closed source namespace. Cold
observation lifecycle/recovery and original-worker qualification must import
that namespace and recheck every source afterward.

No package selection, unit mutation or new model admission follows from this
source correction. Compatible storage-aware rollback, paired operational
selection, startup/launcher qualification, coupled observation/forecast cadence,
actual consumer continuity and all full-plan acceptance gates remain open. An
older monitoring package/rollback is not observation-storage compatible merely
because it uses the same native fitted model.
