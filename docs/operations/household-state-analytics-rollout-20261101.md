# Shared analytics rollout, 2026-11-01

The compatible UI and all three analytics entrypoints are selected. UI source
`d5a09a1cae52` uses the existing operational household-state store for the Energy
detail forecast, so a database publication from an earlier polling phase cannot
mix an older bundle into that page. Analytics source `bcdb010950e0` acquires one
committed publication, publishes v6 and evaluates quality from that identified
marker. Measured accounting and the original numerical/device owners remain.

Private rollout authority and evidence are under
`artifacts/shared-analytics-20261101.local/rollout-20261101T193121Z/`; the parent
`ROLLOUT_LATEST.json` identifies this directory. Earlier unselected stages and
failed/partial checks remain separate evidence, not accepted releases.

## Source, cold qualification and selection

The source baseline passed 953 analytics tests, 28 common projection/calendar/view
checks and the earlier 120 frontend checks. The subsequent operational
applicability change passed 132 frontend checks. The final cold package pins 2,995
UI/project files and 140 analytics files. Cold backend acquisition and publication
dry runs passed with all loaded project modules from those stages. A read-only
live PostgreSQL check verified the dedicated role and exact canonical projection
string round-trip through JSONB.

The cold UI build passed in 3.48 seconds using the existing 256–1024-MiB,
96-task/90-second cold-build profile and bounded compiler pools. A preceding
unselected 768-MiB leaf was OOM-killed; no production or system limit was raised.
Browser checks were split into bounded per-viewport batches after partial combined
checks did not complete. Both accepted batches cover all six pages at 1340×800
and 1280×720, preserve the same assertions, report zero page errors/mutation
requests, and verify Energy/detail state and bundle identity. Screenshots were
inspected, including analytics and Home with weather icons/metadata/charger phase.

Only four frontend source files differ from the previous selected UI. The
integration checkout's daylight helper differed, so the UI explicitly retains
its previous `EARTHSHIP_UI_SOLAR_ROOT` and native geometry owner. Its private
public configuration bytes, shared-state flag and resource properties remain.
The new analytics environment file is appended to the existing environment-file
order so it correctly overrides the old acquisition `PYTHONPATH` without removing
credentials/configuration. Existing locks, interpreter, taskset, resource wrapper,
budgets, working directories, dedicated role and timers remain.

`UI_ACTIVATION.json`, `BACKEND_ACTIVATION.json`, prepared original/selected configs,
source manifests, exact effective properties and copied deployment tools separate
installation from source and live observations.

## Actual dataflow and rollback evidence

The real acquisition appended the shared publication marker. An immediate retry
of the same state inserted zero rows. The publisher's actual
`Energy_Analytics_JSON` is `earthship-energy-ui/v6`; its forecast equals the
database marker selected as of that publication timestamp. The quality service
reported Routine, exited 0 and identified the same shared marker. Original
forecast/publication clocks and source IDs remain inside the immutable string.

The first activation verifier queried the outer service invocation for the
quality output, but the existing resource wrapper emits that output from its
child scope. The quality service itself had succeeded. Automatic rollback removed
the new backend drop-ins, reloaded the original selection and ran its compatibility
acquisition/publisher. The original service results and actual Item publication
receipt are retained in `attempt-1-rolled-back/`; database rows were preserved.
The corrected verifier reads the bounded execution window and identifies the
structured quality result by schema and original state ID. The subsequent forward
activation passed. This exercises backend reversal/forward recovery; it does not
claim that the original UI selection was exercised in a full paired rollback.

The live selected UI passes both target sizes with no page errors or mutation
requests. Energy and its analytics forecast show the same current state/bundle.
The separately captured database publication can correctly be older: it retains
its as-of provenance and does not supply the operational detail forecast.

Ordinary acquisition and publisher timer invocations subsequently advanced beyond
their activation invocations and exited successfully. `FINAL_READBACK.json`
retains the selected commands, timer triggers, invocation identities and unchanged
source-byte checks. The hourly quality service passed its explicit normal run;
its next natural trigger is 13:20 MST and remains pending in this observation.

## Database roots and remaining gates

A read-only repeatable-read snapshot retained all two shared publication marker
rows present in that snapshot and their exact immutable state parents. Each
projection reproduces from that original state without a model call. Physical
original paths, hashes, retained copies, source/table/primary keys and original
database/publication clocks are recorded in
`analytics-database-roots/ROOTS.json`. This is a dated consumer-root capture,
not complete ongoing lifecycle/collector integration or deletion authority.

Remaining: observe the quality timer, exercise and verify the full paired UI and
backend rollback/forward sequence, integrate continuing database parents into
retention/root tracking, finish the complete consumer/domain matrix and retirement
gates, and complete every other S00–S22/Q01–Q34/G0–G7 requirement. No selected model,
physical action, source epoch, collection lifetime or equipment authority changed.

## Paired recovery and ordinary hourly quality

A later observation at 19:52 UTC completed actual paired rollback to the prior UI
and v5 publisher, then reader-first forward recovery to the selected UI and v6.
`paired-recovery-20261101T195216Z/VERIFICATION.json` records both real Item schemas,
service commands and invocation IDs, exact restoration of selected drop-ins,
unchanged resource properties/timers, and preserved database rows. The old UI was
verified active with its API; this does not claim a separate old-UI browser run.
The forward UI then passed both supported live browser sizes with matching
state/bundle IDs and no mutation requests (`paired-forward/VERIFICATION.json`).

The existing hourly quality timer triggered naturally at 20:20:06 UTC. Invocation
`9b0bae0fabdb4bbdbf6456f081d3d35a` exited 0, reporting Routine and all four selected
forecast components available with `shared_committed_state_v1` basis.
`quality-natural-20261101T202006Z/` retains the unit, timer, child-scope structured
report and verification. These later observations supersede the pending gates in
the earlier dated readback without rewriting its original evidence.

## Retention consumer binding

The existing audit entrypoint now supports explicit read-only retention mode.
A pinned repeatable-read database capsule binds one to sixteen explicit row keys
to existing catalog nodes. Projection reproduction checks original state bytes,
parent IDs, database/publication clocks, retained copies and physical signatures.
`analytics_publication` is an explicit root type in the existing planner. Detached
bindings are refused by reproducing the exact original binding before planning.
No database connection, inference, lifecycle inference or collection is added to
the planner. Optional reports require a new isolated directory. Invalid pins and
mixed audit/shadow flags fail before the archive scan.

The frozen 20:05:48.722346 UTC snapshot contains six publications. Its first
catalog scan refused a concurrent publication's not-yet-present predecessor; a
later metadata inspection found no missing predecessors. The original failed scan
remains, and the retry reused unchanged frozen database bytes. A successful
21.52-second scan bound all six originals across 2,028 catalog files. The actual
CLI subsequently repeated the binding against 2,046 files / 298,098,714 bytes; it
retained every object with zero collection candidates. The first CLI attempt used
a malformed manually supplied pin and correctly refused it; the actual SHA-256
was then measured and used. No guard was weakened.

Evidence: `root-binding-20261101T200548Z/database/ROOTS.json`,
`ROOT_BINDING_LATEST.json`, `retention-audit-cli-20261101T202600Z/` and
`RETENTION_SOURCE_TESTS_20261101T202800Z.log` under the parent analytics directory.
All 114 catalog/binding/retention/partition/ownership/CLI checks pass.
The audit is finite and snapshot-scoped: automatic continuing database discovery,
other consumer roots, approved lifetimes and collection/recovery remain open.
No full-plan, physical or action-effect acceptance follows from these checks.
