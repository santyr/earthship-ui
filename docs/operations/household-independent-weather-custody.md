# Independent weather retained custody: source qualification

This source change adds pre-issue input retention and private original custody
for independently prepared weather. It is not selected in production. The
existing coordinator still needs capture/preparation integration, compatible
configuration, genuine-input qualification, recovery and ordinary operation.

Frozen inputs are retained as one existing-format weather blob under the common
publication lock and existing byte/object quotas. No forecast pointer or model
is produced during retention. The retention receipt binds the input ID, exact
blob digest, device/inode/size/mtime/ctime and actual readback clock. Both file
times and readback must precede issue. Changed/missing originals and retention
finishing after issue are refused. Interrupted work can leave an immutable
uncommitted original; no receipt or publication is manufactured from it. The
publication path checks the already-retained original and cannot fill in
missing pre-issue inputs after issue.

Weather-original v2 replaces the thermal-plan reference with the actual source
receipt, original typed snapshot, frozen inputs and retention receipt. Snapshot
interpretation is rederived from the retained source receipt at its original
known-at clock. A supplied local temperature model context must match its
original native query, persisted row, receiver value/clocks, source/hardware
epoch and original acquisition completion. Missing physical measurement time
remains missing; receipt-based model context does not become a physical-event
measurement or a confirmed action label. Unused temperature context cannot
withhold otherwise independent weather/wind output.

Storage capsule v3 references the retained frozen-input blob literally, together
with the source-receipt and snapshot blobs. Existing original v1 and storage
v1/v2 formats retain their readers. Catalog/dependency resolution recognizes
v3 under the existing aggregate bounds. Numerical replay remains explicit;
custody success does not establish numerical replay or physical qualification.
The public state/bundle schemas and 512-KiB public limit are unchanged.

Final software checks passed 15 new cases and 30 existing custody/archive cases
under separate 256–768 MiB, 24-task, 90-second runs. The checks include private
partial-state publication/readback/confirmation, exact numerical replay, older
format preservation, quota/guard refusal, missing retained inputs, malformed
and reidentified provenance, context omission, and a later snapshot retaining
the original forecast without inference. Historical fixture clocks use an
explicitly synthetic filesystem-clock adapter. Separate tests use actual
filesystem clocks: backdating is refused; real pre-issue retention succeeds;
changed signatures and a deadline crossed during storage are refused. Their
weather data are synthetic, not genuine provider or sensor qualification.

At 2026-11-02 10:54:41 UTC a read-only check also bound the retained actual
07:50:15 outdoor query to its original receipt metadata. Reception was
07:49:56.310128, storage 07:49:56.439566, sampling 07:50:08.120796 and original
acquisition completion 07:50:08.306363 UTC. The new interpretation occurred at
the audit clock; it was not backdated or published as a historical input. The
original compressed bytes and metadata stayed unchanged. No source acquisition,
power-decoder reexecution, model execution or forecast reissue occurred.

The selected UI source de742965 accepted the literal Python partial-state bytes
in a separate Node check, exposed ten weather dates with matching state/bundle/
snapshot identity, invented no energy product and honored the original expiry.
The public state was 125,310 bytes. This is parser interoperability over a
synthetic fixture at its original clock, not a live-page or production-publisher
qualification. No server/browser clock or live state was changed.

Evidence is `artifacts/shared-independent-weather-custody-20261102.local/`:
`PROVENANCE_FINAL.log`, `RETENTION_FINAL.log`, `SNAPSHOT_CONTINUITY.log`,
`LEGACY_CUSTODY.log`, `LEGACY_ARCHIVE.log`, `ORIGINAL_OUTDOOR_CONTEXT.json` and
`UI_PARTIAL_STATE.json`. Initial iteration logs are retained separately.

Before activation, integrate all phases into the existing sole coordinator,
qualify the original producer/stage/decoder, preserve a real pre-issue opportunity
including late thermal failures, compute every independently capable domain,
measure genuine payload/storage/runtime costs and retain bounded recovery and
consumer roots. Do not mix older energy products into a new weather issue or
claim an unavailable PV adapter is a physical sensor fault. The earlier cold
5550c8d preparation package does not contain these custody changes and remains
unselected. All remaining full-plan requirements remain active.
