# Observation-update archive custody

`household/observation_update_storage.py` retains the exact prepared observation
capsule in the existing shared `weather-blobs` content-addressed format. This
bucket already holds multiple kinds of private input originals. No additional
archive namespace, writer, readiness signal or current pointer is introduced.

Retention holds the existing nonblocking exclusive publication lock, uses the
existing aggregate byte/object accounting, and preserves the caller's explicit
quota. Its default remains 16 MiB; the supported maximum stays 4 GiB and 16,384
objects. A new blob also requires its write allowance plus the existing 32-MiB
disk reserve. Private directory/file requirements stay 0700/0600. Duplicate
retention preserves original bytes and file signatures instead of rewriting them.

The identified `earthship-retained-observation-update/v1` receipt binds update ID,
exact uncompressed capsule hash, retained file signature and actual retention
clock. That clock cannot precede preparation or file custody. It establishes
local retention, not physical freshness, earlier availability, source selection,
successful consumption or state publication. Retrying retention may produce a
later custody receipt but cannot renew the source's original validity.

Reads validate the closed receipt, actual private file/signature, lossless content
hash and complete original capsule replay. A final read catches custody changes
during decoding/caller checks. Retention similarly rechecks its exact signature
and bytes after the final caller guard before returning a receipt. These checks
do not provide a continuing reader lease; consuming/collecting owners still need
their existing exclusion and fresh guards.

## Archive graph

The existing catalog recognizes the prepared observation schema inside a blob
and validates the entire capsule. Its original receipt/configuration are embedded
and self-contained. It records the expected predecessor as a historical identity
and records producer revision and decoder runtime requirements as external
references. Replaying the capsule itself does not recursively require the old
state file. Checking eligibility to consume it still requires the actual matching
current state and selected configuration/runtime.

Unknown lifetimes remain unknown, so protected planning retains every object.
No expiry policy, global root completeness or collection authorization is added.
A future operational state must explicitly bind its snapshot to this retained
capsule before that publication path can qualify. Standalone custody/cataloging
does not establish that state-to-original dependency or complete consumer roots.

## Qualification

The affected observation, archive/catalog, page/segment transport, blob and
monitoring checks pass (166 tests). The custody suite additionally exercises the
new capsule through segmented capture and reassembly, matching its flat and
paged logical identity. Checks include quota occupants from other domains, object
limits, disk reserve, lock contention, changed bytes/inode/mode/link/signatures,
forged receipt metadata, caller-guard changes and invalid derived payloads.

A real disposable child exits after durable blob creation and before returning
a receipt. It leaves no current pointer or readiness signal. A later normal
retention recovers exact originals without rewriting the blob or interpreting
the interrupted attempt as publication. Existing pending-link recovery remains
the storage mechanism; no production interruption was performed.

The actual 190,229-byte diagnostic capsule from the previous preparation check
was retained only in a new disposable archive as a 24,926-byte lossless blob.
Existing archive accounting increased by exactly 24,926 bytes and the disposable
current pointer stayed unchanged. The current pointer in this fixture contains
an explicitly synthetic empty state needed for catalog qualification; it is not
an eligible production consume of the real capsule's expected predecessor.
Flat/paged catalogs matched and protected planning produced zero collection
candidates. Separate interpreter readback and a final-method idempotent check
recover the exact capsule while preserving every existing archive byte. These
are per-artifact measurements, not general performance or capacity claims.

Private evidence is in `artifacts/shared-observation-custody-20261105.local/`:
test logs, real capsule custody/receipt/cold-read reports, disposable archive and
catalog pages, and pinned qualification metadata. Jobs use unchanged measured
512–1024 MiB/24-task/90-second admission, 3-GiB host reserve, 6-GiB pool and no swap.
One validation job deferred until normal admission succeeded.

## Remaining integration

No production archive, Item, service, signal, source/model selection or equipment
changed. The new storage source is not installed. Full executing-runtime and
current source/configuration qualification remain separate. The existing sole
publisher must still bind retained originals to the published physical snapshot,
recheck predecessor/selection and actual deadlines, reassess advice and append
history at actual availability, and preserve originals across interruption and
subsequent forecast publication. Readiness claiming, resource deferral, archive
growth/lifetimes, paired rollback and natural fresh observation-to-state evidence
remain mandatory. These source/custody checks do not close S02/S03/S05/S20/S22.
