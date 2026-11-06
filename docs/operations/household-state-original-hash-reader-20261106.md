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

Evidence: `artifacts/shared-original-hash-reader-20261106.local/` in the
repository root. Closed-namespace tests and complete actual resource qualification
remain pending at this source checkpoint. Existing 6-GiB shared-pool, 3-GiB host
reserve and 1,536-MiB additional production headroom are unchanged. Five unmatched
thermal results, lifetime integration, portable custody, live ownership and the
broader shared-state plan remain open.
