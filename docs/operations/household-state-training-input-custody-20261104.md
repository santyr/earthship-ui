# Native training input custody

The selected normal learner uses `household_native_daily` from the
`shared-admission-observability-20261103` source root. Ten inspected training,
family, feature and experiment source files match the integration checkout
byte for byte; the selected configuration is byte-pinned in
`artifacts/shared-learning-reader-audit-20261104.local/SELECTED_SOURCES.json`.
This source audit does not start fitting or reset the exhausted activation retry.

`NativeTraining.raw_parts` reads configured seeds or the existing daily
`capture-days/<date>/raw-parts.json` index, verifies original byte pins and
retains a bounded contiguous interval set. `snapshot` assembles those parts
through the existing thermal-input owner. `prepare` reads that assembled
snapshot, obtains the geometry series, writes the development dataset and fit
evidence, then prepares deployment. These fitting inputs are separate from
shared-state historical JSON. The successor family preserves the selected
shared-state store for serving/scoring; this is not evidence that the training
dataset reads that store.

At 2026-11-04 01:03:28 UTC, a read-only inventory held the existing
`native-state/daily.lock`. It captured all 15 retained daily part indexes and
the configured seeds: 104 indexed references plus six seed references resolve
to 80 distinct original files. Configuration, indexes and inputs form 96
physical objects, 110 dependency edges and 16 named fit roots, totaling
32,509,041 bytes. Each indexed input's original byte hash was checked, as were
private ownership, bounded file sizes, adjacent intervals, namespace stability
and final file signatures. No future cutoff or expiry was manufactured.

The resulting proof's identity was independently checked and its complete
96-object graph passed the existing retention planner. All objects remain
protected with unknown lifetimes; there are zero collection candidates.
The proof hash is
`568902ac371aaf840095e9189772eae5e82518dcc7b9ea44e8b42a0a1a81035f`.
Evidence includes `TRAINING_INPUT_CUSTODY.json`, `TRAINING_INPUT_PLAN.json`
and `TRAINING_INPUT_VERIFICATION.json` in the audit directory. The first
harness attempt correctly failed because the shared object-only JSON decoder
does not accept the trainer's array-shaped indexes; the retained v2 harness
uses the same array representation as the native trainer. No production file
or validator changed. The existing 256/512 MiB, 24-task, 90-second job profile
and 80-second work guard were retained.

This completes configured-seed and raw-part-index reference coverage at that
instant, not the complete fit owner. Assembled snapshots, development datasets,
geometry, fit evidence, selected/retained models, activation retry checkpoints,
source/interpreter dependencies and rollback selections still require exact
root binding. Historical H06 experiments use legacy immutable outcome inputs
through `learning_sources.retained_storage_dataset`; generic feature builders
use a supplied history reader and do not themselves establish filesystem
ownership. Neither source inspection establishes a census of retained
experiment outputs. Full consumer coverage, lifecycle and collection/recovery
remain open.
