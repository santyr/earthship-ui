# Actual shared archive custody catalog

The existing retention planner accepted a supplied graph but had no binding to
the physical shared-store inventory. The new read-only state_archive_catalog
module captures actual private files, path-and-byte identities, inode/size/mode/
mtime/ctime signatures and registered internal custody dependencies. Physical
files remain distinct even when the current pointer and immutable object contain
the same state bytes, or multiple buckets use one semantic state identity.

It uses the existing 16,384-object, 16-MiB per-original and 2-GiB total envelopes,
fixed existing custody directories and original private-file readers. Reads are
streamed; raw state histories are not accumulated in memory. Current state is
bound to its immutable object; predecessor, weather/blob, advice and confirmation
paths must resolve. Stored state bytes must match confirmation/original hashes.
Every retained state uses its original publication clock for the existing typed
validator. Embedded product parents stay inside their actual original file.
Interrupted original bytes are counted and retained without interpreting them.

The scan takes no publication lock and launches no source acquisition, inference,
writer or deletion. Existing immutable-file and directory signatures are checked
at completion, with directory checks before and after the final file pass.
A changed publication or original invalidates the result. This is optimistic
read-only inventory: any future collection executor still needs complete consumer
roots, approved lifecycle policy, the existing writer lock and commit-time
revalidation. A saved catalog is not a continuing filesystem lease.

The protected graph assigns no evidence TTL from a forecast's display expiry.
Unknown lifecycle remains retained, all named consumer roots use the existing
planner, and both execution and global-root qualification remain false. Some
reference claims can resolve inside compressed evidence; others require actual
numerical/source/fit/score/experiment/feature-store owners. They are explicit
follow-up claims, not an assertion of that many external clients or missing files.

## Verification

The final catalog, retention and publication suites passed 51 checks in 0.71
seconds under existing backend resource limits. Cases cover actual publication
formats, literal pointer/object distinction, predecessor closure, byte custody,
file replacement/removal, directory races, missing parents, noncanonical files,
private modes, symlinks/hardlinks, interrupted evidence and deadlines. An initial
synthetic derived-product fixture failed exact remaining-day energy validation;
it now uses the real native boundary derivation. The production guard was not
weakened.

A preliminary actual scan verified 1,459 files / 217,969,799 bytes and 5,281
internal edges in 13.895 seconds. The final scan, after distinguishing embedded
product parents, verified 1,468 files / 219,213,928 bytes and 5,316 internal edges
in 14.001 seconds at 14:53:41 UTC. All original signatures were revalidated.
There were zero collection candidates. The catalog retains 1,099 unique reference
claims for follow-up; full external-consumer and original numerical/domain replay
qualification remain explicitly false. No file, pointer, source selection,
equipment setting or publication was changed.

Evidence: artifacts/shared-retention-catalog-20261101.local/LATEST.json points to
the final VERIFICATION.json, CATALOG.json and PROTECTED_PLAN.json. That directory
also retains the exact SOURCE.py bytes; source SHA-256 is
f08f8c1004539132d2409e30e215afbcae86566d774f1a8599343d511d3730ce.
Earlier scan and verifier sources remain retained. The catalog is source-only;
it is not a scheduled collector or an installed retention/collection policy.

## Remaining closure

Resolve source/model/receipt and compressed-original claims through their actual
retained authorities; inventory selected fits, mature scores, pending outcomes,
experiments, explanations, rollback packages and feature-store consumers. Apply
no invented expiry to unknown history. Bind a race-safe, audited collection and
recovery workflow only after those roots and existing approved budgets support
it. Full S00/S20/S21/S22 retention acceptance remains open.


## Final opened-descriptor race check, 15:02 UTC

An additional same-size, valid alternate-state fixture reproduced an ABA race:
a pathname can regain its initial signature while a descriptor actually read a
different file. Comparing only before/after pathname metadata and length was
insufficient. Capture now also requires the original reader's opened-descriptor
signature to equal the initial pathname signature. The refined fixture failed
before the fix and passed afterward. This affected only the new source-only
catalog; no production source was selected or changed.

All 52 affected catalog/retention/publication checks passed in 0.71 seconds.
The final corrected actual scan at 15:02:55 UTC verified 1,486 files /
221,697,292 bytes and 5,386 internal edges in 14.21 seconds. All original
signatures revalidated, all objects remained protected, and zero collection
candidates or deletion permissions were produced. The 1,111 reference claims
remain explicit follow-up, not verified external consumer counts. The latest
source SHA-256 is
a5a4cd8c31f619074457b49009c8d09b34972df0e82e135688038e3e27370ef4.
LATEST.json and its retained SOURCE.py identify this final scan; earlier scans
and source originals remain unchanged. Full cross-store/root lifecycle,
original-domain replay and collection qualification remain open.
