# Read-only immutable archive ownership scope

`household/state_archive_ownership.py` maps the recorded custody graph to the
existing shared-state and calibrated-energy archive namespaces. It recognizes
only fixed immutable buckets and filename forms used by the existing writers:
shared objects/weather/advice records, calibrated forecasts/emissions/backbones,
source packages, owner profiles and score/sample originals. This is namespace
recognition, not validation of a record's domain schema or archive lifetime.

Current pointers, indexes, worker locks, interrupted requests and unknown names
remain protected. Paths outside those two roots—including source releases,
native stages, model data, binaries, libraries, units and private configuration—
remain protected external dependencies. Roots must be private, canonical and
disjoint. Recognized immutable files must retain their original signatures,
private 0600 modes, current owner and single-link identity. Aliases, hardlinks,
replaced files, changed metadata and ambiguous identities refuse qualification.

The module verifies existing locks without acquiring or creating them. Shared
publication requires `shared-state/publication.lock`. Calibrated archive work
requires both the root `worker.lock` and `outcomes/worker.lock`: the publisher
creates forecast/package/profile records and scans the whole namespace for
capacity, while the scorer separately owns its outcome lock and reads forecasts.
The proof records a deterministic combined lock order. This is a required-lock
map, not proof of reader leases or a qualified collection transaction.

Directory identities are rechecked without freezing directory membership, so
unrelated ordinary publication may continue. Original file signatures and lock
identities are checked again at completion. Bytes are not rehashed by this
metadata scope pass; the exact supplied composition and earlier byte-custody
proofs remain separately pinned. A saved proof is not a filesystem lease.

## Actual qualification

At 2026-11-01 17:40:12 UTC the final read-only run checked the complete supplied
composition of 17,588 nodes:

- 16,123 physical file signatures matched their recorded originals.
- 2,000 files matched recognized immutable archive namespaces.
- 14,123 external files remained protected.
- 1,465 virtual metadata nodes remained distinct from physical files.
- Whole run: 2.227 seconds under unchanged 256–768 MiB / 24-task / 90-second limits.

All 116 ownership/partition/source/runtime/lineage/catalog/retention checks passed
in 2.22 seconds. Tests cover immutable versus control names, unknown/interrupted
files, lock identities, changed bytes/modes, symlinks, hardlinks, overlapping roots
and unrelated newer publication without claiming complete namespace inventory.
An automatic approval-review timeout created no test process; its explicitly
permitted single retry succeeded. No resource or source guard was weakened.

Source SHA256:
`04d74143b69672f55ed96cbbb8a0d9d1014823b0e3aeac3c4b46d222222e0dcd`.
Ownership scope ID:
`9e91909f944a1ed03ff990887b8a9a993fdd67aaaec0aaaba34dc66da26707a3`.
Evidence is `artifacts/shared-retention-catalog-20261101.local/ownership-scope/`:
`LATEST.json`, exact source, `OWNERSHIP.json`, `VERIFICATION.json` and the private
`LIVE_UNIT_READBACK.txt`. Effective publisher/scorer definitions were read back;
their latest ordinary results succeeded at 10:36:23 and 10:36:16 MST. No unit,
selection, original, clock, equipment control or production record was changed.

## Remaining acceptance

Recognized namespace scope is qualified for the provided frozen graph. Complete
namespace/live consumer inventory, actual collection authority, reader lease
coverage, lifecycle policy and collection/commit/recovery remain unqualified.
The 147 previously recorded unclassified outcome files are not silently treated
as covered by this composed score/runtime snapshot. Historical interpreter/path
gaps, other domain/fit/experiment/explanation/rollback/feature roots and every
remaining full-plan gate stay open. No collector is installed or enabled and no
file removal is authorized by this scope proof.
