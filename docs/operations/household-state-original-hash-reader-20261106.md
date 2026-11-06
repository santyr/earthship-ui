# Bounded original hash reader

Two complete preparation assessments reached their memory caps despite matching
logical results. Their final original-byte verification uses ordinary buffered
reads; closing file-cache charges were roughly 530–569 MB alongside roughly
200 MB of anonymous memory. Both resource-unqualified attempts remain retained.

Add an explicit `rwf_dontcache/v1` mode for the complete assessment's final
original-file hash pass. `household.state_original_hash.original_sha256` hashes
64-KiB chunks using Linux `preadv` with `RWF_DONTCACHE`. It preserves the existing
literal-path, owned/private/regular/single-link, size and exact signature checks;
verifies complete reads and EOF; and closes descriptors on failure. Deadlines
remain checked between chunks. Unsupported I/O refuses without a buffered
fallback. Neither copies nor replacement file signatures can establish an
original hash.

The hint prunes newly instantiated cache content while preserving previously
cached ranges. It is best-effort, so it cannot substitute for actual resource
counters. See [Linux readv(2)](https://www.man7.org/linux/man-pages/man2/pwritev2.2.html).
There is no request to evict existing live-original cache pages. Existing
private-copy cache handling remains separate.

Default constructor/worker and complete-assessment calls retain buffered mode.
Only an explicit complete-assessment call uses the new mode and emits
`earthship-complete-preparation-custody-assessment/v2`, recording its
`original_hash_mode`. The mode changes read mechanics, not custody content,
original clocks, source provenance, authority or policy. No producer, numerical
kernel, service, device acquisition, model selection or archive lifetime changes.

## Source and filesystem checks

The affected source suite passes **52 cases**, including nineteen new reader
cases and two complete-assessment integration cases. Tests exercise exact hashes,
bounded/partial reads, premature EOF, unsupported flag refusal without fallback,
descriptor closure, concurrent growth/rewrite/replacement, size/privacy/identity
requirements, and deadline interruption. Complete-assessment tests compare both
modes' custody data and reject unknown modes. The unit read shim tests algorithm
behavior; it does not claim a real kernel/cache result.

A separate real probe uses a new private synthetic 8-MiB file on the same
filesystem type as the live archive. On kernel `7.0.0-38-generic`, it starts with
zero cached pages, warms 32, hashes the entire file with the real flag, then
observes the same 32 pages cached. Hash and signature match. Peak memory is
65,171,456 bytes under a 256-MiB cap, with zero memory/task events. It requests
cache release only for its own synthetic file and touches no production files.
This observation is not a general page-cache guarantee or whole-corpus result.

## Closed namespace and complete actual qualification

Source is committed at `68217494b147400e30e1bb70c1f720f7bc3e0542`.
The first packager accidentally excludes five auxiliary Python paths, producing
a 624-file stage whose tests fail during collection. Preserve that stage and its
failure. The corrected stage preserves the prior auxiliary file set: 629 files,
including 611 runtime Python files and eighteen auxiliary files. It is frozen at
`artifacts/shared-original-hash-reader-20261106.local/attempt2/closed/sources`.
Its production imports and all source hashes are checked before and after the
same **52 tests**, which pass in 111.12 seconds, peaking at 202,911,744 bytes under
a 512-MiB cap with zero limit events. These repeat the source cases; they are not
52 additional cases.

The complete actual run exits zero in **176.47 seconds**, peaking at
**251,465,728 bytes under a fixed 536,870,912-byte cap**. Every memory/task limit
counter is zero. Closing anonymous memory is 202,760,192 bytes and file-cache
charge is 1,519,616 bytes. Both earlier buffered runs, with their larger admitted
caps and nonzero max events, remain retained. The improved resource result uses
no larger pool, service allowance or foreground reservation.

The qualification checks complete ordered coverage of all **411 preparations**
through 103 pinned worker batches, the original/copy hashes of **4,540 parent
objects**, source-package hashes, original checkout/index preservation, and exact
custody-data equality with the buffered assessment. Only assessment time, version,
explicit read mode, and the newer verifier's source provenance differ. The same
370 thermal results are verified and the same five of 375 remain unmatched.
This qualifies complete preparation custody for the pinned dated catalog and
original namespace. It does not establish complete thermal custody, portable
copy-only replay, current live ownership, numerical skill or archive lifetimes.

The assessment ID is
`0baa712ee66e0cf95a284c2def39915a8ae48d3a10925e40bad48511aeae4692`.
`attempt2/QUALIFICATION.private.json` has SHA-256
`d4fb559dfb54ae5fb23e1b9be06b4e927c4b9fd8e797f54388a6155ed48035ec`.
It pins source/cold/probe/actual evidence, prior failures, worker receipts and
preservation checks. No collection, policy or production activation is granted.

At 12:13:58 UTC, a read-only API observation shows natural publication at
12:11:05 UTC with weather valid through 12:25:15 UTC. Pool max/high remain
6,442,450,944 / 5,368,709,120 bytes. This live observation is separate from source
and archive qualification.

Evidence: `artifacts/shared-original-hash-reader-20261106.local/` in the
repository root. Existing 6-GiB shared-pool, 3-GiB host
reserve and 1,536-MiB additional production headroom are unchanged. Five unmatched
thermal results, lifetime integration, portable custody, live ownership and the
broader shared-state plan remain open.
