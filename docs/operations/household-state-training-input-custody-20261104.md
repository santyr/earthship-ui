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

## Selected fit and retained activation roots

At 01:05:19 UTC, the existing runtime resolver verified three separately
declared stages: the effective serving selection (`7b57367` deployment), the
retained November 3 fit awaiting activation, and that fit checkpoint's recorded
previous selection (`c532421` deployment). The last is the checkpoint's original
rollback reference, not a claim that it remains today's preferred rollback.
The effective systemd selection was read before and after the capture.

Under the learner's existing lock, the audit verified the original six-file
activation checkpoint hash set and exact selection/previous bindings, without
calling the retry or activation methods. The exhausted retry count remained
two. The runtime resolver checked all three stages, service families, staged
sources, native snapshot/dataset/geometry/fit originals, pinned libraries,
interpreter and verification/dispatch inputs. The graph contains 1,882
physical/grouping objects, 1,916 edges and 44,442,285 physical bytes.
No numerical replay, fitting, retry reset or model selection occurred.

The retained proof `FIT_ACTIVATION_CUSTODY.json` has byte hash
`0a5e50fdec33a4cc2557cd67c23d485467d54777eb485c6ceea38adfae1e4ce9`.
Its associated `FIT_ACTIVATION_PLAN.json` preserves all objects with unknown
lifetimes and zero collection candidates. The original configuration and
checkpoint bytes remain production-owned and unchanged.

At 01:06:17 UTC, a separate bounded job held the learner lock, revalidated
every captured physical-file and directory signature and the effective
selection, then composed the input and fit/activation proofs using the existing
partition planner. The combined graph contains 1,978 objects, 2,026 dependency
edges and 76,951,326 physical bytes; all are retained. Evidence is in
`LEARNING_CUSTODY_COMPOSITION.json` and `LEARNING_CUSTODY_PLAN.json`.
Composition ID:
`64698a4a2909bf0c46fe4536a9bc6657c4d5fafa9ed777c60d3d03fc5d887455`.

This adds selected and pending-fit custody to raw-input custody. It does not
prove all historical fit/experiment/explanation roots, historical collection
provenance absent from existing originals, or global filesystem collection
ownership. No new raw-part-to-assembled-snapshot edge was inferred merely
from co-occurrence. Further lineage closure must use recorded assembly
bindings. Unknown lifetimes continue protecting both sets independently.
