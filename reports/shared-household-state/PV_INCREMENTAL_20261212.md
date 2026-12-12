# Incremental PV confirmation discovery on HOME

All times are UTC on December 12, 2026.

## Source

Apply [the PV reader patch](PV_INCREMENTAL_20261212.patch) to the
signed capacity reader `ab9f3d3fefcb`. The patch passed a dry application
against that release. The candidate `de34215b7b92` differs in two Python
modules and one test file out of 3,160 verified files.

The old 49,152 combined entry limit could reject a valid archive while
the owner still had capacity. The reader now uses the owner's 196,608
per-directory and 344,064 total object ceilings. It stores the winning
confirmation and a checksummed list of eligible marker and state identities
in the existing derived SQLite database. Each record costs 65 bytes.
Derived headers rotate at 24,576 rows to retain 8,192. The database
remains capped at 64 MiB with room reserved for its rollback journal.

Each lookup still enumerates names and checks historical file signatures.
That work is linear. The expensive JSON and root checks run on uncovered
markers and the previous winner. A late marker is considered even if its
clock predates the checkpoint. Confirmations newer than the requested hour
are reconsidered on later runs. Changed signatures or earlier targets
require a full comparison. Missing covered markers stop selection.
The scorer always reopens the selected originals and applies the original
expiry, availability and tie-breaking rules. A missing or withdrawn winner
cannot turn into an older favorable score. Losing the cache requires a
validated rebuild before normal operation. Keep the matching rollback copy.

## Offline verification

Two regression tests failed before the change. The final six-file suite
passed 80 tests. The 49,153-marker test simulates signatures and exercises
real SQLite membership across chunks. It does not measure a full archive.
Qualification rehashed 6,703,474,021 original bytes from 19,744 cached roots
under the production admission launcher in an isolated directory.

The 15:00 score reproduced all original fields except the runtime manifest
and score digest in 28.711 seconds. Both readers selected byte-equivalent
canonical inputs for 16:00. Separate private comparisons including pressure
checks and SQLite quick checks took 22.921 seconds for the deployed reader
and 2.183 seconds for a warm candidate with 28,837 covered confirmations.
This is a single comparison. The candidate's initial checkpoint took
17.189 seconds using prevalidated headers. No live meter queries, backdated
scores or publication changes were part of these checks.
