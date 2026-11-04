# Unselected archive capacity recovery candidate

The installed shared archive is unable to fit a new publication under its
2 GiB byte quota. This candidate supports an explicitly selected 4 GiB quota
for that same store. It is a temporary recovery budget, not retention-policy
completion or permission to grow without limit.

`state_storage.MAX_ARCHIVE_BYTES` is the supported upper ceiling. The component
entry, native common-capture configuration, input retention, forecast checkpoints,
state publisher, root confirmation and health reader use that same ceiling.
The read-only catalog supports the same maximum total. Existing function
defaults remain unchanged; the installed writer and common-capture configuration
still select 2 GiB. The 16,384-object ceiling is unchanged. Source-handoff,
history, model, scenario and other archive budgets are separate and unchanged.

The numerical-preparation qualification includes an explicit 4 GiB input
retention/publication path, original numerical replay and confirmed-root
readback. Boundary tests reject noninteger, boolean, zero and above-ceiling
budgets before creating files. Metadata tests confirm identical used-byte and
object accounting under both explicit quotas. No test allocates a 4 GiB file.

The seven metadata/publication/configuration/component suites passed 158 tests
in 3.54 seconds; preparation/restart suites passed 30 tests in 76.75 seconds.
These used the unchanged 256–512 MiB, 24-task, 90-second admission envelope.
The earlier confirmation correction passed 77 checks before this candidate.

## Proposed operational change

After a same-model immutable source package, matching component profile and
coordinated native/writer rehearsal are qualified, select 4,294,967,296 bytes
in both the native common-capture configuration and writer's
`--shared-state-max-bytes` argument. Keep the same archive path and original
accounting buckets. Preserve all original files, fitted model artifacts,
timers, CPU/memory/task/time limits, hardware permissions and learner limits.
Do not activate this budget without explicit approval. No production
configuration or source selection has been changed by this candidate.

The 5,110 remaining object slots are an independent limit. Increasing bytes
does not solve it. Recheck both limits at handoff and during natural publication;
do not imply a lifetime or guaranteed number of hours from this byte increase.
The dependency-aware lifecycle and collector/recovery work remains mandatory.
If capacity remains insufficient, publication must refuse without discarding
originals or silently extending forecast freshness.

## Rollback and observation

Preserve the original 2 GiB writer/configuration bytes and selected release.
Once new evidence pushes actual usage above 2 GiB, returning to that quota can
stop publication; it cannot remove new originals to make rollback appear healthy.
A source rollback must be qualified against the actual retained bytes and
mixed-version history. Never promise seamless budget rollback after consumption.

Acceptance requires a natural newly issued numerical state, its retained input
and replay custody, actual whole-root confirmation, matching OpenHAB projection,
unexpired daily API response and unchanged model/resource/service ownership.
Source tests alone satisfy none of those production recovery claims.
